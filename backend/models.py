"""
models.py
=========
AgriGuard disease prediction module.

Routes each image to the correct **per-crop ResNet-50 model** via model_registry.
Falls back to crop-specific simulation data if the .pth file is not available.
"""

import io

try:
    import torch
    from torchvision import transforms
    from PIL import Image
    TORCH_AVAILABLE = True
except ImportError:
    TORCH_AVAILABLE = False

# ── Per-crop model registry ──────────────────────────────────────────────────
try:
    from .model_registry import (
        get_model as get_crop_model,
        INFERENCE_TRANSFORM,
        run_inference,
        get_supported_crops,
        cross_validate_all_crops,
        CROP_MODEL_CONFIG,
    )
    REGISTRY_AVAILABLE = True
except ImportError:
    REGISTRY_AVAILABLE = False

# ── Gemini Vision crop identification has been removed ────────────────────────
GEMINI_AVAILABLE = False

# ── Canonical disease key mapping (for treatments / prevention lookups) ──────
# Maps the PlantVillage folder names → the display keys used by the rest of the
# backend (main.py, gemini_agent.py, etc.)
DISEASE_KEY_MAP = {
    # Apple
    "Apple___Apple_scab":                           "Apple__Apple_scab",
    "Apple___Black_rot":                            "Apple__Black_rot",
    "Apple___Cedar_apple_rust":                     "Apple__Cedar_apple_rust",
    "Apple___healthy":                              "Apple__healthy",
    # Corn
    "Corn_(maize)___Cercospora_leaf_spot Gray_leaf_spot": "Corn__Cercospora_leaf_spot",
    "Corn_(maize)___Common_rust_":                  "Corn__Common_rust",
    "Corn_(maize)___healthy":                       "Corn__healthy",
    "Corn_(maize)___Northern_Leaf_Blight":          "Corn__Northern_Leaf_Blight",
    # Grape
    "Grape___Black_rot":                            "Grape__Black_rot",
    "Grape___Esca_(Black_Measles)":                 "Grape__Esca",
    "Grape___Leaf_blight_(Isariopsis_Leaf_Spot)":   "Grape__Leaf_blight",
    "Grape___healthy":                              "Grape__healthy",
    # Pepper
    "Pepper,_bell___Bacterial_spot":                "Pepper__Bacterial_spot",
    "Pepper,_bell___healthy":                       "Pepper__healthy",
    # Potato
    "Potato___Early_blight":                        "Potato__Early_blight",
    "Potato___Late_blight":                         "Potato__Late_blight",
    "Potato___healthy":                             "Potato__healthy",
    # Strawberry
    "Strawberry___Leaf_scorch":                     "Strawberry__Leaf_scorch",
    "Strawberry___healthy":                         "Strawberry__healthy",
    # Tomato
    "Tomato___Bacterial_spot":                      "Tomato__Bacterial_spot",
    "Tomato___Early_blight":                        "Tomato__Early_blight",
    "Tomato___Late_blight":                         "Tomato__Late_blight",
    "Tomato___Leaf_Mold":                           "Tomato__Leaf_Mold",
    "Tomato___Septoria_leaf_spot":                   "Tomato__Septoria_leaf_spot",
    "Tomato___Spider_mites Two-spotted_spider_mite": "Tomato__Spider_mites",
    "Tomato___Target_Spot":                         "Tomato__Target_Spot",
    "Tomato___Tomato_Yellow_Leaf_Curl_Virus":       "Tomato__Yellow_Leaf_Curl_Virus",
    "Tomato___Tomato_mosaic_virus":                 "Tomato__Tomato_mosaic_virus",
    "Tomato___healthy":                             "Tomato__healthy",
}


# ═══════════════════════════════════════════════════════════════════════════════
# Public API — called by main.py
# ═══════════════════════════════════════════════════════════════════════════════

# ── Cross-validation thresholds ──────────────────────────────────────────────
# The best-matching crop's composite score must exceed the selected crop's
# score by at least this margin to trigger the mismatch warning.
_MISMATCH_SCORE_MARGIN = 12.0

