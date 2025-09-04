from weather_api import WeatherAPI
from weather_model import WeatherPredictor

api = WeatherAPI()
model = WeatherPredictor()

city = 'Manali'
print('Fetching forecast for', city)
coords = api.get_location_candidates(city)
selected = None
if coords:
    selected = max(coords, key=lambda c: (c.get('elevation') or -9999))

if not selected:
    print('No coords')
    exit()

fc = api.get_forecast_data_by_coords(selected, hours=48)
print('Forecast rows:', len(fc))
if len(fc) > 0:
    print('Sample forecast row:', fc[0])

print('Generating predictions (40h)')
preds = model.predict_weather(fc, prediction_hours=40)
print('Predictions count:', len(preds))
if preds:
    print('First 3 predictions:')
    for p in preds[:3]:
        print(p)
else:
    print('No predictions produced')
