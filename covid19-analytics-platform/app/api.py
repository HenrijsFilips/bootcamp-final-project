# app/api.py
import os
import pandas as pd
import snowflake.connector
from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException
from starlette.middleware.wsgi import WSGIMiddleware
from app.dashboard import get_dash_app
from datetime import date, timedelta
from app.data_exploration import run_full_eda, explore_dataset_structure, identify_data_gaps, augment_with_population_data, automated_eda
from app.user_data import (
    save_user_preference, get_user_preference,
    save_query, get_saved_queries
)
from app.forecasting import get_forecast, get_available_countries
# bring in the performance stuff to make things faster
from app.snowflake_performance import (
    get_optimized_global_summary, 
    get_optimized_country_data, 
    get_optimized_enhanced_data,
    get_performance_manager,
    analyze_query_performance,
    initialize_performance_optimization
)
# get the caching tools so we can save time
from app.cache import (
    cache_with_ttl, 
    get_cache_instance, 
    CacheConfig,
    cache_key_for_country_data,
    cache_key_for_global_summary
)
# bring in pattern finding tools
from app.pattern_recognition import CovidPatternRecognizer, find_covid_patterns

# load our secret config stuff
load_dotenv()

# make our web app
app = FastAPI()

# set up performance tools when app starts
@app.on_event("startup")
async def startup_event():
    """Initialize the performance optimization system when the app starts."""
    success = initialize_performance_optimization()
    if not success:
        print("Warning: Failed to initialize performance optimization system")

# basic way to connect to snowflake database
def connect_to_snowflake():
    """Legacy connection function - consider using get_performance_manager() instead."""
    connection = snowflake.connector.connect(
        user=os.getenv("SNOWFLAKE_USER"),
        password=os.getenv("SNOWFLAKE_PASSWORD"),
        account=os.getenv("SNOWFLAKE_ACCOUNT"),
        warehouse="COMPUTE_WH",
        database="COVID19_DATA",
        schema="PUBLIC",
    )
    return connection

# Get top countries with most cases - optimized version with caching
@cache_with_ttl(ttl=CacheConfig.MEDIUM_TTL, key_func=lambda top_n=10: cache_key_for_global_summary(top_n))
def global_summary(top_n=10):
    """
    Get global COVID-19 summary with Snowflake performance optimizations.
    
    Performance features:
    - Connection pooling and reuse
    - Query result caching (30 min TTL)
    - Optimized SQL with proper column selection
    - Small warehouse for efficient processing
    """
    try:
        return get_optimized_global_summary(top_n)
    except Exception as error:
        print(f"Optimized query failed, falling back to legacy method: {error}")
        # try the old way if the new way breaks
        sql = """
        SELECT
            COUNTRY_REGION,
            MAX(CASES) AS total_cases
        FROM JHU_COVID_19_TIMESERIES
        WHERE CASE_TYPE = 'Confirmed'
          AND LAST_REPORTED_FLAG = TRUE
        GROUP BY COUNTRY_REGION
        ORDER BY total_cases DESC
        LIMIT """ + str(int(top_n)) + ";"
        try:
            conn = connect_to_snowflake()
            df = pd.read_sql(sql, conn)
            conn.close()
            return df.to_dict('records')
        except Exception as fallback_error:
            raise HTTPException(status_code=500, detail=str(fallback_error))

