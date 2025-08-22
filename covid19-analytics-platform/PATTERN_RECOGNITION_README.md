# COVID-19 Pattern Recognition - Task 9

This document explains the pattern recognition functionality implemented for identifying patterns within COVID-19 datasets using SQL MATCH_RECOGNIZE.

## Overview

Task 9 implements advanced pattern recognition capabilities to identify trends, peaks, valleys, and stable periods in COVID-19 time series data. The implementation uses Snowflake's MATCH_RECOGNIZE functionality to find complex patterns that would be difficult to detect with traditional queries.

## 🔍 What Patterns Can We Find?

### 1. Rising Trends 📈
- **Description**: Consecutive days where cases/deaths increase
- **Use Case**: Identify outbreak periods, emerging waves
- **Parameters**: Minimum consecutive days (default: 3)
- **Example**: Cases increasing for 5+ consecutive days

### 2. Declining Trends 📉
- **Description**: Consecutive days where cases/deaths decrease
- **Use Case**: Identify recovery periods, successful interventions
- **Parameters**: Minimum consecutive days (default: 3)
- **Example**: Deaths declining for 7+ consecutive days

### 3. Peaks ⛰️
- **Description**: Rise-then-fall patterns (mountain shape)
- **Use Case**: Identify wave peaks, outbreak crescendos
- **Components**: Rise duration, peak value, fall duration
- **Example**: Cases rising for 10 days, then falling for 8 days

### 4. Stable Periods 📊
- **Description**: Periods with minimal variation
- **Use Case**: Identify plateau phases, baseline periods
- **Parameters**: Maximum change percentage (default: 5%), minimum duration (default: 7 days)
- **Example**: Cases staying within 5% variation for 2+ weeks

## 🛠️ How to Use

### Web Dashboard
1. Start the application: `python -m uvicorn app.api:app --reload`
2. Visit: http://127.0.0.1:8000/dashboard
3. Scroll to "COVID-19 Pattern Recognition" section
4. Select country, metric, and time period
5. Click "Analyze Patterns" to see results

### API Endpoints

#### Get All Patterns
```bash
GET /patterns/{country}?metric=cases&days_back=365
```

#### Get Specific Pattern Types
```bash
GET /patterns/{country}/rising?metric=cases&min_days=3
GET /patterns/{country}/declining?metric=cases&min_days=3
GET /patterns/{country}/peaks?metric=cases
GET /patterns/{country}/stable?metric=cases&min_days=7&max_change_percent=5
```

#### Get Available Countries
```bash
GET /patterns/countries
```

### Python Examples
Run the example script to see pattern recognition in action:
```bash
python pattern_recognition_examples.py
```

## 📊 Example Results

### United States Cases Analysis (Last Year)
```
📊 Pattern Summary:
   📈 Rising trends: 12
   📉 Declining trends: 15
   ⛰️  Peaks: 8
   📊 Stable periods: 6

Recent Rising Trend:
   2024-01-15 to 2024-01-22
   Duration: 8 days
   Total increase: +245,832
   Average daily increase: +30,729
```

### Pattern Comparison Between Countries
```
Country         Total    Rising   Declining  Peaks    Stable
United States   41       12       15         8        6
India           38       10       14         9        5
Brazil          35       11       13         7        4
```

## 🔧 Technical Implementation

### SQL MATCH_RECOGNIZE Examples

#### Rising Trends Pattern
```sql
SELECT * FROM daily_data
MATCH_RECOGNIZE (
    ORDER BY DATE
    MEASURES
        FIRST(A.DATE) AS start_date,
        LAST(RUNNING_LAST(B.DATE)) AS end_date,
        COUNT(*) AS duration
    PATTERN (A B+)
    DEFINE
        B AS B.daily_value > PREV(B.daily_value)
)
```

#### Peak Pattern
```sql
SELECT * FROM daily_data
MATCH_RECOGNIZE (
    ORDER BY DATE
    PATTERN (UP+ PEAK DOWN+)
    DEFINE
        UP AS UP.daily_value > PREV(UP.daily_value),
        PEAK AS PEAK.daily_value > PREV(PEAK.daily_value),
        DOWN AS DOWN.daily_value < PREV(DOWN.daily_value)
)
```

### Files Structure
```
app/
├── pattern_recognition.py      # Main pattern recognition module
├── api.py                     # API endpoints (updated)
├── dashboard.py               # Dashboard integration (updated)
pattern_recognition_examples.py # Example usage script
PATTERN_RECOGNITION_README.md   # This documentation
```

## 🎯 Use Cases for Beginners

