# app/pattern_recognition.py
"""
pattern finding tools for covid data

this helps beginners find patterns in covid data without using complex
database commands. works with most snowflake setups.
"""

import os
import pandas as pd
import snowflake.connector
from typing import List, Dict, Any, Optional
from datetime import datetime, timedelta
from dotenv import load_dotenv

# get our secret settings
load_dotenv()

def connect_to_snowflake():
    """connect to the snowflake database."""
    connection = snowflake.connector.connect(
        user=os.getenv("SNOWFLAKE_USER"),
        password=os.getenv("SNOWFLAKE_PASSWORD"),
        account=os.getenv("SNOWFLAKE_ACCOUNT"),
        warehouse=os.getenv("SNOWFLAKE_WAREHOUSE", "COMPUTE_WH"),
        database=os.getenv("SNOWFLAKE_DATABASE", "COVID19_DATA"),
        schema=os.getenv("SNOWFLAKE_SCHEMA", "PUBLIC"),
    )
    return connection

class CovidPatternRecognizer:
    """
    finds patterns in covid data using simple database commands
    instead of complicated pattern matching stuff.
    """
    
    def __init__(self):
        self.conn = None
    
    def _get_connection(self):
        """get connection to the database."""
        if self.conn is None:
            self.conn = connect_to_snowflake()
        return self.conn
    
    def _get_daily_data(self, country: str, metric: str, days_back: int) -> pd.DataFrame:
        """get daily covid numbers ready for pattern analysis."""
        conn = self._get_connection()
        
        case_type = "Confirmed" if metric == "cases" else "Deaths"
        
        # find the latest date we have data for
        max_date_query = "SELECT MAX(DATE) as max_date FROM JHU_COVID_19_TIMESERIES"
        max_date_df = pd.read_sql(max_date_query, conn)
        max_date = max_date_df['MAX_DATE'].iloc[0]
        
        sql = f"""
        SELECT 
            DATE,
            SUM(CASES) as daily_value,
            LAG(SUM(CASES)) OVER (ORDER BY DATE) as prev_value,
            SUM(CASES) - LAG(SUM(CASES)) OVER (ORDER BY DATE) as daily_change
        FROM JHU_COVID_19_TIMESERIES
        WHERE COUNTRY_REGION = '{country}'
          AND CASE_TYPE = '{case_type}'
          AND DATE >= DATEADD(day, -{days_back}, '{max_date}')
          AND DATE <= '{max_date}'
          AND CASES IS NOT NULL
        GROUP BY DATE
        ORDER BY DATE;
        """
        
        df = pd.read_sql(sql, conn)
        return df
    
    def find_rising_trends(self, country: str = "United States", metric: str = "cases", 
                          min_days: int = 3, days_back: int = 365) -> List[Dict[str, Any]]:
        """find times when covid numbers kept going up."""
        try:
            df = self._get_daily_data(country, metric, days_back)
            
            if df.empty:
                return []
            
            # mark which days numbers went up
            df['is_rising'] = df['DAILY_CHANGE'] > 0
            
            # group days that went up in a row
            df['trend_group'] = (df['is_rising'] != df['is_rising'].shift()).cumsum()
            
            # look at each group of rising days
            trends = []
            for _, group in df.groupby('trend_group'):
                if group['is_rising'].iloc[0] and len(group) >= min_days:
                    start_date = group['DATE'].iloc[0]
                    end_date = group['DATE'].iloc[-1]
                    start_value = group['DAILY_VALUE'].iloc[0]
                    end_value = group['DAILY_VALUE'].iloc[-1]
                    total_increase = end_value - start_value
                    
                    trends.append({
                        "pattern_type": "Rising Trend",
                        "start_date": str(start_date),
                        "end_date": str(end_date),
                        "duration_days": len(group),
                        "start_value": int(start_value) if start_value else 0,
                        "end_value": int(end_value) if end_value else 0,
                        "total_increase": int(total_increase) if total_increase else 0,
                        "avg_daily_increase": round(float(total_increase) / len(group), 2) if total_increase else 0,
                        "metric": metric,
                        "country": country
                    })
            
            return sorted(trends, key=lambda x: x['start_date'], reverse=True)[:20]
            
        except Exception as e:
            print(f"Error finding rising trends: {e}")
            return []
    
    def find_declining_trends(self, country: str = "United States", metric: str = "cases", 
                             min_days: int = 3, days_back: int = 365) -> List[Dict[str, Any]]:
        """find times when covid numbers kept going down."""
        try:
            df = self._get_daily_data(country, metric, days_back)
            
            if df.empty:
                return []
            
            # mark which days numbers went down
            df['is_declining'] = df['DAILY_CHANGE'] < 0
            
            # group days that went down in a row
            df['trend_group'] = (df['is_declining'] != df['is_declining'].shift()).cumsum()
            
            # look at each group of declining days
            trends = []
            for _, group in df.groupby('trend_group'):
                if group['is_declining'].iloc[0] and len(group) >= min_days:
                    start_date = group['DATE'].iloc[0]
                    end_date = group['DATE'].iloc[-1]
                    start_value = group['DAILY_VALUE'].iloc[0]
                    end_value = group['DAILY_VALUE'].iloc[-1]
                    total_decrease = start_value - end_value
                    
                    trends.append({
                        "pattern_type": "Declining Trend",
                        "start_date": str(start_date),
                        "end_date": str(end_date),
                        "duration_days": len(group),
                        "start_value": int(start_value) if start_value else 0,
                        "end_value": int(end_value) if end_value else 0,
                        "total_decrease": int(total_decrease) if total_decrease else 0,
                        "avg_daily_decrease": round(float(total_decrease) / len(group), 2) if total_decrease else 0,
                        "metric": metric,
                        "country": country
                    })
            
            return sorted(trends, key=lambda x: x['start_date'], reverse=True)[:20]
            
        except Exception as e:
            print(f"Error finding declining trends: {e}")
            return []
    
    def find_peaks(self, country: str = "United States", metric: str = "cases", 
                   days_back: int = 365) -> List[Dict[str, Any]]:
        """find the highest points in covid data."""
        try:
            df = self._get_daily_data(country, metric, days_back)
            
            if df.empty or len(df) < 7:  # need at least 7 days to find real peaks
                return []
            
            # find the highest points
            df['is_peak'] = (
                (df['DAILY_VALUE'] > df['DAILY_VALUE'].shift(1)) &
                (df['DAILY_VALUE'] > df['DAILY_VALUE'].shift(-1)) &
                (df['DAILY_VALUE'] > df['DAILY_VALUE'].shift(2)) &
                (df['DAILY_VALUE'] > df['DAILY_VALUE'].shift(-2))
            )
            
            peaks = []
            peak_dates = df[df['is_peak']]['DATE'].tolist()
            
            for peak_date in peak_dates[-15:]:  # look at last 15 peaks
                peak_row = df[df['DATE'] == peak_date].iloc[0]
                peak_value = peak_row['DAILY_VALUE']
                
                # see how numbers went up then down around peak
                peak_idx = df[df['DATE'] == peak_date].index[0]
                
                # count days numbers went up before peak
                rise_days = 0
                for i in range(peak_idx - 1, -1, -1):
                    if i >= 0 and df.iloc[i]['DAILY_CHANGE'] > 0:
                        rise_days += 1
                    else:
                        break
                
                # count days numbers went down after peak
                fall_days = 0
                for i in range(peak_idx + 1, len(df)):
                    if i < len(df) and df.iloc[i]['DAILY_CHANGE'] < 0:
                        fall_days += 1
                    else:
                        break
                
                if rise_days >= 2 and fall_days >= 2:  # Meaningful peak
                    start_date = df.iloc[max(0, peak_idx - rise_days)]['DATE']
                    end_date = df.iloc[min(len(df) - 1, peak_idx + fall_days)]['DATE']
                    
                    peaks.append({
                        "pattern_type": "Peak",
                        "start_date": str(start_date),
                        "peak_date": str(peak_date),
                        "end_date": str(end_date),
                        "peak_value": int(peak_value) if peak_value else 0,
                        "rise_duration": rise_days,
                        "fall_duration": fall_days,
                        "total_duration": rise_days + fall_days + 1,
                        "metric": metric,
                        "country": country
                    })
            
            return sorted(peaks, key=lambda x: x['peak_date'], reverse=True)
            
        except Exception as e:
            print(f"Error finding peaks: {e}")
            return []
    
    def find_stable_periods(self, country: str = "United States", metric: str = "cases", 
                           min_days: int = 7, max_change_percent: float = 5.0, 
                           days_back: int = 365) -> List[Dict[str, Any]]:
        """find times when covid numbers stayed about the same."""
        try:
            df = self._get_daily_data(country, metric, days_back)
            
            if df.empty:
                return []
            
            # figure out how much numbers changed each day
            df['pct_change'] = abs(df['DAILY_CHANGE'] / df['DAILY_VALUE'].shift(1) * 100)
            df['is_stable'] = df['pct_change'] <= max_change_percent
            
            # group days when numbers stayed steady
            df['stable_group'] = (df['is_stable'] != df['is_stable'].shift()).cumsum()
            
            stable_periods = []
            for _, group in df.groupby('stable_group'):
                if group['is_stable'].iloc[0] and len(group) >= min_days:
                    start_date = group['DATE'].iloc[0]
                    end_date = group['DATE'].iloc[-1]
                    avg_value = group['DAILY_VALUE'].mean()
                    min_value = group['DAILY_VALUE'].min()
                    max_value = group['DAILY_VALUE'].max()
                    
                    stable_periods.append({
                        "pattern_type": "Stable Period",
                        "start_date": str(start_date),
                        "end_date": str(end_date),
                        "duration_days": len(group),
                        "avg_value": round(avg_value, 1),
                        "min_value": int(min_value),
                        "max_value": int(max_value),
                        "value_range": int(max_value - min_value),
                        "metric": metric,
                        "country": country
                    })
            
            return sorted(stable_periods, key=lambda x: x['start_date'], reverse=True)[:10]
            
        except Exception as e:
            print(f"Error finding stable periods: {e}")
            return []
    
    def get_pattern_summary(self, country: str = "United States", metric: str = "cases", 
                           days_back: int = 365) -> Dict[str, Any]:
        """get overview of all patterns we found."""
        try:
            rising = self.find_rising_trends(country, metric, days_back=days_back)
            declining = self.find_declining_trends(country, metric, days_back=days_back)
            peaks = self.find_peaks(country, metric, days_back=days_back)
            stable = self.find_stable_periods(country, metric, days_back=days_back)
            
            return {
                "country": country,
                "metric": metric,
                "analysis_period_days": days_back,
                "patterns_found": {
                    "rising_trends": {
                        "count": len(rising),
                        "examples": rising[:3]
                    },
                    "declining_trends": {
                        "count": len(declining),
                        "examples": declining[:3]
                    },
                    "peaks": {
                        "count": len(peaks),
                        "examples": peaks[:3]
                    },
                    "stable_periods": {
                        "count": len(stable),
                        "examples": stable[:3]
                    }
                },
                "total_patterns": len(rising) + len(declining) + len(peaks) + len(stable)
            }
            
        except Exception as e:
            print(f"Error generating pattern summary: {e}")
            return {
                "country": country,
                "metric": metric,
                "error": str(e),
                "patterns_found": {},
                "total_patterns": 0
            }
    
    def close_connection(self):
        """close connection to database."""
        if self.conn:
            self.conn.close()
            self.conn = None


# main function to find patterns easily
def find_covid_patterns(country: str = "United States", metric: str = "cases", 
                       days_back: int = 365) -> Dict[str, Any]:
    """
    easy way to find all covid patterns.
    """
    recognizer = CovidPatternRecognizer()
    try:
        return recognizer.get_pattern_summary(country, metric, days_back)
    finally:
        recognizer.close_connection()


if __name__ == "__main__":
    print("testing pattern finding tools...")
    
    # try finding patterns
    results = find_covid_patterns("United States", "cases", 180)
    print(f"Total patterns found: {results.get('total_patterns', 0)}")
    
    for pattern_type, data in results.get('patterns_found', {}).items():
        print(f"{pattern_type}: {data.get('count', 0)} patterns")
        for example in data.get('examples', [])[:1]:
            print(f"  Example: {example.get('start_date')} to {example.get('end_date')}")