# get covid data for one country. now faster with caching
@cache_with_ttl(ttl=CacheConfig.MEDIUM_TTL, key_func=lambda country, days_back=365: cache_key_for_country_data(country, days_back))
def country_data(country: str, days_back: int = 365):
    """
    get covid data for one specific country with speed improvements.
    
    what makes it fast:
    - smarter date filtering
    - picks right database size automatically
    - remembers results for 15 minutes
    - better database queries and indexing
    """
    try:
        return get_optimized_country_data(country, days_back)
    except Exception as error:
        print(f"Optimized country query failed, falling back to legacy method: {error}")
        # try the old way if the new way breaks
        try:
            conn = connect_to_snowflake()
            max_df = pd.read_sql("SELECT MAX(DATE) AS max_date FROM JHU_COVID_19_TIMESERIES;", conn)
            dataset_max = pd.to_datetime(max_df['MAX_DATE'][0]).date()
            end_date = min(date.today(), dataset_max)
            start_date = end_date - timedelta(days=days_back)

            # fix quotes so database query stays safe
            safe_country = str(country).replace("'", "''")

            # look for country code columns in the database
            schema_df = pd.read_sql("DESCRIBE TABLE JHU_COVID_19_TIMESERIES;", conn)
            candidate_iso_cols = [
                "ISO3166_1",
                "ISO3166_1_ALPHA_2",
                "ISO3166_1_ALPHA_3",
                "ISO_3166_1",
                "ISO2",
                "ISO3",
            ]
            available_cols = set(str(c).upper() for c in schema_df['name']) if 'name' in schema_df.columns else set()
            chosen_iso_col = next((c for c in candidate_iso_cols if c in available_cols), None)

            country_clause = f"COUNTRY_REGION = '{safe_country}'"
            if chosen_iso_col:
                country_clause = f"({country_clause} OR TO_VARCHAR({chosen_iso_col}) = '{safe_country}')"

            sql = f"""
            SELECT
                DATE,
                SUM(CASE WHEN CASE_TYPE='Confirmed' THEN CASES ELSE 0 END) AS cases,
                SUM(CASE WHEN CASE_TYPE='Deaths' THEN CASES ELSE 0 END) AS deaths
            FROM JHU_COVID_19_TIMESERIES
            WHERE {country_clause}
              AND DATE BETWEEN '{start_date}' AND '{end_date}'
            GROUP BY DATE
            ORDER BY DATE;
            """
            df = pd.read_sql(sql, conn)
            conn.close()
            return df.to_dict('records')
        except Exception as fallback_error:
            raise HTTPException(status_code=500, detail=str(fallback_error))

# do complete data analysis with caching
@cache_with_ttl(ttl=CacheConfig.SLOW_TTL)  # remember results for 1 hour because analysis takes time
def full_eda():
    try:
        return run_full_eda()
    except Exception as error:
        raise HTTPException(status_code=500, detail=str(error))

# find out what the data looks like with caching
@cache_with_ttl(ttl=CacheConfig.STABLE_TTL)  # keep results for 6 hours since structure stays same
def dataset_structure():
    try:
        return explore_dataset_structure()
    except Exception as error:
        raise HTTPException(status_code=500, detail=str(error))

# find missing data spots with caching
@cache_with_ttl(ttl=CacheConfig.SLOW_TTL)  # save results for 1 hour since finding gaps takes time
def data_gaps():
    try:
        return identify_data_gaps()
    except Exception as error:
        raise HTTPException(status_code=500, detail=str(error))

# get covid data plus population info. now optimized with caching
@cache_with_ttl(ttl=CacheConfig.SLOW_TTL)  # save for 1 hour since this data changes slowly
def enhanced_data():
    """
    Get enhanced COVID-19 data with population metrics using optimizations.
    
    Performance features:
    - Common Table Expressions (CTEs) for better performance
    - Proper JOIN optimization with INNER JOIN
    - Medium warehouse for complex aggregations
    - Long cache TTL (60 min) for less frequently changing data
    """
    try:
        return get_optimized_enhanced_data()
    except Exception as error:
        print(f"Optimized enhanced data query failed, falling back to legacy method: {error}")
        # use old method if new one breaks
        try:
            return augment_with_population_data()
        except Exception as fallback_error:
            raise HTTPException(status_code=500, detail=str(fallback_error))