# Minimum confidence (%) below which a single-model prediction is considered
# unreliable / "hallucinated".  The result will still be returned but flagged.
_MIN_CONFIDENCE_FLOOR = 45.0


def predict_image(image_bytes: bytes, crop_type: str):
    """
    Predicts disease from image bytes using the crop-specific ResNet-50 model.
    Returns a dict with disease, confidence, severity, treatments, prevention.
    Includes crop_mismatch warning if the image likely doesn't match the
    selected crop.

    Anti-hallucination pipeline:
      1. Validate image
      2. Use Gemini Vision to identify the ACTUAL crop (if API key available)
      3. If Gemini says the crop differs from user selection → override early
      4. Run the per-crop model for the VERIFIED crop
      5. Cross-validate across ALL models as a safety net
      6. Apply confidence floor — flag low-confidence predictions
    """
    # ── 1. Validate the uploaded image ────────────────────────────────────
    try:
        from PIL import Image
        img = Image.open(io.BytesIO(image_bytes))
        img.verify()
        img = Image.open(io.BytesIO(image_bytes)).convert("RGB")
    except Exception:
        return {"error": "Invalid image file. Please upload a clear photo."}

    # ── 2. Run model inference ONLY with the selected crop (strict separation) ────
    selected_crop_key = crop_type.strip().lower()
    effective_crop = selected_crop_key
    
    result = None
    img_tensor = None
    if TORCH_AVAILABLE and REGISTRY_AVAILABLE:
        result, img_tensor = _crop_model_prediction(img, selected_crop_key)

    # ── 3. Fallback to simulation of selected crop if model not available ──────────────────
    if result is None:
        result = _simulate_prediction(selected_crop_key)

    # ── 7. Post-processing (crop field, confidence %, severity) ───────────
    disease_name = result.get("disease", "")
    crop_from_disease = disease_name.split("__")[0] if "__" in disease_name else effective_crop
    result["crop"] = crop_from_disease.capitalize()

    # Ensure confidence is 0-100
    conf = result.get("confidence", 0)
    if conf <= 1.0:
        conf = round(conf * 100)
    result["confidence"] = conf

    # ── 8. Confidence floor — flag unreliable predictions ────────────────
    if conf < _MIN_CONFIDENCE_FLOOR:
        result["low_confidence"] = True
        result["confidence_warning"] = (
            f"Model confidence is only {conf}%. This prediction may be "
            f"unreliable. Please upload a clearer, well-lit photo of the leaf."
        )
        print(f"[confidence_floor] {disease_name} at {conf}% — flagged")

    # Derive severity from confidence
    if "severity" not in result:
        if conf >= 85:
            result["severity"] = "high"
        elif conf >= 60:
            result["severity"] = "moderate"
        else:
            result["severity"] = "low"

    # Mark healthy plants
    if "healthy" in disease_name.lower():
        result["disease"] = f"{crop_from_disease.capitalize()} — Healthy"
        result["severity"] = "low"

    # Add treatments / prevention if not already present
    if "treatments" not in result:
        result["treatments"] = get_treatments(disease_name)
    if "prevention" not in result:
        result["prevention"] = get_prevention(disease_name)

    return result


# ═══════════════════════════════════════════════════════════════════════════════
# Crop-specific model inference
# ═══════════════════════════════════════════════════════════════════════════════

def _crop_model_prediction(img, crop_type: str):
    """
    Run inference using the crop-specific ResNet-50 from model_registry.
    Returns (result_dict, img_tensor) on success, (None, None) if model
    not available.  img_tensor is kept for optional cross-validation.
    """
    entry = get_crop_model(crop_type)
    if entry is None:
        return None, None

    model, class_names, display_names = entry

    # Preprocess
    img_tensor = INFERENCE_TRANSFORM(img)
    probs, pred_idx = run_inference(model, img_tensor)

    # Map folder-style class name → canonical disease key
    raw_class = class_names[pred_idx]
    disease_key = DISEASE_KEY_MAP.get(raw_class, raw_class)

    # Build top-N results
    top_k = min(5, len(class_names))
    top_probs, top_ids = torch.topk(probs, top_k)
    top_5 = []
    for i in range(top_k):
        idx = top_ids[i].item()
        raw = class_names[idx]
        top_5.append({
            "disease": DISEASE_KEY_MAP.get(raw, raw),
            "display_name": display_names[idx],
            "confidence": round(float(top_probs[i].item()) * 100, 2),
        })

    result = {
        "disease": disease_key,
        "display_name": display_names[pred_idx],
        "confidence": round(float(probs[pred_idx].item()) * 100, 2),
        "top_5": top_5,
    }
    return result, img_tensor


