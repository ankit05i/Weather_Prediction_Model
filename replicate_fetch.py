import requests, json
coords={'latitude':32.2574,'longitude':77.17481}
url='https://api.open-meteo.com/v1/forecast'
hours=6
field_variants = [
    'temperature_2m,apparent_temperature,relative_humidity_2m,relativehumidity_2m,precipitation,weathercode,weather_code,cloud_cover,cloudcover,pressure_msl,wind_speed_10m,wind_direction_10m',
    'temperature_2m,precipitation,weathercode'
]
for fields in field_variants:
    params={
        'latitude':coords['latitude'],
        'longitude':coords['longitude'],
        'hourly':fields,
        'timezone':'auto',
        'forecast_days': min(16, (hours//24)+1)
    }
    r=None
    try:
        r=requests.get(url, params=params, timeout=10)
    except Exception as e:
        print('request exception',e)
        r=None
    print('fields=',fields,'status=', r.status_code if r else 'noresp')
    try:
        j=r.json()
        print('has error?', bool(j.get('error') or j.get('reason')) if isinstance(j,dict) else 'not dict')
        print('keys:', list(j.keys()))
        print('hourly_time_len', len(j.get('hourly',{}).get('time',[])))
    except Exception as e:
        print('json err', e, r.text[:400] if r else '')
    print('---')
