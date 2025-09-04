import os
import requests
from datetime import datetime


def get_current_weather(location, timeout: int = 10):
    """Fetch current weather from OpenWeatherMap.

    `location` may be a city string (e.g. 'Manali') or a dict with 'latitude' and 'longitude'.
    Requires OPENWEATHER_API_KEY environment variable.
    """
    api_key = os.getenv('OPENWEATHER_API_KEY')
    if not api_key:
        raise RuntimeError('Missing OPENWEATHER_API_KEY environment variable')

    url = 'https://api.openweathermap.org/data/2.5/weather'
    params = {'appid': api_key, 'units': 'metric'}

    # Accept either city string or coords dict
    if isinstance(location, dict) and 'latitude' in location and 'longitude' in location:
        params.update({'lat': location['latitude'], 'lon': location['longitude']})
    else:
        params.update({'q': str(location)})

    r = requests.get(url, params=params, timeout=timeout)
    r.raise_for_status()
    data = r.json()

    # Normalize fields to match WeatherAPI.get_current_weather output
    main = data.get('main', {})
    wind = data.get('wind', {})
    clouds = data.get('clouds', {})
    weather = (data.get('weather') or [{}])[0]

    return {
        'city': data.get('name'),
        'country': data.get('sys', {}).get('country'),
        'temperature': main.get('temp'),
        'feels_like': main.get('feels_like'),
        'humidity': main.get('humidity'),
        'pressure': main.get('pressure'),
        'wind_speed': wind.get('speed'),
        'wind_direction': wind.get('deg'),
        'visibility': data.get('visibility'),
        'cloudiness': clouds.get('all'),
        'description': weather.get('description'),
        'icon': weather.get('icon'),
        'timestamp': datetime.utcfromtimestamp(data.get('dt')) if data.get('dt') else datetime.now()
    }
