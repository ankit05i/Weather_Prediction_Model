import streamlit as st
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
from datetime import datetime, timedelta
import numpy as np
from weather_api import WeatherAPI
from weather_model import WeatherPredictor
from utils import format_temperature, get_weather_icon, cache_data
import time
import threading
import os
import sys
from openweather import get_current_weather as get_current_from_openweather
import json

# Auto-exit monitor: when there are no active browser sessions for a timeout period,
# the server process will exit. This uses Streamlit server internals when available.
Server = None
try:
    # import may not be resolvable by static checkers; guard at runtime
    from streamlit.server.server import Server  # type: ignore
except Exception:
    Server = None


def start_auto_exit_monitor(timeout_seconds: int = 30, check_interval: float = 2.0):
    """Start a background thread that exits the process when there are no active sessions.

    This function is best-effort: if Streamlit internals are unavailable it becomes a noop.
    """
    if Server is None:
        return

    def _monitor():
        last_active = time.time()
        while True:
            try:
                server = Server.get_current()
                # _session_info_by_id is an internal mapping of active sessions
                sessions = getattr(server, '_session_info_by_id', None)
                has_sessions = bool(sessions and len(sessions) > 0)

                if has_sessions:
                    last_active = time.time()
                else:
                    # no sessions: if we've been idle longer than timeout, exit
                    if time.time() - last_active > timeout_seconds:
                        print(f"No active sessions for {timeout_seconds}s, exiting.")
                        # Attempt graceful exit
                        try:
                            # flush and exit
                            sys.stdout.flush()
                        except Exception:
                            pass
                        os._exit(0)
            except Exception as e:
                # monitor should not crash the app; just log and sleep
                print(f"Auto-exit monitor error: {e}")
            time.sleep(check_interval)

    t = threading.Thread(target=_monitor, daemon=True)
    t.start()

# Page configuration
st.set_page_config(
    page_title="Weather Prediction Dashboard",
    page_icon="🌤️",
    layout="wide"
)

# Initialize session state
if 'weather_data' not in st.session_state:
    st.session_state.weather_data = None
if 'predictions' not in st.session_state:
    st.session_state.predictions = None
if 'last_update' not in st.session_state:
    st.session_state.last_update = None
if 'auto_exit_enabled' not in st.session_state:
    st.session_state.auto_exit_enabled = False
if 'auto_exit_timeout' not in st.session_state:
    st.session_state.auto_exit_timeout = 30
if 'auto_exit_started' not in st.session_state:
    st.session_state.auto_exit_started = False

# Server controls in sidebar
with st.sidebar.expander('Server Controls'):
    st.checkbox('Auto-exit when no clients', key='auto_exit_enabled', help='Automatically stop the Streamlit server when there are no connected browser sessions for the configured timeout')
    st.number_input('Auto-exit timeout (seconds)', min_value=5, max_value=3600, value=st.session_state.auto_exit_timeout, key='auto_exit_timeout')
    if st.button('Stop server now'):
        st.warning('Stopping server...')
        try:
            if Server is not None:
                srv = Server.get_current()
                # attempt a graceful stop if available
                try:
                    srv.stop()
                except Exception:
                    pass
        finally:
            # Force exit
            os._exit(0)

# Start the background monitor once if enabled
if st.session_state.auto_exit_enabled and not st.session_state.auto_exit_started:
    start_auto_exit_monitor(timeout_seconds=int(st.session_state.auto_exit_timeout))
    st.session_state.auto_exit_started = True

# Sidebar option to use OpenWeatherMap for current data
use_openweather = st.sidebar.checkbox('Use OpenWeatherMap for current weather', value=False, help='If enabled, fetch current weather from OpenWeatherMap (requires OPENWEATHER_API_KEY)')

# Initialize components
weather_api = WeatherAPI()
weather_model = WeatherPredictor()

# App title and description
st.title("🌤️ Weather Prediction Dashboard")
st.markdown("Real-time weather data with AI-powered forecasting")

# Sidebar for user inputs
st.sidebar.header("Settings")
city = st.sidebar.text_input("Enter City Name", value="London", help="Enter the city name for weather prediction")
prediction_hours = st.sidebar.slider("Prediction Hours", min_value=6, max_value=48, value=24, step=6)
auto_refresh = st.sidebar.checkbox("Auto-refresh (30s)", value=False)

