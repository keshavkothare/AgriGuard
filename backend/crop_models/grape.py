import os
import torch
import torch.nn as nn
from torchvision import models

CROP_KEY = "grape"
NUM_CLASSES = 4
CLASS_NAMES = [
    "Grape___Black_rot",
    "Grape___Esca_(Black_Measles)",
    "Grape___Leaf_blight_(Isariopsis_Leaf_Spot)",
    "Grape___healthy",
]
DISPLAY_NAMES = [
    "Black Rot",
    "Esca (Black Measles)",
    "Leaf Blight",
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
        print(f"[grape_model] Checkpoint not found: {_PTH_PATH}")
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
        print(f"[grape_model] Successfully loaded Grape ResNet-50 model from {_PTH_PATH}")
        return _model
    except Exception as e:
        print(f"[grape_model] Failed to load Grape ResNet-50 model: {e}")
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
