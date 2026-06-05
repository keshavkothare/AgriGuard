"""
model_registry.py
=================
Per-crop ResNet-50 model registry for AgriGuard.

Each of the 7 supported crops has its own fine-tuned ResNet-50 model,
trained on the PlantVillage dataset. Models are loaded lazily on first
request and cached in memory for subsequent inferences.

Checkpoint structure (from Colab training pipeline):
    {
        "epoch": int,
        "model_state_dict": OrderedDict,
        "val_acc": float,
        "config": {
            "model_name": "resnet50",
            "num_classes": int,
            "img_size": 224,
            ...
        }
    }
"""

import os
import torch
import torch.nn as nn
from torchvision import models, transforms
from .crop_models import apple, corn, grape, pepper, potato, strawberry, tomato

CROP_MODULES = {
    "apple": apple,
    "corn": corn,
    "grape": grape,
    "pepper": pepper,
    "potato": potato,
    "strawberry": strawberry,
    "tomato": tomato,
}


# ──────────────────────────────────────────────────────────────────────────────
# Per-crop metadata
# ──────────────────────────────────────────────────────────────────────────────
# class_names  = folder names used during training (label order matters!)
# display_names = human-readable names shown in the frontend

CROP_MODEL_CONFIG = {
    "apple": {
        "num_classes": 4,
        "class_names": [
            "Apple___Apple_scab",
            "Apple___Black_rot",
            "Apple___Cedar_apple_rust",
            "Apple___healthy",
        ],
        "display_names": [
            "Apple Scab",
            "Black Rot",
            "Cedar Apple Rust",
            "Healthy",
        ],
    },
    "corn": {
        "num_classes": 4,
        "class_names": [
            "Corn_(maize)___Cercospora_leaf_spot Gray_leaf_spot",
            "Corn_(maize)___Common_rust_",
            "Corn_(maize)___healthy",
            "Corn_(maize)___Northern_Leaf_Blight",
        ],
        "display_names": [
            "Cercospora Leaf Spot",
            "Common Rust",
            "Healthy",
            "Northern Leaf Blight",
        ],
    },
    "grape": {
        "num_classes": 4,
        "class_names": [
            "Grape___Black_rot",
            "Grape___Esca_(Black_Measles)",
            "Grape___Leaf_blight_(Isariopsis_Leaf_Spot)",
            "Grape___healthy",
        ],
        "display_names": [
            "Black Rot",
            "Esca (Black Measles)",
            "Leaf Blight",
            "Healthy",
        ],
    },
    "pepper": {
        "num_classes": 2,
        "class_names": [
            "Pepper,_bell___Bacterial_spot",
            "Pepper,_bell___healthy",
        ],
        "display_names": [
            "Bacterial Spot",
            "Healthy",
        ],
    },
    "potato": {
        "num_classes": 3,
        "class_names": [
            "Potato___Early_blight",
            "Potato___Late_blight",
            "Potato___healthy",
        ],
        "display_names": [
            "Early Blight",
            "Late Blight",
            "Healthy",
        ],
    },
    "strawberry": {
        "num_classes": 2,
        "class_names": [
            "Strawberry___Leaf_scorch",
            "Strawberry___healthy",
        ],
        "display_names": [
            "Leaf Scorch",
            "Healthy",
        ],
    },
    "tomato": {
        "num_classes": 10,
        "class_names": [
            "Tomato___Bacterial_spot",
            "Tomato___Early_blight",
            "Tomato___Late_blight",
            "Tomato___Leaf_Mold",
            "Tomato___Septoria_leaf_spot",
            "Tomato___Spider_mites Two-spotted_spider_mite",
            "Tomato___Target_Spot",
            "Tomato___Tomato_Yellow_Leaf_Curl_Virus",
            "Tomato___Tomato_mosaic_virus",
            "Tomato___healthy",
        ],
        "display_names": [
            "Bacterial Spot",
            "Early Blight",
            "Late Blight",
            "Leaf Mold",
            "Septoria Leaf Spot",
            "Spider Mites",
            "Target Spot",
            "Yellow Leaf Curl Virus",
            "Tomato Mosaic Virus",
            "Healthy",
        ],
    },
}

# ──────────────────────────────────────────────────────────────────────────────
# Paths
# ──────────────────────────────────────────────────────────────────────────────
_PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
_ML_MODELS_DIR = os.path.join(_PROJECT_ROOT, "ml models")

# ──────────────────────────────────────────────────────────────────────────────
# Runtime cache  {crop_key: (model, class_names, display_names)}
# ──────────────────────────────────────────────────────────────────────────────
_model_cache: dict = {}

# ──────────────────────────────────────────────────────────────────────────────
# Image transforms (matches training pipeline)
# ──────────────────────────────────────────────────────────────────────────────
_IMG_SIZE = 224
_MEAN = [0.485, 0.456, 0.406]
_STD = [0.229, 0.224, 0.225]

INFERENCE_TRANSFORM = transforms.Compose([
    transforms.Resize(int(_IMG_SIZE * 1.14)),   # 256
    transforms.CenterCrop(_IMG_SIZE),            # 224
    transforms.ToTensor(),
    transforms.Normalize(_MEAN, _STD),
])


# ──────────────────────────────────────────────────────────────────────────────
# Model builder
# ──────────────────────────────────────────────────────────────────────────────
def _build_resnet50(num_classes: int) -> nn.Module:
    """
    Build a ResNet-50 with the same classifier head used during training:
        fc = Sequential( Dropout(0.4), Linear(2048, num_classes) )
    """
    model = models.resnet50(weights=None)  # no pretrained weights needed
    model.fc = nn.Sequential(
        nn.Dropout(0.4),
        nn.Linear(model.fc.in_features, num_classes),
    )
    return model


