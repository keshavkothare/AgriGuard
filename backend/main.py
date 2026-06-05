from fastapi import FastAPI, UploadFile, File, Form, HTTPException, Path, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse
from pydantic import BaseModel
from typing import Optional, List, Dict, Any
import random
import time
from datetime import datetime

from .models import predict_image
from .iot_processor import processor_instance

app = FastAPI(title="AgriGuard API v1")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# --- V1 Vision Classifier Endpoints ---

@app.post("/api/v1/scans")
async def create_scan(file: UploadFile = File(...), crop_type: str = Form(...), farm_id: Optional[str] = Form(None), zone_id: Optional[str] = Form(None)):
    if not file:
        raise HTTPException(status_code=400, detail="No file uploaded")
    
    image_bytes = await file.read()
    result = predict_image(image_bytes, crop_type)
    
    if "error" in result:
        raise HTTPException(status_code=400, detail=result["error"])
        
    # FUSION LOGIC: Composite Risk Score
    composite_score = None
    if farm_id and zone_id:
        risk_scores = processor_instance.get_risk_scores(farm_id, zone_id)
        # Find matching pathogen IoT risk (Simplified logic)
        for rs in risk_scores:
            # Here we would map the exact vision disease to the pathogen
            # For demonstration, we take the highest risk score
            p_iot = rs.get('risk_score', 0)
            p_vision = result['confidence']
            composite = 0.60 * p_vision + 0.40 * p_iot
            if composite_score is None or composite > composite_score:
                composite_score = composite
                
    result['composite_risk_score'] = composite_score
    
    result['ai_advice'] = None
    
    return result

@app.get("/api/v1/scans/{scan_id}")
async def get_scan(scan_id: str):
    # Simulated response
    return {
        "scan_id": scan_id,
        "disease": "Tomato__Late_blight",
        "pathogen": "Phytophthora infestans",
        "treatments": ["Apply Mancozeb immediately"],
        "iot_context": {"risk_level": "CRITICAL"}
    }

@app.get("/api/v1/model/info")
async def model_info():
    return {
        "backbone": "EfficientNetB2",
        "classes": 38,
        "accuracy": 0.935,
        "version": "1.1.0"
    }

# --- V1 IoT Sensor Endpoints ---

@app.get("/api/v1/farms/{farm_id}/sensors/latest")
async def get_latest_sensors(farm_id: str, zone_id: Optional[str] = Query(None)):
    data = processor_instance.get_latest_sensor_data(farm_id, zone_id)
    return data if data else {"message": "No data available"}

@app.get("/api/v1/farms/{farm_id}/zones/{zone_id}/sensors/history")
async def get_sensor_history(farm_id: str, zone_id: str, interval: str = "15m"):
    # Simulated history
    return [
        {"time": datetime.now().isoformat(), "temp": 25.5, "humidity": 70, "soil_moisture": 45},
        {"time": datetime.now().isoformat(), "temp": 26.0, "humidity": 68, "soil_moisture": 44}
    ]

@app.get("/api/v1/farms/{farm_id}/risk-scores")
async def get_risk_scores(farm_id: str, zone_id: Optional[str] = Query(None)):
    scores = processor_instance.get_risk_scores(farm_id, zone_id)
    return scores

@app.post("/api/v1/farms/{farm_id}/sensors/ingest")
async def ingest_sensor_data(farm_id: str, payload: Dict[str, Any]):
    payload['farm_id'] = farm_id
    result = processor_instance.process_incoming_reading(payload)
    return result

# --- V1 Alert Endpoints ---

@app.get("/api/v1/farms/{farm_id}/alerts")
async def get_alerts(farm_id: str, status: str = "unread"):
    return [
        {
            "alert_id": "ALT1001",
            "type": "disease_risk",
            "pathogen": "Phytophthora infestans",
            "risk_level": "CRITICAL",
            "message": "Smith Period detected. Immediate treatment required.",
            "created_at": datetime.now().isoformat()
        }
    ]

