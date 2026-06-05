import os
import json
import time
from datetime import datetime
from .disease_risk_engine import run_risk_engine

# Stub for IoT Processor
# In a real environment, this would connect to Kafka or MQTT broker and TimescaleDB using psycopg2
# For this implementation, we simulate the processor pipeline for API usage

class IoTProcessor:
    def __init__(self):
        self.sensor_data_cache = {}
        self.risk_scores_cache = {}
        
    def process_incoming_reading(self, payload: dict):
        """
        Validates and processes incoming MQTT reading.
        """
        farm_id = payload.get("farm_id")
        zone_id = payload.get("zone_id")
        
        if not farm_id or not zone_id:
            return {"status": "error", "message": "Missing farm_id or zone_id"}
            
        key = f"{farm_id}_{zone_id}"
        
        if key not in self.sensor_data_cache:
            self.sensor_data_cache[key] = []
            
        self.sensor_data_cache[key].append(payload)
        
        # Keep only last 100 readings for simulation
        if len(self.sensor_data_cache[key]) > 100:
            self.sensor_data_cache[key].pop(0)
            
        # Trigger risk engine (normally this runs every 15 min via a cron or scheduler)
        self.update_risk_scores(farm_id, zone_id)
        
        return {"status": "success", "reading_id": len(self.sensor_data_cache[key])}
        
    def get_latest_sensor_data(self, farm_id: str, zone_id: str = None):
        """
        Gets the latest sensor data for API endpoint.
        """
        result = []
        for key, readings in self.sensor_data_cache.items():
            if key.startswith(farm_id) and (not zone_id or key.endswith(zone_id)):
                if readings:
                    result.append(readings[-1])
        return result
        
    def update_risk_scores(self, farm_id: str, zone_id: str):
        """
        Runs the disease risk engine and caches the result.
        """
        key = f"{farm_id}_{zone_id}"
        readings = self.sensor_data_cache.get(key, [])
        
        if not readings:
            return
            
        # Compute 15-min rolling averages (simulated)
        avg_temp = sum(r.get('value', 25.0) for r in readings if r.get('sensor_type') == 'temperature') / max(len([r for r in readings if r.get('sensor_type') == 'temperature']), 1)
        avg_hum = sum(r.get('value', 60.0) for r in readings if r.get('sensor_type') == 'humidity') / max(len([r for r in readings if r.get('sensor_type') == 'humidity']), 1)
        avg_soil = sum(r.get('value', 40.0) for r in readings if r.get('sensor_type') == 'soil_moisture') / max(len([r for r in readings if r.get('sensor_type') == 'soil_moisture']), 1)
        
        zone_data = {
            'avg_temp': avg_temp,
            'avg_humidity': avg_hum,
            'avg_soil_moisture': avg_soil,
            'consecutive_favorable_hours': 5.0 # Simulated
        }
        
        history_15min = [{'temperature': avg_temp, 'humidity': avg_hum} for _ in range(200)] # Simulated history
        
        risk_scores = run_risk_engine(zone_data, history_15min)
        self.risk_scores_cache[key] = risk_scores

    def get_risk_scores(self, farm_id: str, zone_id: str = None):
        """
        Retrieves computed risk scores.
        """
        result = []
        for key, scores in self.risk_scores_cache.items():
            if key.startswith(farm_id) and (not zone_id or key.endswith(zone_id)):
                result.extend(scores)
        return result

processor_instance = IoTProcessor()
