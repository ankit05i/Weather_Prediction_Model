Weather Prediction Dashboard :
A simple web app to view real-time weather data and make AI-powered predictions for any city.

Features :
See current temperature, humidity, wind speed, and pressure for your chosen city.
Get weather forecasts and predictions for the next 6-48 hours.
Interactive charts for trends.
Dashboard built with Streamlit.

How to Run :
1. Clone or download this project folder.
2. Open a terminal in the project folder.
3. Create a virtual environment (optional but recommended):
     text : python -m venv .venv
             
Activate it:
On Windows: .venv\Scripts\activate
On Mac/Linux: source .venv/bin/activate

4. Install required Python libraries:
     text : pip install -r requirements.txt

5. Start the dashboard:
     text : streamlit run app.py

6. Use the sidebar to choose a city and prediction range.


Main Files :
app.py – Main dashboard application
weather_api.py – Gets weather data from the API
weather_model.py – AI model for prediction
utils.py – Helper functions (icons, temperature formatting, cache)

Requirements :
Python 3.11 or later

Internet connection :
Tips
For the most accurate data, update the weather_api.py to use the OpenWeatherMap API (requires free API key).

All settings and controls are in the sidebar in the app.