# ──────────────────────────────────────────────────────────────────────────────
# Public API
# ──────────────────────────────────────────────────────────────────────────────
def get_supported_crops() -> list:
    """Return list of supported crop keys."""
    return list(CROP_MODEL_CONFIG.keys())


def is_model_available(crop_type: str) -> bool:
    """Check whether a .pth file exists for the given crop."""
    key = crop_type.strip().lower()
    module = CROP_MODULES.get(key)
    if module is None:
        return False
    return os.path.isfile(module._PTH_PATH)


def get_model(crop_type: str):
    """
    Load (or return cached) the ResNet-50 model for the given crop.

    Returns
    -------
    tuple | None
        (model, class_names, display_names)  on success
        None                                  if crop is unsupported or .pth missing
    """
    key = crop_type.strip().lower()
    module = CROP_MODULES.get(key)
    if module is None:
        print(f"[model_registry] Unknown crop: '{crop_type}'")
        return None

    model = module.load_model()
    if model is None:
        return None

    return model, module.CLASS_NAMES, module.DISPLAY_NAMES


def run_inference(model: nn.Module, img_tensor: torch.Tensor):
    """
    Run inference on a single pre-processed image tensor.

    Parameters
    ----------
    model : nn.Module
        The crop-specific ResNet-50 model (already in eval mode).
    img_tensor : torch.Tensor
        Shape (3, 224, 224) — already normalised.

    Returns
    -------
    tuple
        (probabilities, predicted_index)
        probabilities is a 1-D tensor of class probabilities.
    """
    with torch.no_grad():
        logits = model(img_tensor.unsqueeze(0))               # (1, C)
        probs = torch.nn.functional.softmax(logits[0], dim=0) # (C,)
        pred_idx = probs.argmax().item()
    return probs, pred_idx


def _compute_entropy(probs: torch.Tensor) -> float:
    """
    Compute the normalised entropy of a probability distribution.

    Returns a value in [0, 1]:
      - 0 means the model is 100% certain (all probability on one class)
      - 1 means the model is maximally uncertain (uniform distribution)

    When a model sees an out-of-distribution image (e.g. corn fed to the
    Apple model), the softmax output tends to be more spread out, yielding
    higher entropy.
    """
    import math
    n = probs.numel()
    if n <= 1:
        return 0.0
    # Clamp to avoid log(0)
    p = probs.clamp(min=1e-9)
    raw_entropy = -(p * p.log()).sum().item()
    max_entropy = math.log(n)
    return raw_entropy / max_entropy if max_entropy > 0 else 0.0


def cross_validate_all_crops(img_tensor: torch.Tensor):
    """
    Run the image through ALL available crop models and return
    the best prediction from each, sorted by a composite score that
    combines raw confidence with prediction certainty (entropy),
    **normalized by class count** to prevent low-class models from
    dominating.

    Anti-hallucination design:
      - Models with fewer classes (pepper=2, strawberry=2) naturally
        produce low entropy because probability is spread over fewer
        bins.  Without correction, they ALWAYS score higher than models
        with many classes (tomato=10), causing false mismatches.
      - The class-count penalty scales the raw score down for models
        with fewer classes, levelling the playing field.

    Parameters
    ----------
    img_tensor : torch.Tensor
        Shape (3, 224, 224) — already normalised via INFERENCE_TRANSFORM.

    Returns
    -------
    list[dict]
        Sorted by composite score descending. Each dict:
        {
            "crop": str,            # e.g. "corn"
            "disease": str,         # best class from that model
            "display_name": str,
            "confidence": float,    # 0–100
            "entropy": float,       # 0–1  (lower = more certain)
            "score": float,         # composite score for ranking
        }
    """
    import math
    results = []

    # Determine the max class count across all models for normalization
    max_classes = max(cfg["num_classes"] for cfg in CROP_MODEL_CONFIG.values())

    for crop_key, cfg in CROP_MODEL_CONFIG.items():
        entry = get_model(crop_key)
        if entry is None:
            continue  # model not available for this crop

        model, class_names, display_names = entry
        probs, pred_idx = run_inference(model, img_tensor)
        max_conf = float(probs[pred_idx].item()) * 100
        entropy = _compute_entropy(probs)
        n_classes = cfg["num_classes"]

        # ── Class-count normalization ─────────────────────────────────
        # A 2-class model that outputs 85% is LESS meaningful than a
        # 10-class model that outputs 85% (random chance is 50% vs 10%).
        # Scale factor: log(n) / log(max_n)  →  ranges from ~0.5 to 1.0
        # This penalises low-class models proportionally.
        class_scale = math.log(max(n_classes, 2)) / math.log(max(max_classes, 2))

        # ── Chance-adjusted confidence ────────────────────────────────
        # Subtract random chance baseline so that a model must do
        # meaningfully better than guessing.
        chance = 100.0 / n_classes  # e.g. 50% for 2-class, 10% for 10-class
        adjusted_conf = max(0.0, max_conf - chance * 0.5)

        # ── Composite score ───────────────────────────────────────────
        # confidence × entropy_penalty × class_scale
        score = adjusted_conf * (1.0 - 0.5 * entropy) * class_scale

        results.append({
            "crop": crop_key,
            "disease": class_names[pred_idx],
            "display_name": display_names[pred_idx],
            "confidence": round(max_conf, 2),
            "entropy": round(entropy, 4),
            "score": round(score, 2),
        })

    # Sort by composite score descending — the crop with highest score is
    # most likely the correct one.
    results.sort(key=lambda x: x["score"], reverse=True)
    return results

