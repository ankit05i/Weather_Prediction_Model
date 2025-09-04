import requests
lat=32.2574; lon=77.17481
url='https://api.open-meteo.com/v1/forecast'
fields='temperature_2m,precipitation,weathercode'
params1={'latitude':lat,'longitude':lon,'hourly':fields,'timezone':'auto'}
params2={'latitude':lat,'longitude':lon,'hourly':fields,'timezone':'auto','forecast_days':1}
for p in (params1, params2):
    r=requests.get(url,params=p,timeout=10)
    print('params',p)
    print('status',r.status_code)
    j=r.json()
    print('keys',list(j.keys()))
    print('hourly_time_len',len(j.get('hourly',{}).get('time',[])))
    print('---')
