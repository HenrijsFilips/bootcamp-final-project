# app/forecasting.py
import os
import pandas as pd
import numpy as np
import warnings
from datetime import date, timedelta
from typing import Dict, List, Optional, Tuple
from dotenv import load_dotenv
import snowflake.connector
from fastapi import HTTPException

# Forecasting libraries
from sklearn.linear_model import LinearRegression
from sklearn.metrics import mean_absolute_error, mean_squared_error
from sklearn.preprocessing import PolynomialFeatures
import statsmodels.api as sm
from statsmodels.tsa.arima.model import ARIMA
from statsmodels.tsa.seasonal import seasonal_decompose
from statsmodels.tsa.stattools import adfuller

# Suppress warnings for cleaner output
warnings.filterwarnings('ignore')

# Load environment variables
load_dotenv()

def connect_to_snowflake():
    """Connect to Snowflake database."""
    connection = snowflake.connector.connect(
        user=os.getenv("SNOWFLAKE_USER"),
        password=os.getenv("SNOWFLAKE_PASSWORD"),
        account=os.getenv("SNOWFLAKE_ACCOUNT"),
        warehouse="COMPUTE_WH",
        database="COVID19_DATA",
        schema="PUBLIC",
    )
    return connection

def get_time_series_data(country: str, metric: str = "cases", days_back: int = 365) -> pd.DataFrame:
    """
    Fetch time series data for a specific country and metric.
    
    Args:
        country: Country name
        metric: 'cases' or 'deaths'
        days_back: Number of days to look back
    
    Returns:
        DataFrame with date and value columns
    """
    try:
        conn = connect_to_snowflake()
        
        # Get date range
        max_df = pd.read_sql("SELECT MAX(DATE) AS max_date FROM JHU_COVID_19_TIMESERIES;", conn)
        dataset_max = pd.to_datetime(max_df['MAX_DATE'][0]).date()
        end_date = min(date.today(), dataset_max)
        start_date = end_date - timedelta(days=days_back)
        
        # Escape country name for SQL safety
        safe_country = str(country).replace("'", "''")
        
        # Determine case type
        case_type = 'Confirmed' if metric.lower() == 'cases' else 'Deaths'
        
        sql = f"""
        SELECT
            DATE,
            SUM(CASES) AS value
        FROM JHU_COVID_19_TIMESERIES
        WHERE COUNTRY_REGION = '{safe_country}'
          AND CASE_TYPE = '{case_type}'
          AND DATE BETWEEN '{start_date}' AND '{end_date}'
        GROUP BY DATE
        ORDER BY DATE;
        """
        
        df = pd.read_sql(sql, conn)
        conn.close()
        
        if df.empty:
            raise ValueError(f"No data found for {country} - {metric}")
        
        # Handle case sensitivity - Snowflake returns uppercase column names
        df.columns = [col.lower() for col in df.columns]
        
        # Convert date column and set as index
        df['date'] = pd.to_datetime(df['date'])
        df = df.set_index('date')
        
        # Forward fill missing values and ensure no negative values
        df['value'] = df['value'].fillna(method='ffill').fillna(0)
        df['value'] = df['value'].clip(lower=0)
        
        return df
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error fetching data: {str(e)}")

def check_stationarity(data: pd.Series) -> Dict[str, any]:
    """
    Check if time series is stationary using Augmented Dickey-Fuller test.
    
    Args:
        data: Time series data
        
    Returns:
        Dictionary with stationarity test results
    """
    try:
        result = adfuller(data.dropna())
        return {
            'adf_statistic': result[0],
            'p_value': result[1],
            'critical_values': result[4],
            'is_stationary': result[1] < 0.05
        }
    except Exception:
        return {
            'adf_statistic': None,
            'p_value': None,
            'critical_values': None,
            'is_stationary': False
        }

