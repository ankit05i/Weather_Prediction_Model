import argparse
import json
from datetime import datetime, timedelta


def main():
    parser = argparse.ArgumentParser(description='Quick tester for WeatherAPI')
    parser.add_argument('city', nargs='?', default='London', help='City name to query')
    # Use parse_known_args so accidental extra shell tokens (e.g. "streamlit run app.py")
    # appended to the command won't cause the script to exit with an argparse error.
    args, unknown = parser.parse_known_args()
    if unknown:
        print(f"Warning: ignoring unrecognized arguments: {unknown}")

    try:
        # Import here to avoid import-time errors if dependencies aren't installed
        from weather_api import WeatherAPI
    except Exception as e:
        err_str = str(e)
        print('Error importing WeatherAPI. Make sure dependencies are installed.')
        # Detect common missing-module scenario and provide actionable install steps
        if isinstance(e, ModuleNotFoundError) or 'No module named' in err_str or 'requests' in err_str:
            print(f"Missing package or import error: {err_str}")
            print("\nQuick fix (PowerShell) — from project root:")
            print("python -m venv .venv")
            print(".venv\\Scripts\\Activate.ps1")
            print("pip install -r requirements.txt")
            print("\nOr install just the missing package, e.g.: pip install requests")
        else:
            print(err_str)
        return

    api = WeatherAPI()

    print(f"Testing API connection for city: {args.city}\n")

    # Show resolved coordinates to help debug wrong-location issues
    coords = api.get_coordinates(args.city)
    if coords:
        print('Resolved location:')
        print(json.dumps(coords, indent=2))
    else:
        print('Could not resolve coordinates for the city.')

    current = api.get_current_weather(args.city)
    if current:
        print('Current weather:')
        print(json.dumps(current, default=str, indent=2))
    else:
        print('Failed to fetch current weather. See messages above for errors.')

    print('\nFetching a short forecast (next 12 hours)...')
    forecast = api.get_forecast_data(args.city, hours=12)
    if forecast:
        # Show first 3 forecast entries for brevity
        print(json.dumps(forecast[:3], default=str, indent=2))
    else:
        print('Failed to fetch forecast data.')


if __name__ == '__main__':
    main()
