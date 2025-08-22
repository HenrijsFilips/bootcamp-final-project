#!/usr/bin/env python3
"""
covid pattern finding examples

this shows you how to find patterns in covid data.
its made for beginners who want to learn about pattern finding.

author: student doing task 9
date: 2025
"""

import json
import requests
from typing import Dict, List

# settings
API_BASE_URL = "http://127.0.0.1:8000"  # change this if your app runs somewhere else

def print_separator(title: str):
    """make a nice line to separate sections."""
    print("\n" + "=" * 60)
    print(f" {title}")
    print("=" * 60)

def print_patterns(patterns: List[Dict], pattern_type: str):
    """show patterns in an easy to read way."""
    if not patterns:
        print(f"No {pattern_type.lower()} found.")
        return
    
    print(f"\nFound {len(patterns)} {pattern_type.lower()}:")
    print("-" * 40)
    
    for i, pattern in enumerate(patterns[:5], 1):  # Show first 5
        print(f"{i}. {pattern['start_date']} to {pattern['end_date']}")
        print(f"   Duration: {pattern['duration_days']} days")
        
        if pattern_type == "Rising Trends":
            print(f"   Total increase: +{pattern.get('total_increase', 0):,}")
            print(f"   Average daily increase: +{pattern.get('avg_daily_increase', 0):.1f}")
        elif pattern_type == "Declining Trends":
            print(f"   Total decrease: -{pattern.get('total_decrease', 0):,}")
            print(f"   Average daily decrease: -{pattern.get('avg_daily_decrease', 0):.1f}")
        elif pattern_type == "Peaks":
            print(f"   Peak value: {pattern.get('peak_value', 0):,}")
            print(f"   Rise duration: {pattern.get('rise_duration', 0)} days")
            print(f"   Fall duration: {pattern.get('fall_duration', 0)} days")
        elif pattern_type == "Stable Periods":
            print(f"   Average value: {pattern.get('avg_value', 0):,.1f}")
            print(f"   Value range: {pattern.get('value_range', 0):,}")
        
        print()

def get_pattern_summary(country: str, metric: str = "cases", days_back: int = 365) -> Dict:
    """get pattern info from our web service."""
    try:
        response = requests.get(
            f"{API_BASE_URL}/patterns/{country}",
            params={
                "metric": metric,
                "days_back": days_back
            },
            timeout=30
        )
        response.raise_for_status()
        return response.json()
    except requests.RequestException as e:
        print(f"Error connecting to API: {e}")
        print("Make sure the API server is running on http://127.0.0.1:8000")
        return {}
    except Exception as e:
        print(f"Error getting pattern data: {e}")
        return {}

def get_available_countries() -> List[str]:
    """get list of countries we can analyze."""
    try:
        response = requests.get(f"{API_BASE_URL}/patterns/countries", timeout=10)
        response.raise_for_status()
        data = response.json()
        return data.get("countries", [])
    except Exception as e:
        print(f"Error getting countries: {e}")
        return ["United States", "India", "Brazil", "United Kingdom", "Germany"]

def example_1_basic_pattern_analysis():
    """example 1: simple pattern finding for united states."""
    print_separator("Example 1: Basic Pattern Analysis")
    
    country = "United States"
    metric = "cases"
    
    print(f"Analyzing COVID-19 {metric} patterns for {country}...")
    
    # fetch the pattern information
    data = get_pattern_summary(country, metric, days_back=365)
    
    if not data or "patterns_found" not in data:
        print("couldnt get pattern data. make sure the web service is running.")
        return
    
    patterns = data["patterns_found"]
    total = data.get("total_patterns", 0)
    
    print(f"\nTotal patterns found: {total}")
    print(f"Analysis period: {data.get('analysis_period_days', 365)} days")
    print(f"Country: {data.get('country', country)}")
    print(f"Metric: {data.get('metric', metric)}")
    
    # Show summary counts
    print("\n📊 Pattern Summary:")
    print(f"   📈 Rising trends: {patterns.get('rising_trends', {}).get('count', 0)}")
    print(f"   📉 Declining trends: {patterns.get('declining_trends', {}).get('count', 0)}")
    print(f"   ⛰️  Peaks: {patterns.get('peaks', {}).get('count', 0)}")
    print(f"   📊 Stable periods: {patterns.get('stable_periods', {}).get('count', 0)}")
    
    # Show examples of each pattern type
    if patterns.get('rising_trends', {}).get('examples'):
        print_patterns(patterns['rising_trends']['examples'], "Rising Trends")
    
    if patterns.get('declining_trends', {}).get('examples'):
        print_patterns(patterns['declining_trends']['examples'], "Declining Trends")
    
    if patterns.get('peaks', {}).get('examples'):
        print_patterns(patterns['peaks']['examples'], "Peaks")
    
    if patterns.get('stable_periods', {}).get('examples'):
        print_patterns(patterns['stable_periods']['examples'], "Stable Periods")

