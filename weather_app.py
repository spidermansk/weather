from flask import Flask, render_template_string, request
import requests

app = Flask(__name__)

WMO_CODES = {
    0: "Clear sky", 1: "Mainly clear", 2: "Partly cloudy", 3: "Overcast",
    45: "Fog", 48: "Depositing rime fog",
    51: "Light drizzle", 53: "Moderate drizzle", 55: "Dense drizzle",
    61: "Slight rain", 63: "Moderate rain", 65: "Heavy rain",
    71: "Slight snow", 73: "Moderate snow", 75: "Heavy snow",
    80: "Rain showers", 81: "Moderate rain showers", 82: "Violent rain showers",
    95: "Thunderstorm", 96: "Thunderstorm with hail", 99: "Heavy thunderstorm with hail",
}

HTML_TEMPLATE = """
<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Simple Weather App</title>
  <style>
    body { font-family: system-ui, sans-serif; background: #f0f4f8; display: flex; justify-content: center; padding: 40px 16px; }
    .card { background: white; padding: 24px 28px; border-radius: 12px; box-shadow: 0 4px 14px rgba(0,0,0,0.08); max-width: 400px; width: 100%; }
    h1 { margin-top: 0; font-size: 1.5rem; }
    form { display: flex; gap: 8px; margin-bottom: 20px; }
    input { flex: 1; padding: 10px; border: 1px solid #ccc; border-radius: 6px; font-size: 1rem; }
    button { padding: 10px 16px; background: #0066cc; color: white; border: none; border-radius: 6px; font-size: 1rem; cursor: pointer; }
    button:hover { background: #0052a3; }
    .temp { font-size: 2.5rem; font-weight: bold; margin: 8px 0; }
    .meta { color: #555; line-height: 1.6; }
    .error { color: #c0392b; font-weight: 500; }
  </style>
</head>
<body>
  <div class="card">
    <h1>Weather Lookup</h1>
    <form method="get">
      <input type="text" name="city" placeholder="Enter city (e.g. Skopje)" value="{{ city }}" required>
      <button type="submit">Check</button>
    </form>

    {% if error %}
      <p class="error">{{ error }}</p>
    {% elif weather %}
      <h2>{{ weather.location }}</h2>
      <div class="temp">{{ weather.temp }} °C</div>
      <div class="meta">
        <div><strong>Condition:</strong> {{ weather.condition }}</div>
        <div><strong>Humidity:</strong> {{ weather.humidity }}%</div>
        <div><strong>Wind Speed:</strong> {{ weather.wind }} km/h</div>
      </div>
    {% endif %}
  </div>
</body>
</html>
"""

def fetch_weather(city_name: str):
    # 1. Convert city name to latitude & longitude
    geo_res = requests.get(
        "https://geocoding-api.open-meteo.com/v1/search",
        params={"name": city_name, "count": 1, "language": "en", "format": "json"},
        timeout=5,
    ).json()

    results = geo_res.get("results")
    if not results:
        return None, f"Could not find city '{city_name}'."

    place = results[0]
    lat, lon = place["latitude"], place["longitude"]
    label = f"{place['name']}, {place.get('country', '')}".strip(", ")

    # 2. Fetch current weather for those coordinates
    wx_res = requests.get(
        "https://api.open-meteo.com/v1/forecast",
        params={
            "latitude": lat,
            "longitude": lon,
            "current": "temperature_2m,relative_humidity_2m,wind_speed_10m,weather_code",
        },
        timeout=5,
    ).json()

    current = wx_res["current"]
    code = current.get("weather_code", -1)
    return {
        "location": label,
        "temp": current["temperature_2m"],
        "humidity": current["relative_humidity_2m"],
        "wind": current["wind_speed_10m"],
        "condition": WMO_CODES.get(code, "Unknown"),
    }, None

@app.route("/")
def index():
    city = request.args.get("city", "Skopje").strip()
    weather, error = (None, None)
    if city:
        try:
            weather, error = fetch_weather(city)
        except requests.RequestException:
            error = "Weather service is temporarily unavailable."

    return render_template_string(HTML_TEMPLATE, city=city, weather=weather, error=error)

if __name__ == "__main__":
    app.run(debug=True)