def linear_trend_forecast(data: pd.DataFrame, forecast_days: int = 30) -> Dict[str, any]:
    """
    Simple linear trend forecasting using linear regression.
    
    Args:
        data: DataFrame with datetime index and 'value' column
        forecast_days: Number of days to forecast
        
    Returns:
        Dictionary with forecast results
    """
    try:
        # Prepare data
        df = data.copy()
        df = df.reset_index()
        df['days'] = (df['DATE'] - df['DATE'].min()).dt.days
        
        # Fit linear regression
        X = df[['days']].values
        y = df['value'].values
        
        model = LinearRegression()
        model.fit(X, y)
        
        # Generate predictions for existing data
        y_pred = model.predict(X)
        
        # Calculate metrics
        mae = mean_absolute_error(y, y_pred)
        rmse = np.sqrt(mean_squared_error(y, y_pred))
        
        # Generate future predictions
        last_day = df['days'].max()
        future_days = np.array([[last_day + i] for i in range(1, forecast_days + 1)])
        future_predictions = model.predict(future_days)
        
        # Create future dates
        last_date = df['DATE'].max()
        future_dates = [last_date + timedelta(days=i) for i in range(1, forecast_days + 1)]
        
        # Calculate simple confidence intervals (±2 standard errors)
        residuals = y - y_pred
        std_error = np.std(residuals)
        confidence_interval = 2 * std_error
        
        return {
            'model_type': 'Linear Trend',
            'mae': float(mae),
            'rmse': float(rmse),
            'forecast_dates': future_dates,
            'forecast_values': future_predictions.tolist(),
            'confidence_upper': (future_predictions + confidence_interval).tolist(),
            'confidence_lower': np.maximum(future_predictions - confidence_interval, 0).tolist(),
            'historical_dates': df['DATE'].tolist(),
            'historical_values': df['value'].tolist(),
            'historical_predictions': y_pred.tolist()
        }
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Linear forecasting error: {str(e)}")

def polynomial_trend_forecast(data: pd.DataFrame, forecast_days: int = 30, degree: int = 2) -> Dict[str, any]:
    """
    Polynomial trend forecasting using polynomial regression.
    
    Args:
        data: DataFrame with datetime index and 'value' column
        forecast_days: Number of days to forecast
        degree: Polynomial degree
        
    Returns:
        Dictionary with forecast results
    """
    try:
        # Prepare data
        df = data.copy()
        df = df.reset_index()
        df['days'] = (df['DATE'] - df['DATE'].min()).dt.days
        
        # Create polynomial features
        poly_features = PolynomialFeatures(degree=degree)
        X = poly_features.fit_transform(df[['days']])
        y = df['value'].values
        
        # Fit polynomial regression
        model = LinearRegression()
        model.fit(X, y)
        
        # Generate predictions for existing data
        y_pred = model.predict(X)
        
        # Calculate metrics
        mae = mean_absolute_error(y, y_pred)
        rmse = np.sqrt(mean_squared_error(y, y_pred))
        
        # Generate future predictions
        last_day = df['days'].max()
        future_days = np.array([[last_day + i] for i in range(1, forecast_days + 1)])
        future_X = poly_features.transform(future_days)
        future_predictions = model.predict(future_X)
        
        # Ensure predictions are non-negative
        future_predictions = np.maximum(future_predictions, 0)
        
        # Create future dates
        last_date = df['DATE'].max()
        future_dates = [last_date + timedelta(days=i) for i in range(1, forecast_days + 1)]
        
        # Calculate confidence intervals
        residuals = y - y_pred
        std_error = np.std(residuals)
        confidence_interval = 2 * std_error
        
        return {
            'model_type': f'Polynomial Trend (degree {degree})',
            'mae': float(mae),
            'rmse': float(rmse),
            'forecast_dates': future_dates,
            'forecast_values': future_predictions.tolist(),
            'confidence_upper': (future_predictions + confidence_interval).tolist(),
            'confidence_lower': np.maximum(future_predictions - confidence_interval, 0).tolist(),
            'historical_dates': df['DATE'].tolist(),
            'historical_values': df['value'].tolist(),
            'historical_predictions': y_pred.tolist()
        }
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Polynomial forecasting error: {str(e)}")

