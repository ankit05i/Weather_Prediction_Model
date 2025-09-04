import requests
lat=32.2574; lon=77.17481
url='https://api.open-meteo.com/v1/forecast'
params={'latitude':lat,'longitude':lon,'hourly':'temperature_2m,precipitation,weathercode','timezone':'auto'}
resp=requests.get(url,params=params,timeout=10)
print('status',resp.status_code)
try:
    j=resp.json()
    print('keys',list(j.keys()))
    if 'hourly' in j:
        print('hourly_time_len', len(j['hourly'].get('time',[])))
        print('sample_time', j['hourly'].get('time',[])[:3])
except Exception as e:
    print('resp_text',resp.text[:1000])
