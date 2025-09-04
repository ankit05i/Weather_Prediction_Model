import pandas as pd
import numpy as np
from sklearn.ensemble import RandomForestRegressor
from sklearn.preprocessing import StandardScaler
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score
from sklearn.model_selection import train_test_split
from datetime import datetime, timedelta
import streamlit as st

class WeatherPredictor:
    def __init__(self):
        self.model = RandomForestRegressor(n_estimators=100, random_state=42)
        self.scaler = StandardScaler()
        self.is_trained = False
        self.feature_names = []
        self.last_metrics = {}
        
    def create_features(self, data):
        """Create features from weather data for machine learning"""
        try:
            df = pd.DataFrame(data)
            df['datetime'] = pd.to_datetime(df['datetime'])
            
            # Time-based features
            df['hour'] = df['datetime'].dt.hour
            df['day_of_year'] = df['datetime'].dt.dayofyear
            df['month'] = df['datetime'].dt.month
            df['season'] = df['month'].apply(self._get_season)
            
            # Cyclical encoding for time features
            df['hour_sin'] = np.sin(2 * np.pi * df['hour'] / 24)
            df['hour_cos'] = np.cos(2 * np.pi * df['hour'] / 24)
            df['day_sin'] = np.sin(2 * np.pi * df['day_of_year'] / 365)
            df['day_cos'] = np.cos(2 * np.pi * df['day_of_year'] / 365)
            
            # Lag features (previous values)
            for lag in [1, 2, 3]:
                df[f'temp_lag_{lag}'] = df['temperature'].shift(lag)
                df[f'humidity_lag_{lag}'] = df['humidity'].shift(lag)
                df[f'pressure_lag_{lag}'] = df['pressure'].shift(lag)
            
            # Rolling statistics
            for window in [3, 6, 12]:
                df[f'temp_rolling_mean_{window}'] = df['temperature'].rolling(window=window).mean()
                df[f'temp_rolling_std_{window}'] = df['temperature'].rolling(window=window).std()
                df[f'humidity_rolling_mean_{window}'] = df['humidity'].rolling(window=window).mean()
                df[f'pressure_rolling_mean_{window}'] = df['pressure'].rolling(window=window).mean()
            
            # Weather pattern features
            df['temp_change'] = df['temperature'].diff()
            df['pressure_change'] = df['pressure'].diff()
            df['humidity_change'] = df['humidity'].diff()
            
            # Interaction features
            df['temp_humidity_interaction'] = df['temperature'] * df['humidity'] / 100
            df['pressure_temp_ratio'] = df['pressure'] / (df['temperature'] + 273.15)  # Kelvin
            
            # Drop rows with NaN values (from lag features)
            df = df.dropna()
            
            return df
            
        except Exception as e:
            st.error(f"Error creating features: {str(e)}")
            return pd.DataFrame()
    
    def _get_season(self, month):
        """Convert month to season"""
        if month in [12, 1, 2]:
            return 0  # Winter
        elif month in [3, 4, 5]:
            return 1  # Spring
        elif month in [6, 7, 8]:
            return 2  # Summer
        else:
            return 3  # Autumn
    
    def prepare_training_data(self, data):
        """Prepare data for training"""
        try:
            df = self.create_features(data)
            
            if df.empty:
                return None, None
            
            # Select features for training
            feature_cols = [col for col in df.columns if col not in ['datetime', 'temperature', 'description', 'icon']]
            X = df[feature_cols]
            y = df['temperature']
            
            # Store feature names
            self.feature_names = feature_cols
            
            return X, y
            
        except Exception as e:
            st.error(f"Error preparing training data: {str(e)}")
            return None, None
    
    def train_model(self, data):
        """Train the weather prediction model"""
        try:
            X, y = self.prepare_training_data(data)
            
            if X is None or y is None:
                return False
            
            if len(X) < 10:
                st.warning("Insufficient data for training. Need at least 10 data points.")
                return False
            
            # Split data for validation
            if len(X) > 20:
                X_train, X_test, y_train, y_test = train_test_split(
                    X, y, test_size=0.2, random_state=42
                )
            else:
                X_train, X_test, y_train, y_test = X, X, y, y
            
            # Scale features
            X_train_scaled = self.scaler.fit_transform(X_train)
            X_test_scaled = self.scaler.transform(X_test)
            
            # Train model
            self.model.fit(X_train_scaled, y_train)
            
            # Calculate metrics
            y_pred = self.model.predict(X_test_scaled)
            
            self.last_metrics = {
                'mae': mean_absolute_error(y_test, y_pred),
                'mse': mean_squared_error(y_test, y_pred),
                'r2': r2_score(y_test, y_pred),
                'accuracy': max(0, 100 * (1 - mean_absolute_error(y_test, y_pred) / np.std(y_test))),
                'confidence': min(100, max(0, 100 * r2_score(y_test, y_pred))),
                'feature_importance': [
                    {'feature': name, 'importance': importance}
                    for name, importance in zip(self.feature_names, self.model.feature_importances_)
                ]
            }
            
            self.is_trained = True
            return True
            
        except Exception as e:
            st.error(f"Error training model: {str(e)}")
            return False
    
    def predict_weather(self, forecast_data, prediction_hours=24):
        """Generate weather predictions"""
        try:
            if not forecast_data:
                return []
            
            # Train model on forecast data
            if not self.is_trained:
                success = self.train_model(forecast_data)
                if not success:
                    return []
            
            # Create features for the entire dataset
            df = self.create_features(forecast_data)
            
            if df.empty:
                return []
            
            # Generate predictions for future time points
            predictions = []
            current_time = datetime.now()
            
            # Use the last available data point as base
            last_data = df.iloc[-1].copy()
            
            for hour in range(1, prediction_hours + 1):
                pred_time = current_time + timedelta(hours=hour)
                
                # Update time features
                last_data['hour'] = pred_time.hour
                last_data['day_of_year'] = pred_time.timetuple().tm_yday
                last_data['month'] = pred_time.month
                last_data['season'] = self._get_season(pred_time.month)
                
                # Update cyclical features
                last_data['hour_sin'] = np.sin(2 * np.pi * pred_time.hour / 24)
                last_data['hour_cos'] = np.cos(2 * np.pi * pred_time.hour / 24)
                last_data['day_sin'] = np.sin(2 * np.pi * pred_time.timetuple().tm_yday / 365)
                last_data['day_cos'] = np.cos(2 * np.pi * pred_time.timetuple().tm_yday / 365)
                
                # Prepare features for prediction
                feature_vector = last_data[self.feature_names].values.reshape(1, -1)
                
                # Handle any missing values
                feature_vector = np.nan_to_num(feature_vector)
                
                # Scale features
                feature_vector_scaled = self.scaler.transform(feature_vector)
                
                # Make prediction
                temp_pred = self.model.predict(feature_vector_scaled)[0]
                
                # Calculate confidence interval (simplified)
                prediction_std = np.std([self.model.estimators_[i].predict(feature_vector_scaled)[0] 
                                       for i in range(min(10, len(self.model.estimators_)))])
                
                confidence_lower = temp_pred - 1.96 * prediction_std
                confidence_upper = temp_pred + 1.96 * prediction_std
                
                prediction = {
                    'datetime': pred_time,
                    'temperature': round(temp_pred, 1),
                    'confidence_lower': round(confidence_lower, 1),
                    'confidence_upper': round(confidence_upper, 1),
                    'confidence_score': min(100, max(0.0, 100 - prediction_std * 10))
                }
                
                predictions.append(prediction)
                
                # Update lag features for next prediction
                last_data['temp_lag_1'] = temp_pred
                if hour > 1:
                    last_data['temp_lag_2'] = predictions[-2]['temperature'] if len(predictions) > 1 else last_data['temp_lag_1']
                if hour > 2:
                    last_data['temp_lag_3'] = predictions[-3]['temperature'] if len(predictions) > 2 else last_data['temp_lag_2']
            
            return predictions
            
        except Exception as e:
            st.error(f"Error generating predictions: {str(e)}")
            return []
    
    def get_model_metrics(self):
        """Get model performance metrics"""
        if not self.is_trained:
            return {
                'accuracy': 0,
                'mae': 0,
                'confidence': 0,
                'feature_importance': []
            }
        
        return self.last_metrics
    
    def update_model(self, new_data):
        """Update model with new data (online learning simulation)"""
        try:
            # In a real implementation, this would use incremental learning
            # For now, we'll retrain with the new data
            return self.train_model(new_data)
        except Exception as e:
            st.error(f"Error updating model: {str(e)}")
            return False
