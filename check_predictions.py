from weather_api import WeatherAPI
from weather_model import WeatherPredictor
import json

api = WeatherAPI()
model = WeatherPredictor()

city = 'Manali'
print('City:', city)
cands = api.get_location_candidates(city)
print('Candidates count:', len(cands))
selected = None
if cands:
    try:
        selected = max(cands, key=lambda c: (c.get('elevation') or -9999))
    except Exception:
        selected = cands[0]
print('Selected:', json.dumps(selected, indent=2, default=str))

forecast = api.get_forecast_data_by_coords(selected, hours=120) if selected else []
print('Forecast rows:', len(forecast))
if len(forecast):
    print('Sample forecast row:', json.dumps(forecast[0], indent=2, default=str))

print('\nRunning model.predict_weather for 40 hours...')
preds = model.predict_weather(forecast, prediction_hours=40)
print('Predictions count:', len(preds))
if len(preds):
    print('Sample prediction:', json.dumps({ 'datetime': str(preds[0]['datetime']), 'temperature': preds[0]['temperature']}, indent=2))
else:
    print('No predictions produced. Model trained?', model.is_trained)
    print('Last metrics:', model.last_metrics)
