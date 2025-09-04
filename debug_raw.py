import argparse
import json
import requests
from datetime import datetime

GEOCODE_URL = "https://geocoding-api.open-meteo.com/v1/search"
FORECAST_URL = "https://api.open-meteo.com/v1/forecast"


def pretty_print(title, obj):
    print('\n' + '='*10 + f' {title} ' + '='*10)
    try:
        print(json.dumps(obj, indent=2, default=str)[:20000])
    except Exception:
        print(obj)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('city', nargs='?', default='Manali')
    args = parser.parse_args()

    city = args.city
    print(f"Debugging city: {city}")

    # Geocoding
    params = {'name': city, 'count': 5, 'language': 'en', 'format': 'json'}
    r = requests.get(GEOCODE_URL, params=params, timeout=10)
    try:
        geodata = r.json()
    except Exception:
        geodata = r.text
    pretty_print('Geocoding response', geodata)

    if isinstance(geodata, dict) and geodata.get('results'):
        # Print top 3 results
        print('\nTop geocoding matches:')
        for res in geodata['results'][:3]:
            print(f"- {res.get('name')}, {res.get('admin1','')}, {res.get('country','')} -> lat={res.get('latitude')}, lon={res.get('longitude')}")

        # Choose first result
        chosen = geodata['results'][0]
        lat = chosen['latitude']
        lon = chosen['longitude']

        # Forecast request - try full set then a minimal fallback if API returns an error
        field_variants = [
            'temperature_2m,apparent_temperature,relative_humidity_2m,relativehumidity_2m,precipitation,weathercode,weather_code,cloud_cover,cloudcover,pressure_msl,wind_speed_10m,wind_direction_10m',
            'temperature_2m,precipitation,weathercode'
        ]
        forecast = None
        for fields in field_variants:
            params2 = {'latitude': lat, 'longitude': lon, 'hourly': fields, 'current_weather': 'true', 'timezone': 'auto'}
            rf = requests.get(FORECAST_URL, params=params2, timeout=10)
            try:
                j = rf.json()
            except Exception:
                j = rf.text
            pretty_print(f'Forecast response (fields={fields})', j)
            if isinstance(j, dict) and (j.get('error') or j.get('reason')):
                # try next variant
                forecast = None
                continue
            forecast = j
            break

        # Show first 24 hourly entries in a compact table for temps
        if isinstance(forecast, dict) and forecast.get('hourly'):
            hourly = forecast['hourly']
            times = hourly.get('time', [])
            temps = hourly.get('temperature_2m', [])
            wc = hourly.get('weathercode', hourly.get('weather_code', []))

            print('\nSample hourly (first 24):')
            for i in range(min(24, len(times))):
                t = times[i]
                temp = temps[i] if i < len(temps) else None
                w = wc[i] if i < len(wc) else None
                print(f"{i:02d}: {t} -> temp={temp}, weathercode={w}")

            # find nearest index to now
            try:
                now = datetime.now()
                closest = min(range(len(times)), key=lambda i: abs(datetime.fromisoformat(times[i].replace('T',' ')) - now))
                print(f"\nNearest hourly index to now: {closest}, time={times[closest]}, temp={temps[closest] if closest < len(temps) else None}")
            except Exception as e:
                print('Could not compute nearest index:', e)
    else:
        print('No geocoding results to fetch forecast.')


if __name__ == '__main__':
    main()
