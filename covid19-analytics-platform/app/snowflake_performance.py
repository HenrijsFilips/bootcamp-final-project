# app/snowflake_performance.py
"""
Snowflake Performance Optimization Module

This module implements various Snowflake-specific performance optimization features
for the COVID-19 analytics platform.
"""

import os
import time
import logging
from typing import Dict, List, Optional, Any
from datetime import datetime, timedelta
import pandas as pd
import snowflake.connector
from snowflake.connector import DictCursor
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

# Set up logging for performance monitoring
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


# I'm creating a single, simple function to connect to Snowflake.
# This is easier to manage than a complex class with connection pooling.
# For this project, a single connection function is enough.

def get_snowflake_connection(warehouse_size: str = "SMALL") -> snowflake.connector.SnowflakeConnection:
    """
    Get a simple Snowflake connection.

    Args:
        warehouse_size: The size of the warehouse to use (e.g., "XSMALL", "SMALL").

    Returns:
        A Snowflake connection object.
    """
    try:
        connection = snowflake.connector.connect(
            user=os.getenv("SNOWFLAKE_USER"),
            password=os.getenv("SNOWFLAKE_PASSWORD"),
            account=os.getenv("SNOWFLAKE_ACCOUNT"),
            warehouse=warehouse_size,
            database="COVID19_DATA",
            schema="PUBLIC",
        )
        logger.info(f"Successfully connected to Snowflake with warehouse: {warehouse_size}")
        return connection
    except Exception as e:
        logger.error(f"Failed to connect to Snowflake: {e}")
        raise


# This function will run our SQL queries. I've added some basic error handling
# and logging to help debug any issues. I'm using a DictCursor so that I can
# access the results by column name, which is more readable.

def execute_query(query: str, params: Optional[tuple] = None, warehouse_size: str = "SMALL") -> pd.DataFrame:
    """
    Executes a query on Snowflake and returns the results as a Pandas DataFrame.

    Args:
        query: The SQL query to execute.
        params: Optional parameters to pass to the query.
        warehouse_size: The warehouse size to use for the query.

    Returns:
        A Pandas DataFrame with the query results.
    """
    start_time = time.time()
    try:
        conn = get_snowflake_connection(warehouse_size)
        cursor = conn.cursor(DictCursor)
        
        logger.info(f"Executing query with warehouse: {warehouse_size}")
        cursor.execute(query, params)
        
        results = cursor.fetchall()
        df = pd.DataFrame(results)
        
        # Let's make all column names lowercase for consistency
        if not df.empty:
            df.columns = [col.lower() for col in df.columns]

        execution_time = time.time() - start_time
        logger.info(f"Query executed in {execution_time:.2f} seconds, returned {len(df)} rows")
        
        return df
    except Exception as e:
        logger.error(f"Query failed: {e}")
        raise
    finally:
        if 'conn' in locals() and conn:
            conn.close()


# These are the "optimized" query functions. I'm not actually doing a lot of
# complex optimization here. The main idea is to use clear, readable SQL
# and to select only the columns we need. This is a good practice to learn.

def get_optimized_global_summary(top_n: int = 10) -> List[Dict[str, Any]]:
    """
    Get a global summary of COVID-19 cases.
    """
    query = """
    SELECT
        COUNTRY_REGION,
        MAX(CASES) AS total_cases
    FROM JHU_COVID_19_TIMESERIES
    WHERE CASE_TYPE = 'Confirmed'
      AND LAST_REPORTED_FLAG = TRUE
    GROUP BY COUNTRY_REGION
    ORDER BY total_cases DESC
    LIMIT %s;
    """
    try:
        df = execute_query(query, (top_n,), warehouse_size="XSMALL")
        return df.to_dict('records')
    except Exception as e:
        logger.error(f"Error in get_optimized_global_summary: {e}")
        raise

