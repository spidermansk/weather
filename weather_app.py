import os
from datetime import datetime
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
  <title>Weather Forecast</title>
  <style>
    body { font-family: system-ui, -apple-system, sans-serif; background: #f0f4f8; color: #1e293b; display: flex; justify-content: center; padding: 32px 16px; margin: 0; }
    .card { background: white; padding: 24px 28px; border-radius: 14px; box-shadow: 0 4px 16px rgba(0,0,0,0.08); max-width: 480px; width: 100%; }
    .header { display: flex; justify-content: space-between; align-items: center; margin-bottom: 16px; }
    h1 { margin: 0; font-size: 1.4rem; }
    .unit-toggle { display: inline-flex; border: 1px solid #cbd5e1; border-radius: 8px; overflow: hidden; }
    .unit-toggle a { padding: 6px 12px; text-decoration: none; font-size: 0.9rem; font-weight: 600; color: #475569; background: #f8fafc; }
    .unit-toggle a.active { background: #0066cc; color: white; }
    form { display: flex; gap: 8px; margin-bottom: 20px; }
    input[type="text"] { flex: 1; padding: 10px 12px; border: 1px solid #cbd5e1; border-radius: 8px; font-size: 1rem; }
    button { padding: 10px 18px; background: #0066cc; color: white; border: none; border-radius: 8px; font-size: 1rem; font-weight: 500; cursor: pointer; }
    button:hover { background: #0052a3; }
    .current { background: #f8fafc; border: 1px solid #e2e8f0; border-radius: 10px; padding: 16px; margin-bottom: 20px; }
    .current h2 { margin: 0 0 6px 0; font-size: 1.2rem; }
    .temp { font-size: 2.6rem; font-weight: 700; margin: 4px 0 10px 0; color: #0f172a; }
    .meta { color: #475569; font-size: 0.95rem; display: flex; flex-wrap: wrap; gap: 14px; }
    .forecast-title { font-size: 1.05rem; font-weight: 600; margin: 0 0 10px 0; color: #334155; }
    table { width: 100%; border-collapse: collapse; font-size: 0.95rem; }
    th, td { padding: 10px 8px; text-align: left; border-bottom: 1px solid #e2e8f0; }
    th { color: #64748b; font-weight: 600; font-size: 0.85rem; text-transform: uppercase; }
    tr:last-child td { border-bottom: none; }
    .temps-col { text-align: right; white-space: nowrap; font-variant-numeric: tabular-nums; }
    .hi { font-weight: 600; color: #0f172a; }
    .lo { color: #64748b; margin-left: 6px; }
    .error { color: #b91c1c; background: #fef2f2; padding: 10px 12px; border-radius: 8px; font-weight: 500; }
  </style>
</head>
<body>
  <div class="card">
    <div class="header">
      <h1>Weather Lookup</h1>
      <div class="unit-toggle" aria-label="Temperature unit">
        <a href="/?city={{ city | urlencode }}&unit=C" class="{{ 'active' if unit == 'C' else '' }}">°C</a>
        <a href="/?city={{ city | urlencode }}&unit=F" class="{{ 'active' if unit == 'F' else '' }}">°F</a>
      </div>
    </div>

    <form method="get">
      <input type="hidden" name="unit" value="{{ unit }}">
      <input type="text" name="city" placeholder="Enter city (e.g. Skopje)" value="{{ city }}" required>
      <button type="submit">Check</button>
    </form>

    {% if error %}
      <p class="error">{{ error }}</p>
    {% elif weather %}
      <div class="current">
        <h2>{{ weather.location }}</h2>
        <div class="temp">{{ weather.temp }} °{{ unit }}</div>
        <div class="meta">
          <span><strong>Condition:</strong> {{ weather.condition }}</span>
          <span><strong>Humidity:</strong> {{ weather.humidity }}%</span>
          <span><strong>Wind:</strong> {{ weather.wind }} {{ weather.wind_unit }}</span>
        </div>
      </div>

      <h3 class="forecast-title">7-Day Forecast</h3>
      <table>
        <thead>
          <tr>
            <th>Day</th>
            <th>Condition</th>
            <th class="temps-col">High / Low</th>
          </tr>
        </thead>
        <tbody>
          {% for day in weather.daily %}
          <tr>
            <td>{{ day.label }}</td>
            <td>{{ day.condition }}</td>
            <td class="temps-col">
              <span class="hi">{{ day.max_temp }}°</span>
              <span class="lo">{{ day.min_temp }}°</span>
            </td>
          </tr>
          {% endfor %}
        </tbody>
      </table>
    {% endif %}
  </div>
</body>
</html>
"""

def format_day_label(date_str: str, index: int) -> str:
    if index == 0:
        return "Today"
    dt = datetime.strptime(date_str, "%Y-%m-%d")
    return dt.strftime("%a, %b %d")

def fetch_weather(city_name: str, unit: str = "C"):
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

    is_fahrenheit = unit == "F"
    wx_res = requests.get(
        "https://api.open-meteo.com/v1/forecast",
        params={
            "latitude": lat,
            "longitude": lon,
            "current": "temperature_2m,relative_humidity_2m,wind_speed_10m,weather_code",
            "daily": "weather_code,temperature_2m_max,temperature_2m_min",
            "temperature_unit": "fahrenheit" if is_fahrenheit else "celsius",
            "wind_speed_unit": "mph" if is_fahrenheit else "kmh",
            "timezone": "auto",
            "forecast_days": 7,
        },
        timeout=5,
    ).json()

    current = wx_res["current"]
    code = current.get("weather_code", -1)

    daily_raw = wx_res.get("daily", {})
    dates = daily_raw.get("time", [])
    codes = daily_raw.get("weather_code", [])
    max_temps = daily_raw.get("temperature_2m_max", [])
    min_temps = daily_raw.get("temperature_2m_min", [])

    daily_forecast = []
    for i, d_str in enumerate(dates):
        daily_forecast.append({
            "label": format_day_label(d_str, i),
            "condition": WMO_CODES.get(codes[i], "Unknown"),
            "max_temp": round(max_temps[i]),
            "min_temp": round(min_temps[i]),
        })

    return {
        "location": label,
        "temp": round(current["temperature_2m"], 1),
        "humidity": current["relative_humidity_2m"],
        "wind": round(current["wind_speed_10m"], 1),
        "wind_unit": "mph" if is_fahrenheit else "km/h",
        "condition": WMO_CODES.get(code, "Unknown"),
        "daily": daily_forecast,
    }, None

@app.route("/")
def index():
    city = request.args.get("city", "Skopje").strip()
    unit = request.args.get("unit", "C").upper()
    if unit not in ("C", "F"):
        unit = "C"

    weather, error = (None, None)
    if city:
        try:
            weather, error = fetch_weather(city, unit=unit)
        except requests.RequestException:
            error = "Weather service is temporarily unavailable."

    return render_template_string(HTML_TEMPLATE, city=city, unit=unit, weather=weather, error=error)

if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5000))
    app.run(host="0.0.0.0", port=port, debug=False)
