import numpy as np
from dataclasses import dataclass
from typing import Dict, List

@dataclass
class PathogenThreshold:
    name: str
    temp_low_min: float
    temp_low_opt: float
    temp_high_opt: float
    temp_high_max: float
    hum_low_min: float
    hum_low_opt: float
    hum_high_opt: float
    hum_high_max: float
    soil_low_min: float
    soil_low_opt: float
    soil_high_opt: float
    soil_high_max: float
    duration_hours: int
    weights: tuple  # (w_temp, w_humidity, w_soil, w_duration)

# Predefined Pathogens from PRD
PATHOGENS = [
    PathogenThreshold(
        name="Phytophthora infestans (Late Blight)",
        temp_low_min=4, temp_low_opt=10, temp_high_opt=24, temp_high_max=30,
        hum_low_min=70, hum_low_opt=90, hum_high_opt=100, hum_high_max=100,
        soil_low_min=50, soil_low_opt=70, soil_high_opt=100, soil_high_max=100,
        duration_hours=10,
        weights=(0.30, 0.45, 0.10, 0.15)
    ),
    PathogenThreshold(
        name="Alternaria solani (Early Blight)",
        temp_low_min=15, temp_low_opt=24, temp_high_opt=29, temp_high_max=35,
        hum_low_min=60, hum_low_opt=80, hum_high_opt=100, hum_high_max=100,
        soil_low_min=30, soil_low_opt=40, soil_high_opt=70, soil_high_max=90,
        duration_hours=6,
        weights=(0.35, 0.40, 0.10, 0.15)
    ),
    PathogenThreshold(
        name="Erysiphe necator (Powdery Mildew)",
        temp_low_min=10, temp_low_opt=20, temp_high_opt=27, temp_high_max=35,
        hum_low_min=30, hum_low_opt=40, hum_high_opt=70, hum_high_max=95,
        soil_low_min=0, soil_low_opt=10, soil_high_opt=30, soil_high_max=50,
        duration_hours=8,
        weights=(0.40, 0.35, 0.05, 0.20)
    )
    # Add more as needed based on PRD...
]

def trapezoidal(x, low_min, low_opt, high_opt, high_max) -> float:
    """Trapezoidal membership function returning suitability in [0, 1]."""
    if x < low_min or x > high_max:
        return 0.0
    if low_opt <= x <= high_opt:
        return 1.0
    if x < low_opt:
        return (x - low_min) / max(low_opt - low_min, 1e-9)
    return (high_max - x) / max(high_max - high_opt, 1e-9)

def compute_disease_spread_probability(
    avg_temp: float,
    avg_humidity: float,
    avg_soil_moisture: float,
    consecutive_hours: float,
    pathogen: PathogenThreshold
) -> float:
    """
    Compute disease spread probability score in [0, 1] for a given pathogen.
    """
    s_temp = trapezoidal(
        avg_temp,
        pathogen.temp_low_min, pathogen.temp_low_opt,
        pathogen.temp_high_opt, pathogen.temp_high_max
    )
    s_humidity = trapezoidal(
        avg_humidity,
        pathogen.hum_low_min, pathogen.hum_low_opt,
        pathogen.hum_high_opt, pathogen.hum_high_max
    )
    s_soil = trapezoidal(
        avg_soil_moisture,
        pathogen.soil_low_min, pathogen.soil_low_opt,
        pathogen.soil_high_opt, pathogen.soil_high_max
    )
    
    s_duration = min(consecutive_hours / max(pathogen.duration_hours, 1e-9), 1.0)

    w = pathogen.weights
    score = w[0]*s_temp + w[1]*s_humidity + w[2]*s_soil + w[3]*s_duration
    return round(float(np.clip(score, 0.0, 1.0)), 4)

def classify_risk(score: float) -> str:
    if score < 0.30: return "LOW"
    if score < 0.55: return "MODERATE"
    if score < 0.75: return "HIGH"
    return "CRITICAL"

def check_smith_period(history_15min: List[Dict]) -> bool:
    """
    Smith Period specifically for Phytophthora infestans (Late Blight).
    Requires Temp >= 10C and RH >= 75% for 2 consecutive days.
    (Simplified check logic for demonstration based on 5-day window).
    """
    qualifying_hours = 0.0
    for reading in history_15min:
        if reading['temperature'] >= 10.0 and reading['humidity'] >= 75.0:
            qualifying_hours += 0.25 # Each reading is 15 mins (0.25 hours)
            
    return qualifying_hours >= 48.0

def run_risk_engine(zone_data: dict, history_15min: List[Dict]) -> List[dict]:
    """
    Runs risk evaluation for all configured pathogens for a specific zone.
    """
    results = []
    avg_temp = zone_data.get('avg_temp', 25.0)
    avg_humidity = zone_data.get('avg_humidity', 60.0)
    avg_soil = zone_data.get('avg_soil_moisture', 40.0)
    consec_hours = zone_data.get('consecutive_favorable_hours', 5.0)
    
    for pathogen in PATHOGENS:
        score = compute_disease_spread_probability(
            avg_temp, avg_humidity, avg_soil, consec_hours, pathogen
        )
        level = classify_risk(score)
        
        # Override for Smith Period
        if "Phytophthora infestans" in pathogen.name and check_smith_period(history_15min):
            level = "CRITICAL"
            score = max(score, 0.9)
            
        results.append({
            "pathogen": pathogen.name,
            "risk_score": score,
            "risk_level": level
        })
        
    return results