### 1. Public Health Analysis
- **Question**: "When did the third wave peak?"
- **Solution**: Use peak detection to identify wave patterns
- **Code**: `GET /patterns/United%20States/peaks?metric=cases`

### 2. Policy Effectiveness
- **Question**: "Did lockdown measures work?"
- **Solution**: Look for declining trends after policy dates
- **Code**: Compare patterns before/after specific dates

### 3. Outbreak Detection
- **Question**: "Are we seeing a new outbreak?"
- **Solution**: Monitor for new rising trends
- **Code**: `GET /patterns/{country}/rising?min_days=5`

### 4. Seasonal Patterns
- **Question**: "Does COVID have seasonal patterns?"
- **Solution**: Compare patterns across different time periods
- **Code**: Analyze same months across different years

## 🚀 Getting Started for Beginners

### Step 1: Basic Pattern Analysis
```python
from app.pattern_recognition import find_covid_patterns

# Find all patterns for United States
results = find_covid_patterns("United States", "cases", 365)
print(f"Total patterns found: {results['total_patterns']}")
```

### Step 2: Specific Pattern Types
```python
from app.pattern_recognition import get_rising_trends

# Find rising trends
trends = get_rising_trends("United States", "cases", min_days=5)
for trend in trends:
    print(f"Rising trend: {trend['start_date']} to {trend['end_date']}")
```

### Step 3: Web Interface
1. Open browser to http://127.0.0.1:8000/dashboard
2. Navigate to "Pattern Recognition" section
3. Select your country and preferences
4. Click "Analyze Patterns"

## 💡 Tips for Beginners

1. **Start Simple**: Begin with the basic pattern summary before diving into specific types
2. **Compare Countries**: Look at patterns across different countries to understand global trends
3. **Try Different Metrics**: Cases vs deaths often show different patterns
4. **Adjust Time Periods**: Recent patterns (90 days) vs historical patterns (365+ days)
5. **Understand Context**: Consider real-world events when interpreting patterns

## 🔍 Pattern Recognition vs Traditional Analysis

### Traditional Approach
```sql
-- Simple: Cases increasing from yesterday
SELECT * FROM covid_data 
WHERE new_cases > LAG(new_cases) OVER (ORDER BY date);
```

### Pattern Recognition Approach
```sql
-- Advanced: Find sequences of 5+ consecutive increasing days
SELECT * FROM covid_data
MATCH_RECOGNIZE (
    PATTERN (A B{4,})  -- A followed by 4+ B's
    DEFINE B AS B.new_cases > PREV(B.new_cases)
);
```

## 📈 Performance Notes

- **Caching**: All pattern endpoints are cached for 15 minutes
- **Limits**: Results limited to 20 patterns per type for performance
- **Optimization**: Uses optimized Snowflake queries with proper indexing
- **Timeouts**: API calls timeout after 30 seconds

## 🎓 Learning Objectives (Task 9)

By completing this pattern recognition implementation, you learn:

1. **SQL Pattern Matching**: How to use MATCH_RECOGNIZE for complex patterns
2. **Time Series Analysis**: Understanding trends, peaks, and cycles in data
3. **API Design**: Creating beginner-friendly endpoints for complex functionality
4. **Data Visualization**: Presenting pattern analysis results clearly
5. **Performance Optimization**: Caching and query optimization for real-time analysis

## 🔧 Troubleshooting

### Common Issues

1. **"No patterns found"**
   - Try a longer time period (increase days_back)
   - Try different minimum requirements (reduce min_days)
   - Check if data exists for the selected country

2. **"API connection error"**
   - Ensure the API server is running
   - Check the API_BASE_URL in your code
   - Verify Snowflake connection is working

3. **"Slow performance"**
   - Use shorter time periods for faster results
   - Check if caching is working properly
   - Consider using smaller datasets for testing

### Getting Help

1. Check the example script: `python pattern_recognition_examples.py`
2. Test API endpoints directly: http://127.0.0.1:8000/docs
3. Review the dashboard interface for visual feedback
4. Check the application logs for detailed error messages

## 🌟 Next Steps

After mastering basic pattern recognition, consider:

1. **Custom Patterns**: Modify the MATCH_RECOGNIZE queries for specific patterns
2. **Advanced Analytics**: Combine patterns with forecasting models
3. **Real-time Monitoring**: Set up alerts for specific pattern types
4. **Comparative Analysis**: Build tools to compare patterns across regions
5. **Machine Learning**: Use pattern features as inputs to ML models

---

**Happy Pattern Hunting! 🔍📊**