# Auto-refresh logic
if auto_refresh:
    time.sleep(30)
    st.rerun()

# Refresh button
if st.sidebar.button("🔄 Refresh Data"):
    st.session_state.weather_data = None
    st.session_state.predictions = None
    st.session_state.last_update = None
    st.rerun()

# Main content area
if city:
    try:
        # First, attempt to disambiguate the city name by querying geocoding candidates
        selected_coords = None
        candidates = weather_api.get_location_candidates(city)
        if candidates:
            if len(candidates) > 1:
                # Offer a simple state/admin1 filter and require explicit choice to avoid wrong defaults
                admin_set = []
                for c in candidates:
                    a = c.get('admin1') or ''
                    if a not in admin_set and a != '':
                        admin_set.append(a)
                admin_options = ['(Any)'] + sorted(admin_set)
                selected_admin = st.sidebar.selectbox('Filter by state/region (optional)', admin_options, index=0)

                # Filter candidates by admin if selected
                filtered = [c for c in candidates if selected_admin == '(Any)' or c.get('admin1') == selected_admin]

                option_labels = [f"{c.get('name')}, {c.get('admin1') or ''}, {c.get('country') or ''}" for c in filtered]
                # Require an explicit choice to avoid accidentally using the first (often wrong) match
                option_labels = ["-- choose specific location --"] + option_labels
                choice = st.sidebar.selectbox('Multiple locations found — pick the correct location', option_labels, index=0)
                if choice != "-- choose specific location --":
                    sel_idx = option_labels.index(choice) - 1
                    selected_coords = filtered[sel_idx]
                else:
                    # If the user didn't explicitly choose, pick the highest-elevation candidate as a heuristic
                    try:
                        highest = max(filtered, key=lambda c: (c.get('elevation') or -9999))
                        selected_coords = highest
                    except Exception:
                        selected_coords = None
            else:
                selected_coords = candidates[0]

        with st.spinner("Fetching weather data..."):
            # If a specific coordinate candidate was selected, prefer fetching by coords
            if selected_coords is not None:
                current_weather = weather_api.get_current_weather_by_coords(selected_coords)
                forecast_data = weather_api.get_forecast_data_by_coords(selected_coords)
                st.session_state['data_source'] = 'Open-Meteo (coords)'
            else:
                # Fall back to city-name based fetch; allow OpenWeatherMap for current if enabled
                if use_openweather:
                    try:
                        current_weather = get_current_from_openweather(city)
                        st.session_state['data_source'] = 'OpenWeatherMap'
                    except Exception:
                        current_weather = weather_api.get_current_weather(city)
                        st.session_state['data_source'] = 'Open-Meteo (fallback)'
                else:
                    current_weather = weather_api.get_current_weather(city)
                    st.session_state['data_source'] = 'Open-Meteo'

                forecast_data = weather_api.get_forecast_data(city)
            
        # Show current weather if available; show detailed errors if either part failed
        had_current = bool(current_weather)
        had_forecast = bool(forecast_data)

        # Data source label
        data_source = st.session_state.get('data_source', 'Open-Meteo')
        st.sidebar.markdown(f"**Data source:** {data_source}")

        if had_current:
            # Emoji for current condition (from icon code)
            weather_emoji = get_weather_icon(current_weather.get('icon', '')) if current_weather else ''
            st.session_state.last_update = datetime.now()

            # Display current weather metrics even if forecast is missing
            col1, col2, col3, col4 = st.columns(4)
            with col1:
                try:
                    delta = current_weather.get('feels_like', current_weather.get('temperature')) - current_weather.get('temperature')
                    delta_label = f"{delta:.1f}°C feels like"
                except Exception:
                    delta_label = ''
                st.metric(label=f"{weather_emoji} 🌡️ Temperature", value=format_temperature(current_weather.get('temperature')), delta=delta_label)
            with col2:
                st.metric(label="💧 Humidity", value=f"{current_weather.get('humidity')}%")
            with col3:
                st.metric(label="🌪️ Wind Speed", value=f"{current_weather.get('wind_speed')} m/s")
            with col4:
                st.metric(label="☁️ Pressure", value=f"{current_weather.get('pressure')} hPa")

            st.markdown(f"### Current Conditions: {weather_emoji} {str(current_weather.get('description','')).title()}")

        # If forecast is available, continue to predictions and charts; otherwise show a helpful message
        if had_forecast:
            # Cache the data
            st.session_state.weather_data = {'current': current_weather, 'forecast': forecast_data}

            # Generate predictions
            with st.spinner("Generating AI predictions..."):
                predictions = weather_model.predict_weather(forecast_data, prediction_hours)
                st.session_state.predictions = predictions

            # Defensive data normalization for plotting
            try:
                # Normalize forecast dataframe
                forecast_df = pd.DataFrame(forecast_data) if isinstance(forecast_data, (list, tuple)) else pd.DataFrame()
                if not forecast_df.empty and 'datetime' in forecast_df.columns:
                    forecast_df['datetime'] = pd.to_datetime(forecast_df['datetime'])
                # Normalize predictions dataframe
                pred_df = pd.DataFrame(predictions) if isinstance(predictions, (list, tuple)) else pd.DataFrame()
                if not pred_df.empty and 'datetime' in pred_df.columns:
                    pred_df['datetime'] = pd.to_datetime(pred_df['datetime'])
            except Exception as e:
                # keep original variables if normalization fails
                forecast_df = pd.DataFrame(forecast_data) if isinstance(forecast_data, (list, tuple)) else pd.DataFrame()
                pred_df = pd.DataFrame(predictions) if isinstance(predictions, (list, tuple)) else pd.DataFrame()

            # Debug summary removed per user request

            # Create tabs for different views (predictions, trends, performance, raw)
            tab1, tab2, tab3, tab4 = st.tabs(["📊 Predictions", "📈 Trends", "🎯 Model Performance", "📋 Raw Data"])

            with tab1:
                st.header("Weather Predictions")
                if not pred_df.empty:
                    # Use the normalized pred_df

                    # Temperature prediction chart
                    fig_temp = go.Figure()

                    # Add actual forecast data
                    forecast_df = pd.DataFrame(forecast_data)
                    # Ensure datetime column exists
                    if 'datetime' in forecast_df.columns:
                        forecast_df['datetime'] = pd.to_datetime(forecast_df['datetime'])
                        fig_temp.add_trace(go.Scatter(
                            x=forecast_df['datetime'],
                            y=forecast_df['temperature'],
                            mode='lines+markers',
                            name='Forecast Data',
                            line=dict(color='blue', width=2)
                        ))

                    # Add predictions
                    fig_temp.add_trace(go.Scatter(
                        x=pred_df['datetime'],
                        y=pred_df['temperature'],
                        mode='lines+markers',
                        name='AI Predictions',
                        line=dict(color='red', width=2, dash='dash')
                    ))

                    # Add confidence interval if present
                    if 'confidence_lower' in pred_df.columns and 'confidence_upper' in pred_df.columns:
                        fig_temp.add_trace(go.Scatter(
                            x=pred_df['datetime'].tolist() + pred_df['datetime'].tolist()[::-1],
                            y=pred_df['confidence_upper'].tolist() + pred_df['confidence_lower'].tolist()[::-1],
                            fill='toself',
                            fillcolor='rgba(255,0,0,0.1)',
                            line=dict(color='rgba(255,255,255,0)'),
                            name='Confidence Interval'
                        ))

                    fig_temp.update_layout(
                        title=f'Temperature Predictions (next {prediction_hours} hours)',
                        xaxis_title='Time',
                        yaxis_title='Temperature (°C)',
                        hovermode='x unified'
                    )

                    st.plotly_chart(fig_temp, use_container_width=True)

                    # Prediction summary (next 6h and 24h)
                    colA, colB = st.columns(2)
                    # Use a rounded 'now' to align hourly windows
                    now = datetime.now().replace(minute=0, second=0, microsecond=0)

                    # Prepare a combined dataframe preferring forecast data when available
                    combined = pd.DataFrame()
                    try:
                        fdf = forecast_df.copy() if 'forecast_df' in locals() else pd.DataFrame(forecast_data)
                        if not fdf.empty and 'datetime' in fdf.columns:
                            fdf['datetime'] = pd.to_datetime(fdf['datetime'])
                            # coerce numeric
                            if 'temperature' in fdf.columns:
                                fdf['temperature'] = pd.to_numeric(fdf['temperature'], errors='coerce')
                        else:
                            fdf = pd.DataFrame()
                    except Exception:
                        fdf = pd.DataFrame()

                    try:
                        pdf = pred_df.copy() if not pred_df.empty else pd.DataFrame(predictions)
                        if not pdf.empty and 'datetime' in pdf.columns:
                            pdf['datetime'] = pd.to_datetime(pdf['datetime'])
                            if 'temperature' in pdf.columns:
                                pdf['temperature'] = pd.to_numeric(pdf['temperature'], errors='coerce')
                        else:
                            pdf = pd.DataFrame()
                    except Exception:
                        pdf = pd.DataFrame()

                    # Combine: use forecast rows first (chronological), then predictions
                    if not fdf.empty and not pdf.empty:
                        combined = pd.concat([fdf[['datetime', 'temperature']], pdf[['datetime', 'temperature']]], ignore_index=True)
                    elif not fdf.empty:
                        combined = fdf[['datetime', 'temperature']].copy()
                    elif not pdf.empty:
                        combined = pdf[['datetime', 'temperature']].copy()
                    else:
                        combined = pd.DataFrame()

                    # Drop rows with NaN temperature
                    if not combined.empty:
                        combined = combined.dropna(subset=['temperature'])
                        # Sort by datetime
                        combined = combined.sort_values('datetime')

                    with colA:
                        st.subheader("Next 6 Hours")
                        end6 = now + timedelta(hours=6)
                        window6 = combined[(combined['datetime'] > now) & (combined['datetime'] <= end6)] if not combined.empty else pd.DataFrame()
                        if not window6.empty:
                            avg_temp = window6['temperature'].mean()
                            max_temp = window6['temperature'].max()
                            min_temp = window6['temperature'].min()
                            st.write(f"**Average:** {avg_temp:.1f}°C")
                            st.write(f"**High:** {max_temp:.1f}°C")
                            st.write(f"**Low:** {min_temp:.1f}°C")
                        else:
                            st.write("No forecast/prediction rows in next 6 hours")

                    with colB:
                        st.subheader("Next 24 Hours")
                        end24 = now + timedelta(hours=24)
                        window24 = combined[(combined['datetime'] > now) & (combined['datetime'] <= end24)] if not combined.empty else pd.DataFrame()
                        if not window24.empty:
                            avg_temp = window24['temperature'].mean()
                            max_temp = window24['temperature'].max()
                            min_temp = window24['temperature'].min()
                            st.write(f"**Average:** {avg_temp:.1f}°C")
                            st.write(f"**High:** {max_temp:.1f}°C")
                            st.write(f"**Low:** {min_temp:.1f}°C")
                        else:
                            st.write("No forecast/prediction rows in next 24 hours")

                else:
                    st.write("No predictions available")

            with tab2:
                st.header("Weather Trends")
                if forecast_data:
                    df = pd.DataFrame(forecast_data)
                    if 'datetime' in df.columns:
                        df['datetime'] = pd.to_datetime(df['datetime'])

                    # Multi-parameter chart
                    fig_multi = go.Figure()
                    if 'datetime' in df.columns and 'temperature' in df.columns:
                        fig_multi.add_trace(go.Scatter(
                            x=df['datetime'],
                            y=df['temperature'],
                            mode='lines+markers',
                            name='Temperature (°C)',
                            yaxis='y'
                        ))
                    if 'datetime' in df.columns and 'humidity' in df.columns:
                        fig_multi.add_trace(go.Scatter(
                            x=df['datetime'],
                            y=df['humidity'],
                            mode='lines+markers',
                            name='Humidity (%)',
                            yaxis='y2'
                        ))

                    fig_multi.update_layout(
                        title='Weather Parameters Over Time',
                        xaxis_title='Time',
                        yaxis=dict(title='Temperature (°C)', side='left'),
                        yaxis2=dict(title='Humidity (%)', side='right', overlaying='y'),
                        hovermode='x unified'
                    )
                    st.plotly_chart(fig_multi, use_container_width=True)

                    # Correlation matrix
                    st.subheader("Parameter Correlations")
                    numeric_cols = [c for c in ['temperature', 'humidity', 'pressure', 'wind_speed'] if c in df.columns]
                    if len(numeric_cols) > 1:
                        corr_matrix = df[numeric_cols].corr()
                        fig_corr = px.imshow(corr_matrix, title="Weather Parameter Correlations", color_continuous_scale="RdBu_r", aspect='auto')
                        st.plotly_chart(fig_corr, use_container_width=True)
                else:
                    st.write("No forecast data to show trends.")

            with tab3:
                st.header("Model Performance")
                if predictions:
                    metrics = weather_model.get_model_metrics()
                    col1, col2, col3 = st.columns(3)
                    with col1:
                        st.metric("Model Accuracy", f"{metrics.get('accuracy', 0):.2f}%")
                    with col2:
                        st.metric("Mean Absolute Error", f"{metrics.get('mae', 0):.2f}°C")
                    with col3:
                        st.metric("Confidence Score", f"{metrics.get('confidence', 0):.2f}")

                    if 'feature_importance' in metrics:
                        st.subheader("Feature Importance")
                        importance_df = pd.DataFrame(metrics['feature_importance'])
                        fig_imp = px.bar(importance_df, x='importance', y='feature', orientation='h', title='Feature Importance')
                        st.plotly_chart(fig_imp, use_container_width=True)
                else:
                    st.write("No model predictions available to evaluate.")

            with tab4:
                st.header("Raw Data")
                st.subheader("Current Weather")
                if current_weather:
                    st.json(current_weather)
                else:
                    st.write("No current weather data")

                st.subheader("Forecast Data")
                if forecast_data:
                    st.dataframe(pd.DataFrame(forecast_data))
                else:
                    st.write("No forecast data")

                st.subheader("Predictions")
                if predictions:
                    st.dataframe(pd.DataFrame(predictions))
                else:
                    st.write("No predictions")
        else:
            # Forecast missing
            st.warning("⚠️ Forecast data not available. Predictions and trend charts are skipped.")
            # Show diagnostic info to help debugging
            if locals().get('selected_coords'):
                st.info("Selected coordinates used:")
                st.json(selected_coords)
            else:
                st.info("No specific coordinate candidate was selected; city-name geocoding was used.")

            # Show geocoding candidates and coordinates for debugging
            try:
                st.subheader("Geocoding candidates")
                cands = weather_api.get_location_candidates(city)
                if cands:
                    st.json(cands)
                else:
                    st.write("(no candidates returned)")

                st.subheader("Resolved coordinates (single) — get_coordinates")
                single = weather_api.get_coordinates(city)
                if single:
                    st.json(single)
                    # try a coords-based forecast fetch to see if API returns data
                    st.subheader("Quick coords-based forecast check (first 6 rows)")
                    try:
                        quick = weather_api.get_forecast_data_by_coords(single, hours=6)
                        if quick:
                            st.dataframe(pd.DataFrame(quick))
                        else:
                            st.write("No forecast rows returned for resolved coordinates")
                    except Exception as e:
                        st.write(f"Coords-based forecast fetch error: {e}")
                else:
                    st.write("get_coordinates returned no result")
            except Exception as e:
                st.write(f"Error while running diagnostics: {e}")

            st.info("Run `python debug_raw.py <CityName>` to see raw geocoding and forecast JSON; paste output here if you need help.")
            
    except Exception as e:
        st.error(f"❌ Error: {str(e)}")
        st.info("Please check your internet connection and API configuration.")

else:
    st.info("👆 Please enter a city name in the sidebar to get started.")
    
    # Show sample dashboard
    st.markdown("### 🌟 Features")
    st.markdown("""
    - **Real-time Weather Data**: Current conditions from reliable weather APIs
    - **AI Predictions**: Machine learning-powered forecasts for 6-48 hours
    - **Interactive Charts**: Visualize weather trends and predictions
    - **Model Performance**: Track prediction accuracy and confidence
    - **Auto-refresh**: Keep data updated automatically
    """)

# Footer
st.markdown("---")
st.markdown("Built with Streamlit • Powered by Open-Meteo Free API")
