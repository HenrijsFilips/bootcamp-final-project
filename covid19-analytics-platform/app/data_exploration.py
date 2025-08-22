# app/data_exploration.py
import os
import pandas as pd
import numpy as np
import snowflake.connector
from dotenv import load_dotenv
from datetime import date, timedelta
from fastapi import HTTPException
# Import performance optimization features
from app.snowflake_performance import get_performance_manager, get_optimized_enhanced_data

# Load environment variables
load_dotenv()

def connect_to_snowflake():
    """
    Legacy connection function - consider using get_performance_manager() for better performance.
    This function is kept for backward compatibility.
    """
    connection = snowflake.connector.connect(
        user=os.getenv("SNOWFLAKE_USER"),
        password=os.getenv("SNOWFLAKE_PASSWORD"),
        account=os.getenv("SNOWFLAKE_ACCOUNT"),
        warehouse="COMPUTE_WH",
        database="COVID19_DATA",
        schema="PUBLIC",
    )
    return connection

def explore_dataset_structure():
    """Explore the structure of the Snowflake COVID-19 dataset."""
    conn = connect_to_snowflake()
    
    # Get list of tables
    tables_query = "SHOW TABLES;"
    tables_df = pd.read_sql(tables_query, conn)
    print(f"Tables in database: {tables_df['name'].tolist()}")
    
    # Get schema of the main COVID-19 table
    schema_query = "DESCRIBE TABLE JHU_COVID_19_TIMESERIES;"
    schema_df = pd.read_sql(schema_query, conn)
    
    # Get sample data
    sample_query = "SELECT * FROM JHU_COVID_19_TIMESERIES LIMIT 5;"
    sample_df = pd.read_sql(sample_query, conn)
    
    # Get basic stats
    stats_query = """
    SELECT 
        COUNT(*) as total_rows,
        COUNT(DISTINCT COUNTRY_REGION) as total_countries,
        MIN(DATE) as earliest_date,
        MAX(DATE) as latest_date
    FROM JHU_COVID_19_TIMESERIES;
    """
    stats_df = pd.read_sql(stats_query, conn)
    
    conn.close()
    return {
        "tables": tables_df.to_dict('records'),
        "schema": schema_df.to_dict('records'),
        "sample_data": sample_df.to_dict('records'),
        "stats": stats_df.to_dict('records')[0]
    }

def identify_data_gaps():
    conn = connect_to_snowflake()

    gaps_query = """
    WITH dates AS (SELECT DISTINCT DATE FROM JHU_COVID_19_TIMESERIES),
    countries AS (SELECT DISTINCT COUNTRY_REGION FROM JHU_COVID_19_TIMESERIES),
    all_combinations AS (
        SELECT d.DATE, c.COUNTRY_REGION
        FROM dates d
        CROSS JOIN countries c
    ),
    actual_data AS (
        SELECT DISTINCT DATE, COUNTRY_REGION
        FROM JHU_COVID_19_TIMESERIES
    )
    SELECT ac.COUNTRY_REGION, COUNT(*) AS missing_days
    FROM all_combinations ac
    LEFT JOIN actual_data ad
      ON ac.DATE = ad.DATE AND ac.COUNTRY_REGION = ad.COUNTRY_REGION
    WHERE ad.DATE IS NULL
    GROUP BY ac.COUNTRY_REGION
    HAVING missing_days > 0
    ORDER BY missing_days DESC
    LIMIT 10;
    """
    gaps_df = pd.read_sql(gaps_query, conn)

    nulls_query = """
    SELECT
        COUNT(*) AS total_rows,
        COUNT(*) - COUNT(CASES) AS null_cases,
        COUNT(*) - COUNT(CASE_TYPE) AS null_case_type
    FROM JHU_COVID_19_TIMESERIES;
    """
    nulls_df = pd.read_sql(nulls_query, conn)

    conn.close()
    return {
        "missing_dates": gaps_df.to_dict('records'),
        "null_values": nulls_df.to_dict('records')[0]
    }

