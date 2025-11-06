import os
import requests
from collections import defaultdict, Counter
from rest_framework.decorators import api_view
from rest_framework.response import Response
from django.core.cache import cache
from dotenv import load_dotenv
from django.shortcuts import render   # <-- added for HTML templates
from .models import WeatherHistory
from datetime import date
from .ml import predict_tomorrow_temp


load_dotenv()                     
API_KEY = os.getenv("OWM_API_KEY") 

BASE = "https://api.openweathermap.org/data/2.5"

def _call_openweather(path, params):
    url = f"{BASE}/{path}"
    params.update({"appid": API_KEY, "units": "metric"})
    resp = requests.get(url, params=params, timeout=10)
    return resp


# --- API endpoints (JSON) ---
@api_view(['GET'])
def current_weather(request, city):
    key = f"weather_current_{city.lower()}"
    cached = cache.get(key)
    if cached:
        return Response({"source": "cache", **cached})

    if not API_KEY:
        return Response({"error": "Missing API key. Set OWM_API_KEY."}, status=500)

    resp = _call_openweather("weather", {"q": city})
    if resp.status_code != 200:
        return Response(resp.json(), status=resp.status_code)

    d = resp.json()
    payload = {
        "city": d.get("name"),
        "country": d.get("sys", {}).get("country"),
        "temp_c": d.get("main", {}).get("temp"),
        "feels_like_c": d.get("main", {}).get("feels_like"),
        "humidity": d.get("main", {}).get("humidity"),
        "wind_m_s": d.get("wind", {}).get("speed"),
        "description": (d.get("weather") or [{}])[0].get("description"),
        "icon": (d.get("weather") or [{}])[0].get("icon"),
    }
    cache.set(key, payload, 60 * 10)  # cache 10 minutes
    return Response({"source": "api", **payload})


@api_view(['GET'])
def forecast_5day(request, city):
    key = f"weather_forecast_{city.lower()}"
    cached = cache.get(key)
    if cached:
        return Response({"source": "cache", **cached})

    if not API_KEY:
        return Response({"error": "Missing API key. Set OWM_API_KEY."}, status=500)

    resp = _call_openweather("forecast", {"q": city})
    if resp.status_code != 200:
        return Response(resp.json(), status=resp.status_code)

    data = resp.json()
    buckets = defaultdict(list)
    for item in data.get("list", []):
        date = item.get("dt_txt", "").split()[0]   # YYYY-MM-DD
        buckets[date].append(item)

    daily = []
    for date, items in sorted(buckets.items()):
        temps = [it.get("main", {}).get("temp") for it in items if it.get("main")]
        descs = [ (it.get("weather") or [{}])[0].get("description") for it in items ]
        if temps:
            daily.append({
                "date": date,
                "min_c": round(min(temps),1),
                "max_c": round(max(temps),1),
                "description": Counter(descs).most_common(1)[0][0] if descs else None
            })
    result = {
        "city": data.get("city", {}).get("name"),
        "country": data.get("city", {}).get("country"),
        "daily": daily[:5]
    }
    cache.set(key, result, 60 * 30)  # cache 30 minutes
    return Response({"source": "api", **result})






def weather_view(request):
    city = request.GET.get("city", "Mumbai")
    context = {"city": city}

    if API_KEY:
        # Today Weather
        resp_today = _call_openweather("weather", {"q": city})
        if resp_today.status_code == 200:
            d = resp_today.json()
            context.update({
                "city": d.get("name"),
                "country": d.get("sys", {}).get("country"),
                "temp_c": d.get("main", {}).get("temp"),
                "feels_like_c": d.get("main", {}).get("feels_like"),
                "humidity": d.get("main", {}).get("humidity"),
                "wind_m_s": d.get("wind", {}).get("speed"),
                "description": (d.get("weather") or [{}])[0].get("description"),
                "icon": (d.get("weather") or [{}])[0].get("icon"),
            })

    # Forecast (Tomorrow)
    resp_forecast = _call_openweather("forecast", {"q": city})
    if resp_forecast.status_code == 200:
        data = resp_forecast.json()
        if "list" in data and len(data["list"]) > 8:
            tmr = data["list"][8]
            context.update({
                "tomorrow_date": tmr["dt_txt"].split()[0],
                "tomorrow_min": tmr["main"]["temp_min"],
                "tomorrow_max": tmr["main"]["temp_max"],
                "tomorrow_desc": tmr["weather"][0]["description"],
                "tomorrow_icon": tmr["weather"][0]["icon"],
            })

    # Save to DB
    if "temp_c" in context:
        WeatherHistory.objects.update_or_create(
            city=city,
            date=date.today(),
            defaults={"temp": context["temp_c"]},
        )

    # Machine Learning Predicted Temp
    predicted = predict_tomorrow_temp(city)
    context["ml_prediction"] = predicted

    return render(request, "weather/home.html", context)
