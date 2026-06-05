import os
import io
import google.generativeai as genai

# Try to get API key from environment, fallback to a dummy for testing if not present
# In production, this MUST be set
GEMINI_API_KEY = os.environ.get("GEMINI_API_KEY", "")

if GEMINI_API_KEY:
    genai.configure(api_key=GEMINI_API_KEY)
    
# We will use gemini-1.5-flash for fast responses
MODEL_NAME = 'gemini-1.5-flash'

# Supported crops (must match model_registry keys)
SUPPORTED_CROPS = ["apple", "corn", "grape", "pepper", "potato", "strawberry", "tomato"]

def get_model():
    if not GEMINI_API_KEY:
        return None
    return genai.GenerativeModel(MODEL_NAME)


def identify_crop_from_image(image_bytes: bytes) -> str | None:
    """
    Use Gemini Vision to identify which crop a leaf image belongs to.

    This is the definitive crop identification step — Gemini can visually
    distinguish between apple, corn, grape, pepper, potato, strawberry, and
    tomato leaves, unlike per-crop ResNet-50 models that are forced
    classifiers and will always assign an image to one of their own classes.

    Returns
    -------
    str | None
        Lowercase crop name (e.g. "corn") if identified, or None if
        Gemini is unavailable or cannot determine the crop.
    """
    if not GEMINI_API_KEY:
        print("[gemini] No API key — skipping crop identification")
        return None

    model = get_model()
    if model is None:
        return None

    try:
        from PIL import Image as PILImage
        img = PILImage.open(io.BytesIO(image_bytes)).convert("RGB")

        prompt = (
            "You are an expert botanist and agronomist. "
            "Look at this leaf image carefully and identify which crop plant it belongs to. "
            "You MUST reply with EXACTLY ONE word from this list: "
            "apple, corn, grape, pepper, potato, strawberry, tomato. "
            "If the leaf does not match any of these crops, reply with the closest match. "
            "Reply with ONLY the single lowercase crop name, nothing else."
        )

        response = model.generate_content([prompt, img])
        raw = response.text.strip().lower().rstrip(".")

        # Validate response is one of our supported crops
        if raw in SUPPORTED_CROPS:
            print(f"[gemini] Crop identified: {raw}")
            return raw

        # Try fuzzy matching (e.g., "bell pepper" -> "pepper")
        for crop in SUPPORTED_CROPS:
            if crop in raw:
                print(f"[gemini] Crop identified (fuzzy): {crop} (raw: {raw})")
                return crop

        print(f"[gemini] Unexpected response: '{raw}' — not in supported crops")
        return None

    except Exception as e:
        print(f"[gemini] Crop identification error: {e}")
        return None

def generate_agronomy_advice(disease_name: str, confidence: float, iot_context: str = "") -> str:
    """
    Generates natural language agronomy advice for a given disease detection.
    """
    if not GEMINI_API_KEY:
        # Provide useful fallback advice when API key is not configured
        if "healthy" in disease_name.lower():
            return "**Your crop looks healthy!** Continue with regular monitoring and maintain current growing conditions. Watch for any changes in leaf color or texture."
        return (
            f"**{disease_name.replace('__', ' — ').replace('_', ' ')}** detected with "
            f"**{confidence:.0f}%** confidence.\n\n"
            f"- **Immediate action:** Inspect affected plants and remove severely damaged leaves.\n"
            f"- **Treatment:** Apply recommended fungicide/pesticide as per local extension guidelines.\n"
            f"- **Prevention:** Ensure proper spacing, avoid overhead watering, and practice crop rotation.\n\n"
            f"*For personalized AI advice, configure your Gemini API key.*"
        )

    model = get_model()
    
    prompt = f"""
You are an expert AI Agronomist assisting a farmer. The AgriGuard system has detected the following on the farmer's crop:
- Disease: {disease_name}
- AI Confidence: {confidence:.2f}%
- Farm Sensor Context: {iot_context if iot_context else "No sensor data provided."}

Please provide a brief, easy-to-understand summary for the farmer. Include:
1. A brief explanation of the disease.
2. How the current sensor context (if any) might be contributing to this disease.
3. 2-3 immediate, actionable steps the farmer should take.

Format the response in Markdown. Keep it friendly, practical, and concise (under 150 words).
"""
    try:
        response = model.generate_content(prompt)
        return response.text
    except Exception as e:
        print(f"Gemini API Error: {e}")
        return "Unable to generate advice at this time due to an AI service error."

def chat_with_agent(message: str) -> str:
    """
    Handles a direct chat message from the farmer.
    """
    if not GEMINI_API_KEY:
        return "Gemini API key not configured. Please set GEMINI_API_KEY."
        
    model = get_model()
    
    prompt = f"""
You are the AgriGuard AI Assistant, an expert agronomist and farming helper.
Answer the farmer's question directly, clearly, and practically.
Format in Markdown.

Farmer's Question: {message}
"""
    try:
        response = model.generate_content(prompt)
        return response.text
    except Exception as e:
        print(f"Gemini API Error: {e}")
        return "I'm sorry, I'm having trouble connecting to my knowledge base right now."