# run automatic data analysis with caching
@cache_with_ttl(ttl=CacheConfig.SLOW_TTL)  # keep for 1 hour since auto analysis takes time
def auto_analysis():
    try:
        return automated_eda()
    except Exception as error:
        raise HTTPException(status_code=500, detail=str(error))

# prediction tools
def forecast_endpoint(
    country: str, 
    metric: str = "cases", 
    model_type: str = "ensemble", 
    forecast_days: int = 30, 
    days_back: int = 365
):
    """make predictions about future covid numbers for a country."""
    try:
        return get_forecast(country, metric, model_type, forecast_days, days_back)
    except Exception as error:
        raise HTTPException(status_code=500, detail=str(error))

@cache_with_ttl(ttl=CacheConfig.STABLE_TTL)  # save for 6 hours since country list stays same
def available_countries_endpoint():
    """get list of countries we can make predictions for."""
    try:
        return {"countries": get_available_countries()}
    except Exception as error:
        raise HTTPException(status_code=500, detail=str(error))

# tools to check how fast things are running
def performance_stats():
    """see how fast our database queries are running."""
    try:
        return analyze_query_performance()
    except Exception as error:
        raise HTTPException(status_code=500, detail=str(error))

def clear_query_cache():
    """clear saved query results to get fresh data."""
    try:
        manager = get_performance_manager()
        manager.clear_cache()
        return {"message": "Query cache cleared successfully", "timestamp": pd.Timestamp.now().isoformat()}
    except Exception as error:
        raise HTTPException(status_code=500, detail=str(error))

# easy cache tools for beginners
def cache_stats():
    """see how our cache is doing and what it remembers."""
    try:
        cache = get_cache_instance()
        stats = cache.get_stats()
        
        # remove old stuff to get real numbers
        expired_count = cache.cleanup_expired()
        
        # check stats again after cleaning
        updated_stats = cache.get_stats()
        
        return {
            "cache_info": {
                "description": "Simple in-memory cache for API responses",
                "cache_type": "Time-based TTL cache"
            },
            "statistics": updated_stats,
            "cleanup": {
                "expired_entries_removed": expired_count
            },
            "cache_ttl_config": {
                "realtime_data": f"{CacheConfig.REALTIME_TTL} seconds (5 minutes)",
                "medium_frequency": f"{CacheConfig.MEDIUM_TTL} seconds (15 minutes)", 
                "slow_changing": f"{CacheConfig.SLOW_TTL} seconds (1 hour)",
                "stable_data": f"{CacheConfig.STABLE_TTL} seconds (6 hours)"
            },
            "timestamp": pd.Timestamp.now().isoformat()
        }
    except Exception as error:
        raise HTTPException(status_code=500, detail=str(error))

def clear_cache():
    """clear our memory cache to get fresh data."""
    try:
        cache = get_cache_instance()
        old_stats = cache.get_stats()
        cache.clear()
        
        return {
            "message": "Simple cache cleared successfully",
            "cleared_entries": old_stats["total_entries"],
            "timestamp": pd.Timestamp.now().isoformat()
        }
    except Exception as error:
        raise HTTPException(status_code=500, detail=str(error))

def cache_health():
    """check if cache is healthy and give tips."""
    try:
        cache = get_cache_instance()
        stats = cache.get_stats()
        
        recommendations = []
        
        # simple health check and suggestions
        if stats["expired_entries"] > 10:
            recommendations.append("Consider running cache cleanup - many expired entries found")
        
        if stats["total_entries"] > 100:
            recommendations.append("Cache has many entries - monitor memory usage")
        elif stats["total_entries"] == 0:
            recommendations.append("Cache is empty - this is normal for a new system")
        
        hit_ratio = "Unknown (need to implement hit/miss tracking for detailed metrics)"
        
        return {
            "status": "healthy" if stats["expired_entries"] < 20 else "needs_attention",
            "statistics": stats,
            "hit_ratio": hit_ratio,
            "recommendations": recommendations,
            "memory_note": "This simple cache stores data in application memory",
            "timestamp": pd.Timestamp.now().isoformat()
        }
    except Exception as error:
        raise HTTPException(status_code=500, detail=str(error))

