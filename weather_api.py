import requests
import os
from datetime import datetime, timedelta
import streamlit as st

class WeatherAPI:
    def __init__(self):
        self.base_url = "https://api.open-meteo.com/v1"
        self.geocoding_url = "https://geocoding-api.open-meteo.com/v1"
        
    def get_coordinates(self, city):
        """Get coordinates for a city using Open-Meteo geocoding"""
        try:
            url = f"{self.geocoding_url}/search"
            # Try a few strategies to increase chances of finding the correct place
            attempts = []
            attempts.append({'name': city, 'count': 1})
            attempts.append({'name': city, 'count': 5})
            # If the city looks like an Indian place (common in this app), try with country hint
            attempts.append({'name': f"{city}, IN", 'count': 5})

            for a in attempts:
                params = {
                    'name': a['name'],
                    'count': a.get('count', 1),
                    'language': 'en',
                    'format': 'json'
                }
                try:
                    response = requests.get(url, params=params, timeout=8)
                except requests.exceptions.RequestException:
                    response = None

                if response is None:
                    continue
                if response.status_code != 200:
                    continue

                data = response.json()
                results = data.get('results') or []
                if results:
                    # Prefer an exact name match where possible (case-insensitive)
                    for r in results:
                        if r.get('name', '').lower() == city.lower():
                            return {
                                'latitude': r['latitude'],
                                'longitude': r['longitude'],
                                'city': r.get('name'),
                                'country': r.get('country', ''),
                                'admin1': r.get('admin1', '')
                            }
                    # otherwise return the first reasonable candidate
                    r = results[0]
                    return {
                        'latitude': r['latitude'],
                        'longitude': r['longitude'],
                        'city': r.get('name'),
                        'country': r.get('country', ''),
                        'admin1': r.get('admin1', '')
                    }
            # no candidate found
            return None
                
        except requests.exceptions.RequestException as e:
            st.error(f"Network error: {str(e)}")
            return None
        except Exception as e:
            st.error(f"Error getting coordinates: {str(e)}")
            return None

    def get_location_candidates(self, city, count: int = 8):
        """Return a list of candidate locations from the geocoding API.

        Each item: {'latitude','longitude','name','country','admin1'}
        """
        try:
            url = f"{self.geocoding_url}/search"
            params = {'name': city, 'count': count, 'language': 'en', 'format': 'json'}
            r = requests.get(url, params=params, timeout=10)
            if r.status_code != 200:
                return []
            data = r.json()
            results = []
            for r in data.get('results', []):
                results.append({
                    'latitude': r.get('latitude'),
                    'longitude': r.get('longitude'),
                    'name': r.get('name'),
                    'country': r.get('country', ''),
                    'admin1': r.get('admin1', ''),
                    'elevation': r.get('elevation'),
                    'population': r.get('population')
                })
            return results
        except Exception:
            return []

    def get_current_weather_by_coords(self, coords: dict):
        """Fetch current weather by coordinates (lat/lon)."""
        try:
            if not coords or 'latitude' not in coords or 'longitude' not in coords:
                return None
            url = f"{self.base_url}/forecast"
            params = {
                'latitude': coords['latitude'],
                'longitude': coords['longitude'],
                'hourly': 'temperature_2m,apparent_temperature,relative_humidity_2m,relativehumidity_2m,precipitation,weathercode,weather_code,cloud_cover,cloudcover,pressure_msl,wind_speed_10m,wind_direction_10m',
                'current_weather': 'true',
                'timezone': 'auto'
            }
            r = requests.get(url, params=params, timeout=10)
            if r.status_code != 200:
                return None
            data = r.json()
            hourly = data.get('hourly', {})
            times = hourly.get('time', [])
            # pick nearest to current_weather time or now
            chosen_time = None
            if data.get('current_weather') and data['current_weather'].get('time'):
                chosen_time = data['current_weather']['time']
            if not chosen_time and times:
                chosen_time = times[0]

            def _hv(names, i):
                for n in names:
                    if n in hourly:
                        try:
                            return hourly[n][i]
                        except Exception:
                            return None
                return None

            # find index
            idx = None
            if chosen_time and times:
                try:
                    from datetime import datetime
                    ct = datetime.fromisoformat(chosen_time.replace('T', ' '))
                    idx = min(range(len(times)), key=lambda i: abs(datetime.fromisoformat(times[i].replace('T', ' ')) - ct))
                except Exception:
                    idx = 0

            if idx is None:
                return None

            weather_code = _hv(['weather_code', 'weathercode'], idx)
            try:
                description = self._get_weather_description(int(weather_code)) if weather_code is not None else 'Unknown'
            except Exception:
                description = 'Unknown'

            def _to_float(v):
                try:
                    return float(v)
                except Exception:
                    return None

            return {
                'city': coords.get('name'),
                'country': coords.get('country'),
                'temperature': _to_float(_hv(['temperature_2m'], idx) or data.get('current_weather', {}).get('temperature')),
                'feels_like': _to_float(_hv(['apparent_temperature'], idx) or data.get('current_weather', {}).get('temperature')),
                'humidity': _to_float(_hv(['relative_humidity_2m', 'relativehumidity_2m'], idx)),
                'pressure': _to_float(_hv(['pressure_msl'], idx)),
                'wind_speed': _to_float(_hv(['wind_speed_10m', 'windspeed_10m'], idx)),
                'wind_direction': _to_float(_hv(['wind_direction_10m', 'winddirection_10m'], idx)),
                'cloudiness': _to_float(_hv(['cloud_cover', 'cloudcover'], idx)),
                'description': description,
                'icon': self._get_weather_icon(int(weather_code)) if weather_code is not None else self._get_weather_icon(0),
                'timestamp': times[idx] if idx < len(times) else None
            }
        except Exception:
            return None

    def get_forecast_data_by_coords(self, coords: dict, hours=120):
        """Fetch hourly forecast list by coordinates."""
        try:
            if not coords or 'latitude' not in coords or 'longitude' not in coords:
                return []
            url = f"{self.base_url}/forecast"
            # Try full set first, then a minimal set if API returns errors
            # Do not include 'time' in the hourly parameter; Open-Meteo returns hourly.time automatically.
            field_variants = [
                'temperature_2m,apparent_temperature,relative_humidity_2m,relativehumidity_2m,precipitation,weathercode,weather_code,cloud_cover,cloudcover,pressure_msl,wind_speed_10m,wind_direction_10m',
                'temperature_2m,precipitation,weathercode'
            ]

            data = None
            for fields in field_variants:
                params = {
                    'latitude': coords['latitude'],
                    'longitude': coords['longitude'],
                    'hourly': fields,
                    'timezone': 'auto',
                    'forecast_days': min(16, (hours // 24) + 1)
                }
                try:
                    r = requests.get(url, params=params, timeout=10)
                except requests.exceptions.RequestException:
                    r = None
                if not r or r.status_code != 200:
                    continue
                try:
                    j = r.json()
                except Exception:
                    continue
                # Some error responses are 200 with an 'error' field or 'reason'
                if isinstance(j, dict) and (j.get('error') or j.get('reason')):
                    # try next variant
                    data = None
                    continue
                # success
                data = j
                break

            if not data:
                return []

            hourly = data.get('hourly', {})
            times = hourly.get('time', [])
            max_hours = min(len(times), hours)
            out = []
            for i in range(max_hours):
                def _hv(names):
                    for n in names:
                        if n in hourly:
                            try:
                                return hourly[n][i]
                            except Exception:
                                return None
                    return None

                wc = _hv(['weather_code', 'weathercode'])
                try:
                    desc = self._get_weather_description(int(wc)) if wc is not None else 'Unknown'
                except Exception:
                    desc = 'Unknown'
                out.append({
                    'datetime': times[i] if i < len(times) else None,
                    'temperature': _hv(['temperature_2m']),
                    'feels_like': _hv(['apparent_temperature']) or _hv(['temperature_2m']),
                    'humidity': _hv(['relative_humidity_2m', 'relativehumidity_2m']),
                    'pressure': _hv(['pressure_msl']),
                    'wind_speed': _hv(['wind_speed_10m', 'windspeed_10m']),
                    'cloudiness': _hv(['cloud_cover', 'cloudcover']),
                    'description': desc,
                    'icon': self._get_weather_icon(int(wc)) if wc is not None else self._get_weather_icon(0),
                    'rain': _hv(['precipitation']) or 0
                })
            return out
        except Exception:
            return []

    # Note: coordinate-based helper methods (location_candidates and *_by_coords)
    # were removed to keep the API simple and use city-name based fetching only.
    
    def get_current_weather(self, city):
        """Fetch current weather data for a given city"""
        try:
            # First get coordinates
            coords = self.get_coordinates(city)
            if not coords:
                return None
            
            # Get current weather
            url = f"{self.base_url}/forecast"
            # Request current_weather plus hourly fields so we can pick the nearest hourly
            params = {
                'latitude': coords['latitude'],
                'longitude': coords['longitude'],
                'hourly': 'temperature_2m,apparent_temperature,relative_humidity_2m,relativehumidity_2m,precipitation,weathercode,weather_code,cloud_cover,pressure_msl,wind_speed_10m,wind_direction_10m',
                'current_weather': 'true',
                'timezone': 'auto'
            }
            
            response = requests.get(url, params=params, timeout=10)
            if response.status_code == 200:
                data = response.json()
                # Use current_weather block if available for temperature and time
                current_block = data.get('current_weather') or {}

                # Helper to safely extract hourly variables (handles naming variants)
                hourly = data.get('hourly', {})
                def _get_hourly_var(var_names, idx):
                    for name in var_names:
                        if name in hourly:
                            try:
                                return hourly[name][idx]
                            except Exception:
                                return None
                    return None

                # Determine time index to use: prefer current_weather time, else nearest to now
                time_list = hourly.get('time', [])
                chosen_idx = None
                chosen_time = None

                if 'time' in current_block:
                    # current_block time format e.g. '2025-09-03T12:00'
                    ct = current_block['time']
                    # find exact or nearest index
                    for i, t in enumerate(time_list):
                        if t.startswith(ct.split('T')[0]):
                            # allow nearest hour by comparing full string
                            if t == ct or t.startswith(ct.replace('T', '')):
                                chosen_idx = i
                                chosen_time = t
                                break
                    if chosen_idx is None:
                        # fallback: find nearest by absolute time diff
                        try:
                            ct_dt = datetime.fromisoformat(ct.replace('T', ' '))
                            closest = min(range(len(time_list)), key=lambda i: abs(datetime.fromisoformat(time_list[i].replace('T', ' ')) - ct_dt))
                            chosen_idx = closest
                            chosen_time = time_list[closest]
                        except Exception:
                            chosen_idx = 0 if time_list else None
                            chosen_time = time_list[0] if time_list else None
                else:
                    # pick nearest to now
                    try:
                        now = datetime.now()
                        closest = min(range(len(time_list)), key=lambda i: abs(datetime.fromisoformat(time_list[i].replace('T', ' ')) - now))
                        chosen_idx = closest
                        chosen_time = time_list[closest]
                    except Exception:
                        chosen_idx = 0 if time_list else None
                        chosen_time = time_list[0] if time_list else None

                # Extract values, trying multiple possible hourly keys for compatibility
                temp = None
                feels_like = None
                humidity = None
                pressure = None
                wind_speed = None
                wind_direction = None
                cloudiness = None
                weather_code = None

                if chosen_idx is not None:
                    temp = _get_hourly_var(['temperature_2m'], chosen_idx)
                    feels_like = _get_hourly_var(['apparent_temperature', 'apparent-temp', 'apparentTemperature'], chosen_idx) or temp
                    humidity = _get_hourly_var(['relative_humidity_2m', 'relativehumidity_2m'], chosen_idx)
                    pressure = _get_hourly_var(['pressure_msl'], chosen_idx)
                    wind_speed = _get_hourly_var(['wind_speed_10m', 'windspeed_10m', 'wind_speed'], chosen_idx)
                    wind_direction = _get_hourly_var(['wind_direction_10m', 'winddirection_10m', 'wind_direction'], chosen_idx)
                    cloudiness = _get_hourly_var(['cloud_cover', 'cloudcover'], chosen_idx)
                    weather_code = _get_hourly_var(['weather_code', 'weathercode'], chosen_idx)

                # If still missing temperature, fall back to current_weather block
                if temp is None and 'temperature' in current_block:
                    temp = current_block.get('temperature')
                if weather_code is None and 'weathercode' in current_block:
                    weather_code = current_block.get('weathercode')

                # Map weather code to description/icon
                try:
                    description = self._get_weather_description(int(weather_code)) if weather_code is not None else 'Unknown'
                except Exception:
                    description = 'Unknown'
                icon = self._get_weather_icon(int(weather_code)) if weather_code is not None else self._get_weather_icon(0)

                # Build result with safe conversions
                def _to_float(v):
                    try:
                        return float(v)
                    except Exception:
                        return None

                return {
                    'city': coords['city'],
                    'country': coords['country'],
                    'temperature': _to_float(temp),
                    'feels_like': _to_float(feels_like),
                    'humidity': _to_float(humidity),
                    'pressure': _to_float(pressure),
                    'wind_speed': _to_float(wind_speed),
                    'wind_direction': _to_float(wind_direction),
                    'visibility': 10,  # Default visibility
                    'cloudiness': _to_float(cloudiness),
                    'description': description,
                    'icon': icon,
                    'timestamp': datetime.fromisoformat(chosen_time.replace('T', ' ')) if chosen_time else datetime.now()
                }
            else:
                return None
        except requests.exceptions.RequestException:
            return None
        except Exception:
            return None
    
    def get_forecast_data(self, city, hours=120):
        """Fetch forecast data for a given city"""
        coords = self.get_coordinates(city)
        if not coords:
            return []
        # Delegate to the coords-based implementation which contains retries/fallbacks
        return self.get_forecast_data_by_coords(coords, hours=hours)
    
    def _get_weather_description(self, weather_code):
        """Convert Open-Meteo weather code to description"""
        weather_codes = {
            0: 'Clear sky',
            1: 'Mainly clear',
            2: 'Partly cloudy',
            3: 'Overcast',
            45: 'Fog',
            48: 'Depositing rime fog',
            51: 'Light drizzle',
            53: 'Moderate drizzle',
            55: 'Dense drizzle',
            56: 'Light freezing drizzle',
            57: 'Dense freezing drizzle',
            61: 'Slight rain',
            63: 'Moderate rain',
            65: 'Heavy rain',
            66: 'Light freezing rain',
            67: 'Heavy freezing rain',
            71: 'Slight snow fall',
            73: 'Moderate snow fall',
            75: 'Heavy snow fall',
            77: 'Snow grains',
            80: 'Slight rain showers',
            81: 'Moderate rain showers',
            82: 'Violent rain showers',
            85: 'Slight snow showers',
            86: 'Heavy snow showers',
            95: 'Thunderstorm',
            96: 'Thunderstorm with slight hail',
            99: 'Thunderstorm with heavy hail'
        }
        return weather_codes.get(weather_code, 'Unknown')
    
    def _get_weather_icon(self, weather_code):
        """Convert Open-Meteo weather code to icon code"""
        # Map to OpenWeatherMap-style icon codes for compatibility
        icon_mapping = {
            0: '01d',  # Clear sky
            1: '02d',  # Mainly clear
            2: '03d',  # Partly cloudy
            3: '04d',  # Overcast
            45: '50d', # Fog
            48: '50d', # Rime fog
            51: '09d', # Light drizzle
            53: '09d', # Moderate drizzle
            55: '09d', # Dense drizzle
            56: '09d', # Light freezing drizzle
            57: '09d', # Dense freezing drizzle
            61: '10d', # Slight rain
            63: '10d', # Moderate rain
            65: '10d', # Heavy rain
            66: '10d', # Light freezing rain
            67: '10d', # Heavy freezing rain
            71: '13d', # Slight snow
            73: '13d', # Moderate snow
            75: '13d', # Heavy snow
            77: '13d', # Snow grains
            80: '09d', # Slight rain showers
            81: '09d', # Moderate rain showers
            82: '09d', # Violent rain showers
            85: '13d', # Slight snow showers
            86: '13d', # Heavy snow showers
            95: '11d', # Thunderstorm
            96: '11d', # Thunderstorm with hail
            99: '11d'  # Thunderstorm with heavy hail
        }
        return icon_mapping.get(weather_code, '01d')
    
    def get_historical_data(self, city, start_date, end_date):
        """Fetch historical weather data using Open-Meteo historical API"""
        try:
            # Get coordinates first
            coords = self.get_coordinates(city)
            if not coords:
                return None
            
            # Use historical API
            url = "https://archive-api.open-meteo.com/v1/archive"
            params = {
                'latitude': coords['latitude'],
                'longitude': coords['longitude'],
                'start_date': start_date.strftime('%Y-%m-%d'),
                'end_date': end_date.strftime('%Y-%m-%d'),
                'hourly': 'temperature_2m,relative_humidity_2m,pressure_msl,wind_speed_10m',
                'timezone': 'auto'
            }
            
            response = requests.get(url, params=params, timeout=10)
            
            if response.status_code == 200:
                data = response.json()
                hourly = data['hourly']
                historical_list = []
                
                for i in range(len(hourly['time'])):
                    historical_item = {
                        'datetime': datetime.fromisoformat(hourly['time'][i].replace('T', ' ')),
                        'temperature': hourly['temperature_2m'][i],
                        'humidity': hourly['relative_humidity_2m'][i],
                        'pressure': hourly['pressure_msl'][i],
                        'wind_speed': hourly['wind_speed_10m'][i]
                    }
                    historical_list.append(historical_item)
                
                return historical_list
            else:
                st.warning("Historical data not available. Using forecast data for model training.")
                return self.get_forecast_data(city)
            
        except Exception as e:
            st.warning(f"Error fetching historical data: {str(e)}. Using forecast data instead.")
            return self.get_forecast_data(city)
    
    def test_api_connection(self):
        """Test if the API is working"""
        try:
            test_data = self.get_current_weather("London")
            return test_data is not None
        except:
            return False