def arima_forecast(data: pd.DataFrame, forecast_days: int = 30, 
                  order: Optional[Tuple[int, int, int]] = None) -> Dict[str, any]:
    """
    ARIMA time series forecasting.
    
    Args:
        data: DataFrame with datetime index and 'value' column
        forecast_days: Number of days to forecast
        order: ARIMA order (p, d, q). If None, will auto-select
        
    Returns:
        Dictionary with forecast results
    """
    try:
        # Prepare data
        ts_data = data['value'].copy()
        
        # Check for minimum data points
        if len(ts_data) < 30:
            raise ValueError("Insufficient data for ARIMA modeling (minimum 30 points required)")
        
        # Handle differencing if needed
        diff_data = ts_data
        d = 0
        
        # Auto-determine order if not provided
        if order is None:
            # Simple auto-selection based on data characteristics
            stationarity = check_stationarity(ts_data)
            
            if not stationarity['is_stationary']:
                diff_data = ts_data.diff().dropna()
                d = 1
                
                # Check again after differencing
                if not check_stationarity(diff_data)['is_stationary']:
                    diff_data = diff_data.diff().dropna()
                    d = 2
            
            # Simple heuristic for p and q
            p = min(3, len(ts_data) // 10)
            q = min(2, len(ts_data) // 15)
            order = (p, d, q)
        
        # Fit ARIMA model
        model = ARIMA(ts_data, order=order)
        fitted_model = model.fit()
        
        # Generate forecast
        forecast_result = fitted_model.forecast(steps=forecast_days, alpha=0.05)
        forecast_values = forecast_result
        
        # Get confidence intervals if available
        forecast_ci = fitted_model.get_forecast(steps=forecast_days, alpha=0.05).conf_int()
        
        # Generate fitted values for historical data
        fitted_values = fitted_model.fittedvalues
        
        # Calculate metrics on fitted values
        common_index = ts_data.index.intersection(fitted_values.index)
        if len(common_index) > 0:
            actual_subset = ts_data.loc[common_index]
            fitted_subset = fitted_values.loc[common_index]
            mae = mean_absolute_error(actual_subset, fitted_subset)
            rmse = np.sqrt(mean_squared_error(actual_subset, fitted_subset))
        else:
            mae = float('inf')
            rmse = float('inf')
        
        # Create future dates
        last_date = data.index[-1]
        future_dates = [last_date + timedelta(days=i) for i in range(1, forecast_days + 1)]
        
        # Ensure non-negative predictions
        forecast_values = np.maximum(forecast_values, 0)
        
        return {
            'model_type': f'ARIMA{order}',
            'mae': float(mae),
            'rmse': float(rmse),
            'forecast_dates': future_dates,
            'forecast_values': forecast_values.tolist() if hasattr(forecast_values, 'tolist') else [float(x) for x in forecast_values],
            'confidence_upper': forecast_ci.iloc[:, 1].tolist() if forecast_ci is not None else None,
            'confidence_lower': np.maximum(forecast_ci.iloc[:, 0], 0).tolist() if forecast_ci is not None else None,
            'historical_dates': data.index.tolist(),
            'historical_values': ts_data.tolist(),
            'historical_predictions': fitted_values.tolist() if len(fitted_values) > 0 else None,
            'model_summary': {
                'aic': float(fitted_model.aic),
                'bic': float(fitted_model.bic),
                'order': order
            }
        }
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"ARIMA forecasting error: {str(e)}")

def exponential_smoothing_forecast(data: pd.DataFrame, forecast_days: int = 30) -> Dict[str, any]:
    """
    Exponential smoothing forecasting using Holt's method.
    
    Args:
        data: DataFrame with datetime index and 'value' column
        forecast_days: Number of days to forecast
        
    Returns:
        Dictionary with forecast results
    """
    try:
        from statsmodels.tsa.holtwinters import ExponentialSmoothing
        
        ts_data = data['value'].copy()
        
        # Fit exponential smoothing model
        model = ExponentialSmoothing(ts_data, trend='add', seasonal=None, damped_trend=True)
        fitted_model = model.fit()
        
        # Generate forecast
        forecast_result = fitted_model.forecast(steps=forecast_days)
        
        # Get fitted values
        fitted_values = fitted_model.fittedvalues
        
        # Calculate metrics
        mae = mean_absolute_error(ts_data[1:], fitted_values[1:])  # Skip first value
        rmse = np.sqrt(mean_squared_error(ts_data[1:], fitted_values[1:]))
        
        # Create future dates
        last_date = data.index[-1]
        future_dates = [last_date + timedelta(days=i) for i in range(1, forecast_days + 1)]
        
        # Simple confidence intervals based on residuals
        residuals = ts_data[1:] - fitted_values[1:]
        std_error = np.std(residuals)
        confidence_interval = 2 * std_error
        
        forecast_values = np.maximum(forecast_result, 0)
        
        return {
            'model_type': 'Exponential Smoothing (Holt)',
            'mae': float(mae),
            'rmse': float(rmse),
            'forecast_dates': future_dates,
            'forecast_values': forecast_values.tolist(),
            'confidence_upper': (forecast_values + confidence_interval).tolist(),
            'confidence_lower': np.maximum(forecast_values - confidence_interval, 0).tolist(),
            'historical_dates': data.index.tolist(),
            'historical_values': ts_data.tolist(),
            'historical_predictions': fitted_values.tolist()
        }
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Exponential smoothing error: {str(e)}")

def ensemble_forecast(data: pd.DataFrame, forecast_days: int = 30) -> Dict[str, any]:
    """
    Ensemble forecasting combining multiple models.
    
    Args:
        data: DataFrame with datetime index and 'value' column
        forecast_days: Number of days to forecast
        
    Returns:
        Dictionary with ensemble forecast results
    """
    try:
        models = []
        weights = []
        
        # Linear trend (weight based on inverse RMSE)
        try:
            linear_result = linear_trend_forecast(data, forecast_days)
            models.append(linear_result)
            weights.append(1 / (linear_result['rmse'] + 1))  # Add 1 to avoid division by zero
        except:
            pass
        
        # Polynomial trend
        try:
            poly_result = polynomial_trend_forecast(data, forecast_days, degree=2)
            models.append(poly_result)
            weights.append(1 / (poly_result['rmse'] + 1))
        except:
            pass
        
        # Exponential smoothing
        try:
            exp_result = exponential_smoothing_forecast(data, forecast_days)
            models.append(exp_result)
            weights.append(1 / (exp_result['rmse'] + 1))
        except:
            pass
        
        if not models:
            raise ValueError("No models could be fitted successfully")
        
        # Normalize weights
        weights = np.array(weights)
        weights = weights / weights.sum()
        
        # Combine forecasts
        ensemble_forecast_values = np.zeros(forecast_days)
        ensemble_upper = np.zeros(forecast_days)
        ensemble_lower = np.zeros(forecast_days)
        
        for i, (model, weight) in enumerate(zip(models, weights)):
            ensemble_forecast_values += weight * np.array(model['forecast_values'])
            if model.get('confidence_upper'):
                ensemble_upper += weight * np.array(model['confidence_upper'])
                ensemble_lower += weight * np.array(model['confidence_lower'])
        
        # Calculate ensemble metrics (average of component metrics)
        avg_mae = np.mean([m['mae'] for m in models])
        avg_rmse = np.mean([m['rmse'] for m in models])
        
        # Create future dates
        last_date = data.index[-1]
        future_dates = [last_date + timedelta(days=i) for i in range(1, forecast_days + 1)]
        
        return {
            'model_type': 'Ensemble (Linear + Polynomial + Exponential)',
            'mae': float(avg_mae),
            'rmse': float(avg_rmse),
            'forecast_dates': future_dates,
            'forecast_values': ensemble_forecast_values.tolist(),
            'confidence_upper': ensemble_upper.tolist() if ensemble_upper.sum() > 0 else None,
            'confidence_lower': ensemble_lower.tolist() if ensemble_lower.sum() > 0 else None,
            'historical_dates': data.index.tolist(),
            'historical_values': data['value'].tolist(),
            'component_models': [m['model_type'] for m in models],
            'model_weights': weights.tolist()
        }
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Ensemble forecasting error: {str(e)}")

def get_forecast(country: str, metric: str = "cases", model_type: str = "ensemble", 
                forecast_days: int = 30, days_back: int = 365) -> Dict[str, any]:
    """
    Main forecasting function that routes to specific models.
    
    Args:
        country: Country name
        metric: 'cases' or 'deaths'
        model_type: 'linear', 'polynomial', 'arima', 'exponential', or 'ensemble'
        forecast_days: Number of days to forecast
        days_back: Historical data window
        
    Returns:
        Dictionary with forecast results
    """
    try:
        # Get time series data
        data = get_time_series_data(country, metric, days_back)
        
        # Route to appropriate forecasting method
        if model_type.lower() == 'linear':
            return linear_trend_forecast(data, forecast_days)
        elif model_type.lower() == 'polynomial':
            return polynomial_trend_forecast(data, forecast_days)
        elif model_type.lower() == 'arima':
            return arima_forecast(data, forecast_days)
        elif model_type.lower() == 'exponential':
            return exponential_smoothing_forecast(data, forecast_days)
        elif model_type.lower() == 'ensemble':
            return ensemble_forecast(data, forecast_days)
        else:
            raise ValueError(f"Unknown model type: {model_type}")
            
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Forecasting error: {str(e)}")

def get_available_countries() -> List[str]:
    """
    Get list of available countries for forecasting.
    
    Returns:
        List of country names
    """
    try:
        conn = connect_to_snowflake()
        sql = """
        SELECT DISTINCT COUNTRY_REGION
        FROM JHU_COVID_19_TIMESERIES
        WHERE COUNTRY_REGION IS NOT NULL
        ORDER BY COUNTRY_REGION;
        """
        df = pd.read_sql(sql, conn)
        conn.close()
        return df['COUNTRY_REGION'].tolist()
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error fetching countries: {str(e)}")