def example_2_compare_countries():
    """Example 2: Compare patterns between different countries"""
    print_separator("Example 2: Comparing Countries")
    
    countries = ["United States", "India", "Brazil"]
    metric = "cases"
    
    print(f"Comparing COVID-19 {metric} patterns between countries...")
    print("(This might take a moment...)")
    
    results = {}
    
    for country in countries:
        print(f"\nAnalyzing {country}...")
        data = get_pattern_summary(country, metric, days_back=180)  # Last 6 months
        
        if data and "patterns_found" in data:
            patterns = data["patterns_found"]
            results[country] = {
                "total": data.get("total_patterns", 0),
                "rising": patterns.get("rising_trends", {}).get("count", 0),
                "declining": patterns.get("declining_trends", {}).get("count", 0),
                "peaks": patterns.get("peaks", {}).get("count", 0),
                "stable": patterns.get("stable_periods", {}).get("count", 0)
            }
        else:
            print(f"   ❌ Failed to get data for {country}")
    
    # Display comparison table
    print("\n📊 Country Comparison (Last 6 months):")
    print("-" * 70)
    print(f"{'Country':<15} {'Total':<8} {'Rising':<8} {'Declining':<10} {'Peaks':<8} {'Stable':<8}")
    print("-" * 70)
    
    for country, stats in results.items():
        print(f"{country:<15} {stats['total']:<8} {stats['rising']:<8} {stats['declining']:<10} {stats['peaks']:<8} {stats['stable']:<8}")

def example_3_deaths_vs_cases():
    """Example 3: Compare patterns between cases and deaths"""
    print_separator("Example 3: Cases vs Deaths Patterns")
    
    country = "United States"
    
    print(f"Comparing cases vs deaths patterns for {country}...")
    
    # Analyze cases
    cases_data = get_pattern_summary(country, "cases", days_back=365)
    deaths_data = get_pattern_summary(country, "deaths", days_back=365)
    
    if not cases_data or not deaths_data:
        print("Failed to get comparison data.")
        return
    
    print(f"\n📈 Cases Patterns:")
    cases_patterns = cases_data.get("patterns_found", {})
    print(f"   Rising trends: {cases_patterns.get('rising_trends', {}).get('count', 0)}")
    print(f"   Declining trends: {cases_patterns.get('declining_trends', {}).get('count', 0)}")
    print(f"   Peaks: {cases_patterns.get('peaks', {}).get('count', 0)}")
    print(f"   Stable periods: {cases_patterns.get('stable_periods', {}).get('count', 0)}")
    
    print(f"\n💀 Deaths Patterns:")
    deaths_patterns = deaths_data.get("patterns_found", {})
    print(f"   Rising trends: {deaths_patterns.get('rising_trends', {}).get('count', 0)}")
    print(f"   Declining trends: {deaths_patterns.get('declining_trends', {}).get('count', 0)}")
    print(f"   Peaks: {deaths_patterns.get('peaks', {}).get('count', 0)}")
    print(f"   Stable periods: {deaths_patterns.get('stable_periods', {}).get('count', 0)}")
    
    # Show insights
    print(f"\n💡 Insights:")
    cases_total = cases_data.get("total_patterns", 0)
    deaths_total = deaths_data.get("total_patterns", 0)
    
    if cases_total > deaths_total:
        print(f"   • Cases show more pattern variation ({cases_total} vs {deaths_total} patterns)")
    elif deaths_total > cases_total:
        print(f"   • Deaths show more pattern variation ({deaths_total} vs {cases_total} patterns)")
    else:
        print(f"   • Cases and deaths show similar pattern variation ({cases_total} patterns each)")

