from weather_api import WeatherAPI
import json

api = WeatherAPI()
city = 'Manali'
print('City:', city)
cands = api.get_location_candidates(city)
print('Candidates:')
print(json.dumps(cands, indent=2, default=str))
# choose highest elevation
selected = None
if cands:
    try:
        selected = max(cands, key=lambda c: (c.get('elevation') or -9999))
    except Exception:
        selected = cands[0]
print('Selected (heuristic):')
print(json.dumps(selected, indent=2, default=str))
print('\nTrying forecast_by_coords (6h)...')
fc = api.get_forecast_data_by_coords(selected, hours=6) if selected else []
print('Forecast rows:', len(fc))
if len(fc):
    print(json.dumps(fc[:3], indent=2, default=str))
else:
    print('No forecast rows')