def augment_with_population_data():
    """
    Combine COVID data with population data - OPTIMIZED VERSION
    
    This function now uses the performance-optimized version by default,
    with fallback to the legacy implementation if needed.
    """
    try:
        # Use the optimized version from snowflake_performance module
        return get_optimized_enhanced_data()
    except Exception as error:
        print(f"Optimized enhanced data query failed, falling back to legacy method: {error}")
        # Fallback to legacy implementation
        conn = connect_to_snowflake()

        enhanced_query = """
        WITH population_data AS (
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
        latest_province AS (
            SELECT
                COUNTRY_REGION,
                SUM(CASE WHEN CASE_TYPE='Confirmed' AND LAST_REPORTED_FLAG=TRUE AND PROVINCE_STATE IS NOT NULL THEN CASES ELSE 0 END) AS province_cases,
                SUM(CASE WHEN CASE_TYPE='Deaths'    AND LAST_REPORTED_FLAG=TRUE AND PROVINCE_STATE IS NOT NULL THEN CASES ELSE 0 END) AS province_deaths
            FROM JHU_COVID_19_TIMESERIES
            GROUP BY COUNTRY_REGION
        ),
        latest_country AS (
            SELECT
                COUNTRY_REGION,
                MAX(CASE WHEN CASE_TYPE='Confirmed' AND LAST_REPORTED_FLAG=TRUE AND PROVINCE_STATE IS NULL THEN CASES END) AS country_cases,
                MAX(CASE WHEN CASE_TYPE='Deaths'    AND LAST_REPORTED_FLAG=TRUE AND PROVINCE_STATE IS NULL THEN CASES END) AS country_deaths
            FROM JHU_COVID_19_TIMESERIES
            GROUP BY COUNTRY_REGION
        ),
        latest_covid_data AS (
            SELECT
                p.COUNTRY_REGION,
                COALESCE(c.country_cases, p.province_cases) AS total_cases,
                COALESCE(c.country_deaths, p.province_deaths) AS total_deaths
            FROM latest_province p
            LEFT JOIN latest_country c ON c.COUNTRY_REGION = p.COUNTRY_REGION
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
        FROM latest_covid_data c
        LEFT JOIN population_data p ON c.COUNTRY_REGION = p.COUNTRY_NAME
        WHERE p.POPULATION IS NOT NULL
        ORDER BY cases_per_100k DESC;
        """

        enhanced_df = pd.read_sql(enhanced_query, conn)
        # Normalize column names to lowercase to keep API stable
        enhanced_df.columns = [c.lower() for c in enhanced_df.columns]
        # Backfill/compute metrics if missing
        if 'cases_per_100k' not in enhanced_df.columns and {'total_cases','population'}.issubset(enhanced_df.columns):
            with pd.option_context('mode.use_inf_as_na', True):
                enhanced_df['cases_per_100k'] = (enhanced_df['total_cases'].astype(float) / enhanced_df['population'].replace(0, pd.NA).astype(float)) * 100000.0
        if 'mortality_rate' not in enhanced_df.columns and {'total_deaths','total_cases'}.issubset(enhanced_df.columns):
            with pd.option_context('mode.use_inf_as_na', True):
                enhanced_df['mortality_rate'] = (enhanced_df['total_deaths'].astype(float) / enhanced_df['total_cases'].replace(0, pd.NA).astype(float)) * 100.0
        for col in ['cases_per_100k','mortality_rate']:
            if col in enhanced_df.columns:
                enhanced_df[col] = enhanced_df[col].round(2)
        conn.close()
        return enhanced_df.to_dict('records')

def automated_eda():
    conn = connect_to_snowflake()

    time_query = """
    SELECT
        DATE,
        SUM(CASE WHEN CASE_TYPE='Confirmed' THEN CASES ELSE 0 END) AS global_cases,
        SUM(CASE WHEN CASE_TYPE='Deaths' THEN CASES ELSE 0 END) AS global_deaths
    FROM JHU_COVID_19_TIMESERIES
    GROUP BY DATE
    ORDER BY DATE;
    """
    time_df = pd.read_sql(time_query, conn)

    country_query = """
    SELECT
        COUNTRY_REGION,
        MAX(CASE WHEN CASE_TYPE='Confirmed' THEN CASES ELSE 0 END) AS total_cases,
        MAX(CASE WHEN CASE_TYPE='Deaths' THEN CASES ELSE 0 END) AS total_deaths
    FROM JHU_COVID_19_TIMESERIES
    WHERE LAST_REPORTED_FLAG = TRUE
    GROUP BY COUNTRY_REGION
    ORDER BY total_cases DESC
    LIMIT 10;
    """
    country_df = pd.read_sql(country_query, conn)

    region_query = """
    SELECT
        PROVINCE_STATE,
        COUNTRY_REGION,
        MAX(CASE WHEN CASE_TYPE='Confirmed' THEN CASES ELSE 0 END) AS total_cases,
        MAX(CASE WHEN CASE_TYPE='Deaths' THEN CASES ELSE 0 END) AS total_deaths
    FROM JHU_COVID_19_TIMESERIES
    WHERE PROVINCE_STATE IS NOT NULL
      AND LAST_REPORTED_FLAG = TRUE
    GROUP BY PROVINCE_STATE, COUNTRY_REGION
    ORDER BY total_cases DESC
    LIMIT 20;
    """
    region_df = pd.read_sql(region_query, conn)

    conn.close()

    # normalize column names to lowercase
    for df in (time_df, country_df, region_df):
        df.columns = [c.lower() for c in df.columns]

    time_df['new_cases'] = time_df['global_cases'].diff().fillna(0)
    time_df['new_deaths'] = time_df['global_deaths'].diff().fillna(0)
    time_df['mortality_rate'] = ((time_df['global_deaths'] / time_df['global_cases']).fillna(0) * 100)

    country_df['mortality_rate'] = ((country_df['total_deaths'] / country_df['total_cases']).fillna(0) * 100)

    return {
        "global_trends": time_df.to_dict('records'),
        "top_countries": country_df.to_dict('records'),
        "regional_data": region_df.to_dict('records')
    }

def global_summary(top_n=10):
    sql = """
    SELECT
        COUNTRY_REGION,
        MAX(CASE WHEN CASE_TYPE='Confirmed' THEN CASES ELSE 0 END) AS total_cases
    FROM JHU_COVID_19_TIMESERIES
    WHERE LAST_REPORTED_FLAG = TRUE
    GROUP BY COUNTRY_REGION
    ORDER BY total_cases DESC
    LIMIT """ + str(int(top_n)) + ";"
    try:
        conn = connect_to_snowflake()
        df = pd.read_sql(sql, conn)
        conn.close()
        df.columns = [c.lower() for c in df.columns]
        return df.to_dict('records')
    except Exception as error:
        raise HTTPException(status_code=500, detail=str(error))

# Entry point function to run all analyses
def run_full_eda():
    """Run all EDA functions and return comprehensive results."""
    results = {
        "structure": explore_dataset_structure(),
        "data_gaps": identify_data_gaps(),
        "enhanced_data": augment_with_population_data(),
        "automated_analysis": automated_eda()
    }
    return results