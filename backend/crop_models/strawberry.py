import os
import torch
import torch.nn as nn
from torchvision import models

CROP_KEY = "strawberry"
NUM_CLASSES = 2
CLASS_NAMES = [
    "Strawberry___Leaf_scorch",
    "Strawberry___healthy",
]
DISPLAY_NAMES = [
    "Leaf Scorch",
    "Healthy",
]

_PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
_PTH_PATH = os.path.join(_PROJECT_ROOT, "ml models", CROP_KEY, "best_model.pth")

_model = None

def load_model():
    global _model
    if _model is not None:
        return _model
    if not os.path.isfile(_PTH_PATH):
        print(f"[strawberry_model] Checkpoint not found: {_PTH_PATH}")
        return None
    try:
        model = models.resnet50(weights=None)
        model.fc = nn.Sequential(
            nn.Dropout(0.4),
            nn.Linear(model.fc.in_features, NUM_CLASSES),
        )
        checkpoint = torch.load(_PTH_PATH, map_location=torch.device("cpu"), weights_only=False)
        model.load_state_dict(checkpoint["model_state_dict"])
        model.eval()
        _model = model
        print(f"[strawberry_model] Successfully loaded Strawberry ResNet-50 model from {_PTH_PATH}")
        return _model
    except Exception as e:
        print(f"[strawberry_model] Failed to load Strawberry ResNet-50 model: {e}")
        return None

def predict(img_tensor):
    model = load_model()
    if model is None:
        return None
    with torch.no_grad():
        logits = model(img_tensor.unsqueeze(0))
        probs = torch.nn.functional.softmax(logits[0], dim=0)
        pred_idx = probs.argmax().item()
    return probs, pred_idx