def warehouse_info():
    """see how we are using the database warehouse and get tips."""
    try:
        stats = analyze_query_performance()
        warehouse_usage = stats.get('warehouse_usage', {})
        
        recommendations = []
        if 'SMALL' in warehouse_usage and warehouse_usage['SMALL']['count'] > 10:
            recommendations.append("Consider using XSMALL warehouse for simple queries to reduce costs")
        if 'LARGE' in warehouse_usage and warehouse_usage['LARGE']['count'] < 5:
            recommendations.append("Large warehouse usage is low - consider using smaller warehouses")
        
        return {
            "warehouse_usage": warehouse_usage,
            "recommendations": recommendations,
            "available_sizes": ["XSMALL", "SMALL", "MEDIUM", "LARGE", "XLARGE"],
            "cost_guidance": {
                "XSMALL": "Lowest cost, good for simple queries",
                "SMALL": "Good balance for most analytical queries", 
                "MEDIUM": "Better for complex aggregations and joins",
                "LARGE": "Use for heavy computational workloads"
            }
        }
    except Exception as error:
        raise HTTPException(status_code=500, detail=str(error))

# pattern finding tools
@cache_with_ttl(ttl=CacheConfig.MEDIUM_TTL)  # save for 15 minutes
def pattern_summary(country: str = "United States", metric: str = "cases", days_back: int = 365):
    """
    Get a summary of all COVID-19 patterns for a country.
    
    This is the main pattern recognition endpoint that beginners should use.
    It finds rising trends, declining trends, peaks, and stable periods.
    """
    try:
        result = find_covid_patterns(country, metric, days_back)
        return result
    except Exception as error:
        raise HTTPException(status_code=500, detail=f"Pattern analysis error: {str(error)}")

@cache_with_ttl(ttl=CacheConfig.MEDIUM_TTL)
def rising_trends_endpoint(country: str = "United States", metric: str = "cases", 
                          min_days: int = 3, days_back: int = 365):
    """find times when covid cases were going up."""
    try:
        recognizer = CovidPatternRecognizer()
        try:
            result = recognizer.find_rising_trends(country, metric, min_days, days_back)
            return {"patterns": result, "count": len(result)}
        finally:
            recognizer.close_connection()
    except Exception as error:
        raise HTTPException(status_code=500, detail=f"Rising trends error: {str(error)}")

@cache_with_ttl(ttl=CacheConfig.MEDIUM_TTL)
def declining_trends_endpoint(country: str = "United States", metric: str = "cases", 
                             min_days: int = 3, days_back: int = 365):
    """find times when covid cases were going down."""
    try:
        recognizer = CovidPatternRecognizer()
        try:
            result = recognizer.find_declining_trends(country, metric, min_days, days_back)
            return {"patterns": result, "count": len(result)}
        finally:
            recognizer.close_connection()
    except Exception as error:
        raise HTTPException(status_code=500, detail=f"Declining trends error: {str(error)}")

@cache_with_ttl(ttl=CacheConfig.MEDIUM_TTL)
def peaks_endpoint(country: str = "United States", metric: str = "cases", days_back: int = 365):
    """find the highest points in covid data."""
    try:
        recognizer = CovidPatternRecognizer()
        try:
            result = recognizer.find_peaks(country, metric, days_back)
            return {"patterns": result, "count": len(result)}
        finally:
            recognizer.close_connection()
    except Exception as error:
        raise HTTPException(status_code=500, detail=f"Peaks analysis error: {str(error)}")