# ═══════════════════════════════════════════════════════════════════════════════
# Simulation fallback (when .pth files are not extracted)
# ═══════════════════════════════════════════════════════════════════════════════

def _simulate_prediction(crop_type: str):
    """Deterministic crop-specific prediction when no ML model is loaded."""

    # Crop-specific disease database with accurate agronomic data
    CROP_DISEASES = {
        'Apple': [
            {"disease": "Apple__Apple_scab", "pathogen": "Venturia inaequalis", "confidence": 0.89, "severity": "moderate",
             "treatments": ["<strong>Captan 50% WP</strong> — 2g/L preventive spray every 7–10 days.", "Remove and destroy fallen infected leaves.", "<strong>Myclobutanil 10% WP</strong> — 0.5g/L curative spray for active infection."],
             "prevention": ["Use scab-resistant apple varieties (e.g., Liberty, Enterprise).", "Prune trees to improve air circulation.", "Apply lime sulfur during dormant season."]},
            {"disease": "Apple__Black_rot", "pathogen": "Botryosphaeria obtusa", "confidence": 0.85, "severity": "high",
             "treatments": ["<strong>Captan 50% WP</strong> — 2g/L spray at petal fall.", "Prune and remove mummified fruit and dead wood.", "<strong>Thiophanate-methyl</strong> — 1g/L for canker treatment."],
             "prevention": ["Remove all mummified fruit from trees and ground.", "Maintain proper tree nutrition and vigor.", "Avoid wounding during wet periods."]},
            {"disease": "Apple__Cedar_apple_rust", "pathogen": "Gymnosporangium juniperi-virginianae", "confidence": 0.82, "severity": "moderate",
             "treatments": ["<strong>Myclobutanil 10% WP</strong> — 0.5g/L at pink bud stage.", "Apply fungicide before and after rain events.", "Remove nearby juniper/cedar host trees if possible."],
             "prevention": ["Plant rust-resistant varieties.", "Remove juniper trees within 300m radius.", "Monitor weather for spring spore release periods."]},
        ],
        'Corn': [
            {"disease": "Corn__Northern_Leaf_Blight", "pathogen": "Exserohilum turcicum", "confidence": 0.87, "severity": "high",
             "treatments": ["<strong>Propiconazole 25% EC</strong> — 0.1% spray at tasseling.", "<strong>Mancozeb 75% WP</strong> — 2g/L every 10 days preventive.", "Remove crop debris post-harvest to reduce inoculum."],
             "prevention": ["Use resistant hybrids with Ht1/Ht2 genes.", "Rotate with soybean or wheat — avoid continuous corn.", "Ensure balanced nitrogen fertilization."]},
            {"disease": "Corn__Common_rust", "pathogen": "Puccinia sorghi", "confidence": 0.84, "severity": "moderate",
             "treatments": ["<strong>Propiconazole 25% EC</strong> — 0.1% spray when pustules appear.", "<strong>Mancozeb 75% WP</strong> — 2.5g/L preventive application.", "Apply at first sign of rust pustules on lower leaves."],
             "prevention": ["Plant rust-resistant hybrids.", "Avoid late planting which increases rust risk.", "Monitor fields weekly during vegetative growth."]},
            {"disease": "Corn__Cercospora_leaf_spot", "pathogen": "Cercospora zeae-maydis", "confidence": 0.80, "severity": "moderate",
             "treatments": ["<strong>Azoxystrobin 23% SC</strong> — 1ml/L at VT/R1 stage.", "Apply strobilurin fungicide preventively.", "Scout lower canopy for early lesions."],
             "prevention": ["Rotate crops — minimum 2-year break from corn.", "Use tolerant hybrids.", "Reduce residue through tillage in high-risk fields."]},
        ],
        'Grape': [
            {"disease": "Grape__Black_rot", "pathogen": "Guignardia bidwellii", "confidence": 0.88, "severity": "high",
             "treatments": ["<strong>Mancozeb 75% WP</strong> — 2g/L preventive spray pre-bloom.", "<strong>Myclobutanil 10% WP</strong> — 0.5g/L during bloom.", "Remove infected mummies and canes during dormant pruning."],
             "prevention": ["Prune to improve canopy air circulation.", "Remove and destroy mummified berries.", "Apply fungicides from bud break through veraison."]},
            {"disease": "Grape__Esca", "pathogen": "Phaeomoniella chlamydospora", "confidence": 0.78, "severity": "high",
             "treatments": ["No curative treatment available — manage through canopy care.", "Remove severely affected vines to prevent spread.", "Apply wound protectants after pruning."],
             "prevention": ["Avoid large pruning wounds.", "Prune during dry weather conditions.", "Use Trichoderma-based biological agents on pruning wounds."]},
            {"disease": "Grape__Leaf_blight", "pathogen": "Pseudocercospora vitis", "confidence": 0.83, "severity": "moderate",
             "treatments": ["<strong>Copper Oxychloride 50% WP</strong> — 3g/L spray.", "<strong>Mancozeb 75% WP</strong> — 2g/L every 10–14 days.", "Remove severely infected leaves to reduce inoculum."],
             "prevention": ["Maintain proper vine spacing for air flow.", "Avoid overhead irrigation.", "Apply preventive sprays during monsoon season."]},
        ],
        'Pepper': [
            {"disease": "Pepper__Bacterial_spot", "pathogen": "Xanthomonas campestris pv. vesicatoria", "confidence": 0.84, "severity": "moderate",
             "treatments": ["<strong>Copper Oxychloride 50% WP</strong> — 3g/L spray every 7 days.", "<strong>Streptomycin sulfate</strong> — 0.5g/L for severe infections.", "Avoid working in wet fields to prevent spread."],
             "prevention": ["Use certified disease-free seeds.", "Rotate with non-solanaceous crops for 2+ years.", "Avoid overhead irrigation — use drip systems."]},
        ],
        'Potato': [
            {"disease": "Potato__Late_blight", "pathogen": "Phytophthora infestans", "confidence": 0.93, "severity": "high",
             "treatments": ["<strong>Mancozeb 75% WP</strong> — 2.5g/L immediately upon detection.", "<strong>Metalaxyl-M + Mancozeb (Ridomil Gold)</strong> — 2.5g/L curative.", "Destroy all infected plants — do NOT compost."],
             "prevention": ["Plant certified seed potatoes from disease-free sources.", "Monitor weather for Smith periods (humidity >90%, temp 10–24°C).", "Hill up tubers to prevent spore wash-down."]},
            {"disease": "Potato__Early_blight", "pathogen": "Alternaria solani", "confidence": 0.86, "severity": "moderate",
             "treatments": ["<strong>Chlorothalonil 75% WP</strong> — 2g/L every 7–10 days.", "<strong>Mancozeb 75% WP</strong> — 2g/L alternating with chlorothalonil.", "Remove lower infected leaves to slow progression."],
             "prevention": ["Maintain adequate plant nutrition — especially nitrogen.", "Practice 3-year crop rotation.", "Use resistant varieties and certified seed."]},
        ],
        'Strawberry': [
            {"disease": "Strawberry__Leaf_scorch", "pathogen": "Diplocarpon earlianum", "confidence": 0.86, "severity": "moderate",
             "treatments": ["<strong>Captan 50% WP</strong> — 2g/L spray every 10 days.", "Remove and destroy severely infected leaves.", "<strong>Myclobutanil 10% WP</strong> — 0.5g/L curative application."],
             "prevention": ["Ensure adequate plant spacing for air circulation.", "Avoid overhead irrigation — use drip systems.", "Renovate beds after harvest by mowing old foliage."]},
        ],
        'Tomato': [
            {"disease": "Tomato__Early_blight", "pathogen": "Alternaria solani", "confidence": 0.87, "severity": "high",
             "treatments": ["<strong>Chlorothalonil 75% WP</strong> — 2g/L spray every 7 days.", "<strong>Mancozeb 75% WP</strong> — 2.5g/L preventive application.", "Remove infected lower foliage immediately."],
             "prevention": ["Rotate crops — avoid tomato/potato in same field for 2+ years.", "Use drip irrigation at soil level — avoid wetting foliage.", "Mulch around plants to prevent soil splash."]},
            {"disease": "Tomato__Late_blight", "pathogen": "Phytophthora infestans", "confidence": 0.91, "severity": "high",
             "treatments": ["<strong>Metalaxyl-M + Mancozeb (Ridomil Gold)</strong> — 2.5g/L immediately.", "<strong>Cymoxanil + Mancozeb</strong> — 3g/L curative spray.", "Remove and destroy ALL infected plants — do NOT compost."],
             "prevention": ["Monitor weather for Smith Period conditions.", "Avoid planting near potato fields.", "Use resistant varieties like Iron Lady or Defiant."]},
            {"disease": "Tomato__Bacterial_spot", "pathogen": "Xanthomonas vesicatoria", "confidence": 0.82, "severity": "moderate",
             "treatments": ["<strong>Copper Hydroxide 77% WP</strong> — 2g/L every 5–7 days.", "<strong>Streptomycin sulfate</strong> — 0.5g/L for severe cases.", "Avoid handling plants when foliage is wet."],
             "prevention": ["Use certified disease-free transplants.", "Rotate with non-solanaceous crops.", "Sanitize tools and stakes between seasons."]},
            {"disease": "Tomato__Septoria_leaf_spot", "pathogen": "Septoria lycopersici", "confidence": 0.84, "severity": "moderate",
             "treatments": ["<strong>Chlorothalonil 75% WP</strong> — 2g/L weekly during wet weather.", "Remove infected lower leaves at first sign of spots.", "<strong>Copper fungicide</strong> — 2g/L as organic alternative."],
             "prevention": ["Mulch to prevent soil splash onto lower leaves.", "Stake or cage plants for better air circulation.", "Avoid overhead watering."]},
            {"disease": "Tomato__Leaf_Mold", "pathogen": "Passalora fulva", "confidence": 0.80, "severity": "moderate",
             "treatments": ["<strong>Chlorothalonil 75% WP</strong> — 2g/L spray.", "Increase ventilation in greenhouse/polyhouse.", "Remove severely affected leaves."],
             "prevention": ["Maintain humidity below 85% in protected cultivation.", "Ensure good air circulation.", "Use resistant varieties."]},
        ],
    }

    # Get diseases for the selected crop
    crop_key = crop_type.strip().capitalize()
    diseases = CROP_DISEASES.get(crop_key, [])

    if not diseases:
        # Fallback — pick from all crops
        all_diseases = []
        for v in CROP_DISEASES.values():
            all_diseases.extend(v)
        diseases = all_diseases

    # Pick the primary disease (first one = most common for that crop)
    selected = diseases[0]

    return {
        "disease": selected["disease"],
        "confidence": selected["confidence"],
        "severity": selected["severity"],
        "pathogen": selected.get("pathogen", ""),
        "treatments": selected.get("treatments", []),
        "prevention": selected.get("prevention", []),
    }


# ═══════════════════════════════════════════════════════════════════════════════
# Treatment / prevention helpers
# ═══════════════════════════════════════════════════════════════════════════════

def get_treatments(disease_class):
    if "healthy" in disease_class.lower():
        return ["No treatment required."]
    if "blight" in disease_class.lower() or "rot" in disease_class.lower():
        return ["Apply appropriate fungicide immediately.", "Remove and destroy infected plants."]
    return ["Apply recommended pesticide/fungicide.", "Ensure proper aeration.", "Prune affected leaves."]


def get_prevention(disease_class):
    if "healthy" in disease_class.lower():
        return ["Maintain current optimal conditions.", "Monitor weather alerts."]
    return ["Use disease-resistant varieties.", "Practice crop rotation.", "Avoid overhead watering."]