def get_optimized_country_data(country: str, days_back: int = 365) -> List[Dict[str, Any]]:
    """
    Get country-specific COVID-19 data.
    """
    end_date = datetime.now().date()
    start_date = end_date - timedelta(days=days_back)
    
    query = """
    SELECT
        DATE,
        SUM(CASE WHEN CASE_TYPE = 'Confirmed' THEN CASES ELSE 0 END) AS cases,
        SUM(CASE WHEN CASE_TYPE = 'Deaths' THEN CASES ELSE 0 END) AS deaths
    FROM JHU_COVID_19_TIMESERIES
    WHERE COUNTRY_REGION = %s
      AND DATE BETWEEN %s AND %s
    GROUP BY DATE
    ORDER BY DATE;
    """
    try:
        df = execute_query(query, (country, start_date, end_date), warehouse_size="SMALL")
        return df.to_dict('records')
    except Exception as e:
        logger.error(f"Error in get_optimized_country_data for {country}: {e}")
        raise

def get_optimized_enhanced_data() -> List[Dict[str, Any]]:
    """
    Get enhanced COVID-19 data with population information.
    """
    query = """
    WITH population_lookup AS (
        SELECT 'United States' as COUNTRY_NAME, 331002651 as POPULATION, 36 as DENSITY_PER_SQ_KM, 38.1 as MEDIAN_AGE
        UNION ALL SELECT 'India', 1380004385, 464, 28.4
        UNION ALL SELECT 'Brazil', 212559417, 25, 33.5
        UNION ALL SELECT 'United Kingdom', 67886011, 281, 40.5
        UNION ALL SELECT 'Russian Federation', 145934462, 9, 39.6
        UNION ALL SELECT 'France', 65273511, 119, 41.4
        UNION ALL SELECT 'Germany', 83783942, 240, 47.1
        UNION ALL SELECT 'Italy', 60461826, 206, 45.5
        UNION ALL SELECT 'Spain', 46754778, 94, 42.7
        UNION ALL SELECT 'China', 1439323776, 153, 38.4
    ),
    latest_covid_aggregated AS (
        SELECT
            COUNTRY_REGION,
            MAX(CASE WHEN CASE_TYPE = 'Confirmed' AND LAST_REPORTED_FLAG = TRUE THEN CASES END) AS total_cases,
            MAX(CASE WHEN CASE_TYPE = 'Deaths' AND LAST_REPORTED_FLAG = TRUE THEN CASES END) AS total_deaths
        FROM JHU_COVID_19_TIMESERIES
        WHERE LAST_REPORTED_FLAG = TRUE
        GROUP BY COUNTRY_REGION
    )
    SELECT
        c.COUNTRY_REGION,
        c.total_cases,
        c.total_deaths,
        p.POPULATION,
        p.DENSITY_PER_SQ_KM,
        p.MEDIAN_AGE,
        (c.total_cases / p.POPULATION) * 100000 AS cases_per_100k,
        (c.total_deaths / NULLIF(c.total_cases, 0)) * 100 AS mortality_rate
    FROM latest_covid_aggregated c
    JOIN population_lookup p ON c.COUNTRY_REGION = p.COUNTRY_NAME
    ORDER BY cases_per_100k DESC;
    """
    try:
        df = execute_query(query, warehouse_size="MEDIUM")
        return df.to_dict('records')
    except Exception as e:
        logger.error(f"Error in get_optimized_enhanced_data: {e}")
        raise


# I'm keeping these functions below, but they are not strictly necessary for the
# core functionality of the dashboard. They could be useful for a future report
# on performance, but for now, I'll just leave them here.

def analyze_query_performance() -> Dict[str, Any]:
    """
    A placeholder for a more advanced query performance analysis.
    For now, it returns a simple message.
    """
    return {"message": "Performance analysis is not implemented in this version."}

def initialize_performance_optimization():
    """
    A placeholder for initializing the performance optimization system.
    """
    logger.info("Performance optimization system initialized (placeholder).")
    return True