def example_4_time_periods():
    """Example 4: Analyze different time periods"""
    print_separator("Example 4: Different Time Periods")
    
    country = "United States"
    metric = "cases"
    time_periods = [
        (90, "Last 3 months"),
        (180, "Last 6 months"),
        (365, "Last 1 year")
    ]
    
    print(f"Analyzing {country} {metric} patterns over different time periods...")
    
    for days, period_name in time_periods:
        print(f"\n📅 {period_name} ({days} days):")
        data = get_pattern_summary(country, metric, days_back=days)
        
        if data and "patterns_found" in data:
            patterns = data["patterns_found"]
            total = data.get("total_patterns", 0)
            
            print(f"   Total patterns: {total}")
            print(f"   Rising: {patterns.get('rising_trends', {}).get('count', 0)}")
            print(f"   Declining: {patterns.get('declining_trends', {}).get('count', 0)}")
            print(f"   Peaks: {patterns.get('peaks', {}).get('count', 0)}")
            print(f"   Stable: {patterns.get('stable_periods', {}).get('count', 0)}")
        else:
            print(f"   ❌ Failed to get data for {period_name}")

def interactive_example():
    """Interactive example - let user choose country and metric"""
    print_separator("Interactive Pattern Analysis")
    
    print("Let's analyze patterns for a country of your choice!")
    
    # Get available countries
    countries = get_available_countries()
    
    print(f"\nAvailable countries (showing first 10):")
    for i, country in enumerate(countries[:10], 1):
        print(f"{i:2}. {country}")
    
    # Get user input
    try:
        choice = input(f"\nEnter country name (or press Enter for 'United States'): ").strip()
        if not choice:
            choice = "United States"
        
        metric = input("Enter metric (cases/deaths, or press Enter for 'cases'): ").strip().lower()
        if metric not in ["cases", "deaths"]:
            metric = "cases"
        
        days = input("Enter analysis period in days (or press Enter for 365): ").strip()
        try:
            days = int(days) if days else 365
        except ValueError:
            days = 365
        
        print(f"\nAnalyzing {metric} patterns for {choice} over {days} days...")
        
        # Get and display results
        data = get_pattern_summary(choice, metric, days)
        
        if data and "patterns_found" in data:
            patterns = data["patterns_found"]
            total = data.get("total_patterns", 0)
            
            print(f"\n🎯 Results for {choice}:")
            print(f"   Metric: {metric}")
            print(f"   Period: {days} days")
            print(f"   Total patterns: {total}")
            
            if total > 0:
                print("\n📊 Pattern breakdown:")
                print(f"   📈 Rising trends: {patterns.get('rising_trends', {}).get('count', 0)}")
                print(f"   📉 Declining trends: {patterns.get('declining_trends', {}).get('count', 0)}")
                print(f"   ⛰️  Peaks: {patterns.get('peaks', {}).get('count', 0)}")
                print(f"   📊 Stable periods: {patterns.get('stable_periods', {}).get('count', 0)}")
                
                # Show some examples
                if patterns.get('rising_trends', {}).get('examples'):
                    print_patterns(patterns['rising_trends']['examples'][:2], "Rising Trends")
            else:
                print("   No patterns found in the selected time period.")
        else:
            print(f"❌ Failed to get pattern data for {choice}")
            
    except KeyboardInterrupt:
        print("\n\nAnalysis cancelled by user.")
    except Exception as e:
        print(f"Error during interactive analysis: {e}")

def main():
    """Main function to run all examples"""
    print("🔍 COVID-19 Pattern Recognition Examples")
    print("=" * 60)
    print("This script demonstrates pattern recognition in COVID-19 data")
    print("using SQL MATCH_RECOGNIZE functionality.")
    print("\nMake sure the API server is running before continuing...")
    
    input("\nPress Enter to continue...")
    
    try:
        # Run examples
        example_1_basic_pattern_analysis()
        
        input("\nPress Enter to continue to example 2...")
        example_2_compare_countries()
        
        input("\nPress Enter to continue to example 3...")
        example_3_deaths_vs_cases()
        
        input("\nPress Enter to continue to example 4...")
        example_4_time_periods()
        
        input("\nPress Enter for interactive example...")
        interactive_example()
        
        print_separator("Examples Complete!")
        print("🎉 All examples completed successfully!")
        print("\nYou can now:")
        print("1. Visit http://127.0.0.1:8000/dashboard to see the web interface")
        print("2. Try the API endpoints directly:")
        print("   - GET /patterns/{country} - Get all patterns for a country")
        print("   - GET /patterns/{country}/rising - Get rising trends")
        print("   - GET /patterns/{country}/declining - Get declining trends")
        print("   - GET /patterns/{country}/peaks - Get peaks")
        print("   - GET /patterns/{country}/stable - Get stable periods")
        print("3. Modify this script to analyze other countries or time periods")
        
    except KeyboardInterrupt:
        print("\n\nExamples interrupted by user. Goodbye!")
    except Exception as e:
        print(f"\nError running examples: {e}")
        print("Please make sure the API server is running and try again.")

if __name__ == "__main__":
    main()