@cache_with_ttl(ttl=CacheConfig.MEDIUM_TTL)
def stable_periods_endpoint(country: str = "United States", metric: str = "cases", 
                           min_days: int = 7, max_change_percent: float = 5.0, days_back: int = 365):
    """find times when covid numbers stayed about the same."""
    try:
        recognizer = CovidPatternRecognizer()
        try:
            result = recognizer.find_stable_periods(country, metric, min_days, max_change_percent, days_back)
            return {"patterns": result, "count": len(result)}
        finally:
            recognizer.close_connection()
    except Exception as error:
        raise HTTPException(status_code=500, detail=f"Stable periods error: {str(error)}")

@cache_with_ttl(ttl=CacheConfig.STABLE_TTL)  # keep for 6 hours since countries stay the same
def pattern_countries_endpoint():
    """get list of countries we can analyze patterns for."""
    try:
        # use basic query to get country list
        from app.data_exploration import connect_to_snowflake
        import pandas as pd
        
        conn = connect_to_snowflake()
        countries_df = pd.read_sql("SELECT DISTINCT COUNTRY_REGION FROM JHU_COVID_19_TIMESERIES WHERE COUNTRY_REGION IS NOT NULL ORDER BY COUNTRY_REGION;", conn)
        conn.close()
        
        result = countries_df['COUNTRY_REGION'].tolist()
        return {"countries": result, "count": len(result)}
    except Exception as error:
        raise HTTPException(status_code=500, detail=f"Countries list error: {str(error)}")

# set up all our web routes with speed improvements
def setup_routes():
    # main data routes now faster
    app.add_api_route("/global-summary", global_summary, methods=["GET"])
    app.add_api_route("/country/{country}", country_data, methods=["GET"])
    
    # data analysis routes now faster
    app.add_api_route("/eda/full", full_eda, methods=["GET"])
    app.add_api_route("/eda/structure", dataset_structure, methods=["GET"])
    app.add_api_route("/eda/gaps", data_gaps, methods=["GET"])
    app.add_api_route("/eda/enhanced", enhanced_data, methods=["GET"])
    app.add_api_route("/eda/automated", auto_analysis, methods=["GET"])
    
    # prediction routes
    app.add_api_route("/forecast/{country}", forecast_endpoint, methods=["GET"])
    app.add_api_route("/forecast/countries", available_countries_endpoint, methods=["GET"])

    # user settings routes
    app.add_api_route("/user/{user_id}/preferences", get_user_preference, methods=["GET"])
    app.add_api_route("/user/{user_id}/preferences", save_user_preference, methods=["POST"])
    
    # saved searches routes
    app.add_api_route("/queries", get_saved_queries, methods=["GET"])
    app.add_api_route("/queries", save_query, methods=["POST"])
    
    # speed checking routes
    app.add_api_route("/performance/stats", performance_stats, methods=["GET"])
    app.add_api_route("/performance/cache/clear", clear_query_cache, methods=["POST"])
    app.add_api_route("/performance/warehouse", warehouse_info, methods=["GET"])
    
    # easy cache control routes for beginners
    app.add_api_route("/cache/stats", cache_stats, methods=["GET"])
    app.add_api_route("/cache/clear", clear_cache, methods=["POST"])
    app.add_api_route("/cache/health", cache_health, methods=["GET"])
    
    # pattern finding routes
    app.add_api_route("/patterns/{country}", pattern_summary, methods=["GET"])
    app.add_api_route("/patterns/{country}/rising", rising_trends_endpoint, methods=["GET"])
    app.add_api_route("/patterns/{country}/declining", declining_trends_endpoint, methods=["GET"])
    app.add_api_route("/patterns/{country}/peaks", peaks_endpoint, methods=["GET"])
    app.add_api_route("/patterns/{country}/stable", stable_periods_endpoint, methods=["GET"])
    app.add_api_route("/patterns/countries", pattern_countries_endpoint, methods=["GET"])

    # add the dashboard to our app
    dash_app = get_dash_app()
    app.mount("/dashboard", WSGIMiddleware(dash_app.server))

# put everything together
setup_routes()