@app.put("/api/v1/farms/{farm_id}/alerts/{alert_id}/acknowledge")
async def acknowledge_alert(farm_id: str, alert_id: str):
    return {"status": "acknowledged", "alert_id": alert_id}

class SubscribePayload(BaseModel):
    phone: Optional[str] = None
    email: Optional[str] = None
    whatsapp: Optional[str] = None

@app.post("/api/v1/farms/{farm_id}/alerts/subscribe")
async def subscribe_alerts(farm_id: str, payload: SubscribePayload):
    return {"status": "subscribed", "farm_id": farm_id}

# --- V1 AI Agent Endpoints ---

class ChatMessage(BaseModel):
    message: str

@app.post("/api/v1/agent/chat")
async def agent_chat(payload: ChatMessage):
    return {"reply": "Chat with agent has been disabled."}

# --- Legacy Endpoints (For backwards compatibility with current frontend) ---

@app.post("/api/diagnose")
async def diagnose_legacy(file: UploadFile = File(...), cropType: str = Form(...)):
    if not file:
        raise HTTPException(status_code=400, detail="No file uploaded")
    image_bytes = await file.read()
    result = predict_image(image_bytes, cropType)
    if "error" in result:
        raise HTTPException(status_code=400, detail=result["error"])
        
    result['ai_advice'] = None
    
    # Ensure crop field is present for frontend
    if 'crop' not in result:
        result['crop'] = cropType
    
    # Ensure severity field is present for frontend
    if 'severity' not in result:
        conf = result.get('confidence', 0)
        if conf >= 85:
            result['severity'] = 'high'
        elif conf >= 60:
            result['severity'] = 'moderate'
        else:
            result['severity'] = 'low'
    
    return result

@app.get("/api/weather")
async def get_weather(location: str):
    location = location.lower()
    if "maharashtra" not in location and location not in ["pune", "nagpur", "nashik", "amravati", "mumbai", "aurangabad", "solapur"]:
        location = "nagpur, maharashtra"
    return {
        "location": location.title(),
        "temp": random.randint(25, 40),
        "condition": random.choice(["Sunny", "Partly Cloudy", "Haze"]),
        "humidity": random.randint(30, 80),
        "wind": f"{random.randint(5, 20)} km/h",
        "rain": random.randint(0, 30),
        "alertTitle": "Low Disease Risk",
        "alertText": "Conditions favorable. Spray windows open in the early morning.",
        "riskLevel": "LOW"
    }

@app.get("/api/market")
async def get_market(district: str = "nagpur"):
    return [
        { "crop":'🌾 Wheat', "mandi":'Nagpur APMC', "modal":'₹2,320', "min":'₹2,200', "max":'₹2,450', "msp":'₹2,275', "trend":'up', "change":'+₹45' },
        { "crop":'🌿 Cotton', "mandi":'Nagpur APMC', "modal":'₹6,850', "min":'₹6,500', "max":'₹7,100', "msp":'₹6,620', "trend":'up', "change":'+₹130'}
    ]

@app.get("/api/iot/data")
async def iot_data_legacy(deviceId: str):
    return {
        "deviceId": deviceId,
        "temperature": 28.5,
        "humidity": 65,
        "soil_moisture": 45,
        "light": 5000,
        "timestamp": time.time()
    }

# Mount static files at the end so it doesn't override API routes
import os
static_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
app.mount("/static", StaticFiles(directory=static_dir), name="static")

@app.get("/")
async def serve_frontend():
    return FileResponse(os.path.join(static_dir, "index2.html"))

@app.get("/{filename}")
async def serve_files(filename: str):
    file_path = os.path.join(static_dir, filename)
    if os.path.exists(file_path):
        return FileResponse(file_path)
    raise HTTPException(status_code=404, detail="File not found")

