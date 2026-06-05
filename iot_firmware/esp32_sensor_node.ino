#include <WiFi.h>
#include <PubSubClient.h>
#include <DHT.h>
#include <ArduinoJson.h>
#include <SPIFFS.h>

// --- Configuration ---
const char* ssid = "YOUR_WIFI_SSID";
const char* password = "YOUR_WIFI_PASSWORD";
const char* mqtt_server = "YOUR_MQTT_BROKER_IP";
const int mqtt_port = 1883;

// Node Identity
const char* farm_id = "MH001";
const char* zone_id = "Z1";
const char* node_id = "NODE-007";
const char* firmware_ver = "1.1.0";

// Pins
#define DHTPIN 4
#define DHTTYPE DHT22
#define SOIL_MOISTURE_PIN 34 // ADC pin
#define BATTERY_PIN 35       // ADC pin

DHT dht(DHTPIN, DHTTYPE);
WiFiClient espClient;
PubSubClient client(espClient);

// Timing
const int SLEEP_SECONDS = 60; 

void setup() {
  Serial.begin(115200);
  dht.begin();
  
  if(!SPIFFS.begin(true)){
    Serial.println("SPIFFS Mount Failed");
  }

  setup_wifi();
  client.setServer(mqtt_server, mqtt_port);
  
  if (!client.connected()) {
    reconnect();
  }

  // --- Read Sensors ---
  float temp = dht.readTemperature();
  float hum = dht.readHumidity();
  int soil_raw = analogRead(SOIL_MOISTURE_PIN);
  
  // Convert soil raw ADC to percentage (calibration needed)
  int soil_pct = map(soil_raw, 4095, 0, 0, 100); 
  soil_pct = constrain(soil_pct, 0, 100);
  
  int battery_raw = analogRead(BATTERY_PIN);
  int battery_pct = map(battery_raw, 0, 4095, 0, 100); // simplified
  
  // Validate Readings (from PRD)
  bool valid = true;
  if (isnan(temp) || isnan(hum) || temp < -40 || temp > 80 || hum < 0 || hum > 100) {
    valid = false;
  }

  if (valid) {
    publishReading("temperature", temp, "celsius", battery_pct);
    publishReading("humidity", hum, "percent", battery_pct);
    publishReading("soil_moisture", soil_pct, "vwc", battery_pct);
  } else {
    Serial.println("Invalid sensor readings, dropping.");
  }
  
  publishHeartbeat(battery_pct);

  // --- Deep Sleep ---
  Serial.println("Entering deep sleep...");
  esp_sleep_enable_timer_wakeup(SLEEP_SECONDS * 1000000ULL);
  esp_deep_sleep_start();
}

void loop() {
  // Never reached due to deep sleep
}

void publishReading(const char* sensor_type, float value, const char* unit, int battery_pct) {
  StaticJsonDocument<256> doc;
  doc["farm_id"] = farm_id;
  doc["zone_id"] = zone_id;
  doc["node_id"] = node_id;
  doc["sensor_type"] = sensor_type;
  doc["value"] = value;
  doc["unit"] = unit;
  // doc["timestamp"] = ""; // Usually attached by gateway or broker
  doc["battery_pct"] = battery_pct;
  doc["signal_rssi"] = WiFi.RSSI();
  doc["firmware_ver"] = firmware_ver;

  char payload[256];
  serializeJson(doc, payload);
  
  char topic[100];
  sprintf(topic, "agriguard/farms/%s/zones/%s/sensors/%s", farm_id, zone_id, sensor_type);
  
  if (client.publish(topic, payload)) {
    Serial.printf("Published to %s\n", topic);
  } else {
    Serial.println("Failed to publish. Saving to SPIFFS...");
    saveToSPIFFS(payload);
  }
}

void publishHeartbeat(int battery_pct) {
  // Publish heartbeat topic
  char topic[100];
  sprintf(topic, "agriguard/farms/%s/zones/%s/sensors/heartbeat", farm_id, zone_id);
  
  StaticJsonDocument<128> doc;
  doc["node_id"] = node_id;
  doc["battery_pct"] = battery_pct;
  doc["status"] = "online";
  
  char payload[128];
  serializeJson(doc, payload);
  client.publish(topic, payload);
}

void saveToSPIFFS(const char* payload) {
  File file = SPIFFS.open("/offline_buffer.txt", FILE_APPEND);
  if (!file) return;
  file.println(payload);
  file.close();
}

void setup_wifi() {
  delay(10);
  Serial.print("Connecting to ");
  Serial.println(ssid);
  WiFi.begin(ssid, password);
  while (WiFi.status() != WL_CONNECTED) {
    delay(500);
    Serial.print(".");
  }
  Serial.println(" WiFi connected");
}

void reconnect() {
  int retries = 0;
  while (!client.connected() && retries < 5) {
    Serial.print("Attempting MQTT connection...");
    if (client.connect(node_id)) {
      Serial.println("connected");
      // Could replay SPIFFS buffer here
    } else {
      Serial.print("failed, rc=");
      Serial.print(client.state());
      delay(2000);
      retries++;
    }
  }
}
