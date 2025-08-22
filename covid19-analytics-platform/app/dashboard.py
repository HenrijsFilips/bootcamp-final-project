import os
import json
from typing import List, Dict
from datetime import datetime

import requests
import pandas as pd 
import dash
from dash import Dash, dcc, html, Input, Output, State, callback_context
import plotly.express as px


API_BASE_URL = os.getenv("DASH_API_BASE_URL", "http://127.0.0.1:8000")
BOOTSTRAP_CSS_URL = "https://cdn.jsdelivr.net/npm/bootswatch@5/dist/flatly/bootstrap.min.css"


def _get_global_summary_records(top_n: int = 10) -> List[Dict]:
    try:
        response = requests.get(f"{API_BASE_URL}/global-summary", timeout=30)
        response.raise_for_status()
        records = response.json()
        return records[:top_n]
    except Exception:
        return []


def _get_country_timeseries_records(country: str, days_back: int = 365) -> List[Dict]:
    try:
        response = requests.get(
            f"{API_BASE_URL}/country/{country}", params={"days_back": days_back}, timeout=30
        )
        response.raise_for_status()
        return response.json()
    except Exception:
        return []
        
def _save_user_preference(user_id: str, preferences: Dict) -> Dict:
    try:
        response = requests.post(
            f"{API_BASE_URL}/user/{user_id}/preferences",
            json=preferences,
            timeout=30,
        )
        response.raise_for_status()
        # API returns a JSON object like {"success": True, "acknowledged": True}
        return response.json() if response.headers.get("content-type", "").startswith("application/json") else {"success": True}
    except Exception as error:
        print(f"Error saving preferences: {error}")
        return {"success": False, "error": str(error)}

def _get_user_preference(user_id: str) -> Dict:
    try:
        response = requests.get(
            f"{API_BASE_URL}/user/{user_id}/preferences", 
            timeout=30
        )
        response.raise_for_status()
        return response.json() or {}
    except Exception:
        return {}

def _get_enhanced_data() -> List[Dict]:
    try:
        response = requests.get(f"{API_BASE_URL}/eda/enhanced", timeout=30)
        response.raise_for_status()
        return response.json()
    except Exception:
        return []

def _get_forecast_data(country: str, metric: str = "cases", model_type: str = "ensemble", 
                       forecast_days: int = 30, days_back: int = 365) -> Dict:
    try:
        response = requests.get(
            f"{API_BASE_URL}/forecast/{country}",
            params={
                "metric": metric,
                "model_type": model_type,
                "forecast_days": forecast_days,
                "days_back": days_back
            },
            timeout=60  # Longer timeout for forecasting
        )
        response.raise_for_status()
        return response.json()
    except Exception as e:
        print(f"Error fetching forecast data: {e}")
        return {}

def _get_pattern_data(country: str, metric: str = "cases", days_back: int = 365) -> Dict:
    """Get pattern recognition data from the API"""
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
    except Exception as e:
        print(f"Error fetching pattern data: {e}")
        return {}


def get_dash_app() -> Dash:
    dash_app = Dash(
        __name__,
        requests_pathname_prefix="/dashboard/",
        suppress_callback_exceptions=True,
        external_stylesheets=[BOOTSTRAP_CSS_URL],
    )

    default_countries = [
        "United States",
        "India",
        "Brazil",
        "United Kingdom",
        "Germany",
        "France",
        "Italy",
        "Spain",
        "China",
    ]

    dash_app.layout = html.Div(
        [
            dcc.Interval(id="init-once", interval=0, n_intervals=0, max_intervals=1),
            dcc.Store(id="enhanced-store"),
            html.Div(
                [
                    html.Div(
                        [
                            html.Span("COVID-19 Analytics Dashboard", className="navbar-brand mb-0 h4"),
                        ],
                        className="container",
                    )
                ],
                className="navbar navbar-dark bg-primary mb-4",
            ),

            html.Div(
                [
                    html.Div(
                        [
                            html.Label("Select country", className="form-label"),
                            dcc.Dropdown(
                                id="country-dropdown",
                                options=[{"label": c, "value": c} for c in default_countries],
                                value="United States",
                                clearable=False,
                            ),
                        ],
                        className="col-md-6",
                    ),
                    html.Div(
                        [
                            html.Label("Days back", className="form-label"),
                            dcc.Slider(
                                id="days-back",
                                min=30,
                                max=1095,
                                step=15,
                                value=365,
                                marks={30: "30d", 90: "90d", 180: "180d", 365: "365d", 730: "2y", 1095: "3y"},
                            ),
                        ],
                        className="col-md-6",
                    ),
                ],
                className="row g-3 container mb-3",
                style={"marginLeft": "auto", "marginRight": "auto"},
            ),

            html.Div(
                [
                    html.Div(
                        [
                            html.Div(
                                [
                                    html.Div("Total cases", className="text-muted"),
                                    html.H3(id="kpi-cases", className="mb-0"),
                                ],
                                className="card-body",
                            ),
                        ],
                        className="card shadow-sm border-0 h-100",
                    ),
                    html.Div(
                        [
                            html.Div(
                                [
                                    html.Div("Total deaths", className="text-muted"),
                                    html.H3(id="kpi-deaths", className="mb-0"),
                                ],
                                className="card-body",
                            ),
                        ],
                        className="card shadow-sm border-0 h-100",
                    ),
                    html.Div(
                        [
                            html.Div(
                                [
                                    html.Div("Mortality rate", className="text-muted"),
                                    html.H3(id="kpi-mortality", className="mb-0"),
                                ],
                                className="card-body",
                            ),
                        ],
                        className="card shadow-sm border-0 h-100",
                    ),
                    html.Div(
                        [
                            html.Div(
                                [
                                    html.Div("Infection rate / 100k", className="text-muted"),
                                    html.H3(id="kpi-infection", className="mb-0"),
                                ],
                                className="card-body",
                            ),
                        ],
                        className="card shadow-sm border-0 h-100",
                    ),
                ],
                className="container row row-cols-1 row-cols-md-4 g-3 mb-4",
                style={"marginLeft": "auto", "marginRight": "auto"},
            ),

            html.Div(
                [
                    html.Div(
                        [
                            dcc.Loading(dcc.Graph(id="country-timeseries", config={"displayModeBar": False})),
                        ],
                        className="col-12",
                    ),
                ],
                className="container row mb-4",
                style={"marginLeft": "auto", "marginRight": "auto"},
            ),

            # Multi-metric visualization grid
            html.Div(
                [
                    html.Div(
                        [
                            html.H4("Top Countries by Total Cases", className="mb-3"),
                            dcc.Loading(dcc.Graph(id="top-countries", config={"displayModeBar": False})),
                        ],
                        className="col-md-6 mb-4",
                    ),
                    html.Div(
                        [
                            html.H4("Mortality Rate by Country", className="mb-3"),
                            dcc.Loading(dcc.Graph(id="mortality-chart", config={"displayModeBar": False})),
                        ],
                        className="col-md-6 mb-4",
                    ),
                ],
                className="container row",
                style={"marginLeft": "auto", "marginRight": "auto"},
            ),

            html.Div(
                [
                    html.Div(
                        [
                            html.H4("Population Density vs Mortality Analysis", className="mb-3"),
                            dcc.Loading(dcc.Graph(id="demographic-heatmap", config={"displayModeBar": False})),
                        ],
                        className="col-12 mb-4",
                    ),
                ],
                className="container row",
                style={"marginLeft": "auto", "marginRight": "auto"},
            ),
            
            # Time Series Forecasting section
            html.Div(
                [
                    html.Div(
                        [
                            html.H4("Time Series Forecasting", className="mb-3"),
                            html.Div(
                                [
                                    html.Div(
                                        [
                                            html.Label("Country for Forecast", className="form-label"),
                                            dcc.Dropdown(
                                                id="forecast-country-dropdown",
                                                options=[{"label": c, "value": c} for c in default_countries],
                                                value="United States",
                                                clearable=False,
                                            ),
                                        ],
                                        className="col-md-4 mb-3",
                                    ),
                                    html.Div(
                                        [
                                            html.Label("Metric", className="form-label"),
                                            dcc.Dropdown(
                                                id="forecast-metric-dropdown",
                                                options=[
                                                    {"label": "Cases", "value": "cases"},
                                                    {"label": "Deaths", "value": "deaths"},
                                                ],
                                                value="cases",
                                                clearable=False,
                                            ),
                                        ],
                                        className="col-md-4 mb-3",
                                    ),
                                    html.Div(
                                        [
                                            html.Label("Forecast Days", className="form-label"),
                                            dcc.Slider(
                                                id="forecast-days-slider",
                                                min=7,
                                                max=90,
                                                step=7,
                                                value=30,
                                                marks={7: "7d", 14: "14d", 30: "30d", 60: "60d", 90: "90d"},
                                            ),
                                        ],
                                        className="col-md-4 mb-3",
                                    ),
                                ],
                                className="row",
                            ),
                            html.Div(
                                [
                                    html.Button(
                                        "Generate Forecast (Ensemble Model)", 
                                        id="generate-forecast-btn", 
                                        className="btn btn-success me-2"
                                    ),
                                    html.Div(id="forecast-status", className="d-inline-block ms-2"),
                                ],
                                className="mb-3"
                            ),
                            html.Div(
                                [
                                    dcc.Loading(
                                        dcc.Graph(
                                            id="forecast-chart", 
                                            config={"displayModeBar": False},
                                            style={"height": "500px"}
                                        )
                                    ),
                                ],
                            ),
                            html.Div(id="forecast-summary", className="mt-3"),
                        ],
                        className="card shadow-sm border-0 mb-4",
                        style={"padding": "20px"}
                    )
                ],
                className="container row",
                style={"marginLeft": "auto", "marginRight": "auto"},
            ),

            # Pattern Recognition section (NEW - Task 9)
            html.Div(
                [
                    html.Div(
                        [
                            html.H4("COVID-19 Pattern Recognition", className="mb-3"),
                            html.P("Find patterns in COVID-19 data using advanced pattern matching techniques.", 
                                  className="text-muted"),
                            html.Div(
                                [
                                    html.Div(
                                        [
                                            html.Label("Country for Pattern Analysis", className="form-label"),
                                            dcc.Dropdown(
                                                id="pattern-country-dropdown",
                                                options=[{"label": c, "value": c} for c in default_countries],
                                                value="United States",
                                                clearable=False,
                                            ),
                                        ],
                                        className="col-md-4 mb-3",
                                    ),
                                    html.Div(
                                        [
                                            html.Label("Metric", className="form-label"),
                                            dcc.Dropdown(
                                                id="pattern-metric-dropdown",
                                                options=[
                                                    {"label": "Cases", "value": "cases"},
                                                    {"label": "Deaths", "value": "deaths"},
                                                ],
                                                value="cases",
                                                clearable=False,
                                            ),
                                        ],
                                        className="col-md-4 mb-3",
                                    ),
                                    html.Div(
                                        [
                                            html.Label("Analysis Period", className="form-label"),
                                            dcc.Slider(
                                                id="pattern-days-slider",
                                                min=90,
                                                max=730,
                                                step=30,
                                                value=365,
                                                marks={90: "90d", 180: "180d", 365: "1y", 730: "2y"},
                                            ),
                                        ],
                                        className="col-md-4 mb-3",
                                    ),
                                ],
                                className="row",
                            ),
                            html.Div(
                                [
                                    html.Button(
                                        "Analyze Patterns", 
                                        id="analyze-patterns-btn", 
                                        className="btn btn-info me-2"
                                    ),
                                    html.Div(id="pattern-status", className="d-inline-block ms-2"),
                                ],
                                className="mb-3"
                            ),
                            
                            # Pattern Summary Cards
                            html.Div(
                                [
                                    html.Div(
                                        [
                                            html.Div(
                                                [
                                                    html.Div("Rising Trends", className="text-muted"),
                                                    html.H3(id="pattern-rising-count", className="mb-0 text-success"),
                                                    html.Small("Consecutive increases", className="text-muted")
                                                ],
                                                className="card-body text-center",
                                            ),
                                        ],
                                        className="card shadow-sm border-0 h-100",
                                    ),
                                    html.Div(
                                        [
                                            html.Div(
                                                [
                                                    html.Div("Declining Trends", className="text-muted"),
                                                    html.H3(id="pattern-declining-count", className="mb-0 text-primary"),
                                                    html.Small("Consecutive decreases", className="text-muted")
                                                ],
                                                className="card-body text-center",
                                            ),
                                        ],
                                        className="card shadow-sm border-0 h-100",
                                    ),
                                    html.Div(
                                        [
                                            html.Div(
                                                [
                                                    html.Div("Peaks", className="text-muted"),
                                                    html.H3(id="pattern-peaks-count", className="mb-0 text-warning"),
                                                    html.Small("Rise then fall", className="text-muted")
                                                ],
                                                className="card-body text-center",
                                            ),
                                        ],
                                        className="card shadow-sm border-0 h-100",
                                    ),
                                    html.Div(
                                        [
                                            html.Div(
                                                [
                                                    html.Div("Stable Periods", className="text-muted"),
                                                    html.H3(id="pattern-stable-count", className="mb-0 text-secondary"),
                                                    html.Small("Minimal changes", className="text-muted")
                                                ],
                                                className="card-body text-center",
                                            ),
                                        ],
                                        className="card shadow-sm border-0 h-100",
                                    ),
                                ],
                                className="row row-cols-1 row-cols-md-4 g-3 mb-4",
                            ),
                            
                            # Pattern Details Table
                            html.Div(
                                [
                                    html.H5("Pattern Details", className="mb-3"),
                                    html.Div(id="pattern-details-table"),
                                ],
                                className="mb-4"
                            ),
                        ],
                        className="card shadow-sm border-0 mb-4",
                        style={"padding": "20px"}
                    )
                ],
                className="container row",
                style={"marginLeft": "auto", "marginRight": "auto"},
            ),

            # User preferences section
            html.Div(
                [
                    html.Div(
                        [
                            html.H4("Save Your Preferences", className="mb-3"),
                            html.Div(
                                [
                                    html.Label("User ID", className="form-label"),
                                    dcc.Input(
                                        id="user-id-input",
                                        type="text",
                                        placeholder="Enter user ID",
                                        className="form-control mb-2"
                                    ),
                                    html.Button(
                                        "Save Current Settings", 
                                        id="save-preferences-btn", 
                                        className="btn btn-primary mt-2"
                                    ),
                                    html.Button(
                                        "Load Saved Settings", 
                                        id="load-preferences-btn", 
                                        className="btn btn-secondary mt-2 ms-2"
                                    ),
                                    html.Div(id="preferences-status", className="alert alert-info mt-3")
                                ],
                                className="card-body"
                            )
                        ],
                        className="card shadow-sm border-0 mb-4",
                    )
                ],
                className="container row",
                style={"marginLeft": "auto", "marginRight": "auto"},
            ),
        ]
    )

    def _format_int(value: float | int | None) -> str:
        try:
            return f"{int(value):,}"
        except Exception:
            return "—"

    def _format_pct(value: float | int | None) -> str:
        try:
            return f"{float(value):.2f}%"
        except Exception:
            return "—"

    def _format_rate(value: float | int | None) -> str:
        try:
            return f"{float(value):,.2f}"
        except Exception:
            return "—"

    @dash_app.callback(
        [
            Output("country-timeseries", "figure"),
            Output("kpi-cases", "children"),
            Output("kpi-deaths", "children"),
            Output("kpi-mortality", "children"),
            Output("kpi-infection", "children"),
        ],
        [
            Input("country-dropdown", "value"),
            Input("days-back", "value"),
            Input("enhanced-store", "data"),
        ],
    )
    def update_country_timeseries(selected_country: str, days_back: int, enhanced_data):  # type: ignore
        records = _get_country_timeseries_records(selected_country or "United States", days_back=days_back or 365)
        if not records:
            return px.line(title="No data available", template="plotly_white"), "—", "—", "—", "—"

        df = pd.DataFrame(records)
        df.columns = [c.lower() for c in df.columns]
        if "date" in df.columns:
            df["date"] = pd.to_datetime(df["date"])  # type: ignore

        cases_key = "cases" if "cases" in df.columns else ("total_cases" if "total_cases" in df.columns else None)
        deaths_key = "deaths" if "deaths" in df.columns else ("total_deaths" if "total_deaths" in df.columns else None)

        latest_row = df.sort_values("date").tail(1)
        total_cases_val = latest_row[cases_key].values[0] if cases_key else None  # type: ignore
        total_deaths_val = latest_row[deaths_key].values[0] if deaths_key else None  # type: ignore
        mortality_val = (float(total_deaths_val) / float(total_cases_val) * 100) if total_cases_val else None

        melted = df.melt(
            id_vars=["date"],
            value_vars=[k for k in [cases_key, deaths_key] if k],
            var_name="metric",
            value_name="count",
        )

        fig = px.line(
            melted,
            x="date",
            y="count",
            color="metric",
            title=f"{selected_country} – Cases and Deaths",
            template="plotly_white",
            color_discrete_map={"cases": "#1f77b4", "total_cases": "#1f77b4", "deaths": "#d62728", "total_deaths": "#d62728"},
        )
        fig.update_layout(legend_title_text="Metric", margin=dict(l=10, r=10, t=50, b=10))

        # Infection rate per 100k from enhanced data
        infection_val = None
        try:
            if isinstance(enhanced_data, list):
                for row in enhanced_data:
                    country_name = (row.get("country_region") or row.get("COUNTRY_REGION") or "")
                    if str(country_name).lower() == (selected_country or "").lower():
                        infection_val = row.get("cases_per_100k") or row.get("CASES_PER_100K")
                        break
        except Exception:
            infection_val = None

        return fig, _format_int(total_cases_val), _format_int(total_deaths_val), _format_pct(mortality_val), _format_rate(infection_val)

    @dash_app.callback(
        Output("top-countries", "figure"),
        Input("init-once", "n_intervals"),
    )
    def update_top_countries(_: int):  # type: ignore
        records = _get_global_summary_records(top_n=10)
        if not records:
            return px.bar(title="No data available", template="plotly_white")

        df = pd.DataFrame(records)
        df.columns = [c.lower() for c in df.columns]
        # Handle key naming differences
        country_key = "country_region" if "country_region" in df.columns else "country"
        cases_key = "total_cases" if "total_cases" in df.columns else "cases"

        fig = px.bar(
            df,
            x=country_key,
            y=cases_key,
            title="Top 10 Countries by Total Confirmed Cases",
            template="plotly_white",
            color_discrete_sequence=["#4e79a7"],
        )
        fig.update_layout(xaxis_title="Country", yaxis_title="Total cases", margin=dict(l=10, r=10, t=50, b=10))
        return fig

    # Load enhanced data once
    @dash_app.callback(
        Output("enhanced-store", "data"),
        Input("init-once", "n_intervals"),
    )
    def load_enhanced(_: int):  # type: ignore
        data = _get_enhanced_data()
        # normalize keys to lowercase for consistency
        normalized: List[Dict] = []
        for row in data:
            lower = {str(k).lower(): v for k, v in row.items()}
            # Fallback computations if API omitted derived columns
            total_cases = lower.get("total_cases")
            total_deaths = lower.get("total_deaths")
            population = lower.get("population")
            if lower.get("cases_per_100k") is None and population not in (None, 0):
                try:
                    lower["cases_per_100k"] = (float(total_cases or 0.0) / float(population)) * 100000.0
                except Exception:
                    pass
            if lower.get("mortality_rate") is None and total_cases not in (None, 0):
                try:
                    lower["mortality_rate"] = (float(total_deaths or 0.0) / float(total_cases)) * 100.0
                except Exception:
                    pass
            normalized.append(lower)
        return normalized

    # Multiple visualization callbacks
    @dash_app.callback(
        Output("mortality-chart", "figure"),
        Input("enhanced-store", "data"),
    )
    def update_mortality_chart(data):  # type: ignore
        if not data:
            return px.bar(title="No data available", template="plotly_white")
        df = pd.DataFrame(data)
        df_sorted = df.sort_values("mortality_rate", ascending=True)
        
        fig = px.bar(
            df_sorted,
            x="mortality_rate",
            y="country_region",
            orientation="h",
            template="plotly_white",
            color="mortality_rate",
            color_continuous_scale="Reds",
            labels={"mortality_rate": "Mortality Rate (%)", "country_region": "Country"},
            title="Mortality Rate by Country",
        )
        fig.update_layout(margin=dict(l=10, r=10, t=50, b=10), height=400)
        return fig

    @dash_app.callback(
        Output("demographic-heatmap", "figure"),
        Input("enhanced-store", "data"),
    )
    def update_demographic_heatmap(data):  # type: ignore
        if not data:
            return px.scatter(title="No data available", template="plotly_white")
        df = pd.DataFrame(data)
        
        # Check for required columns
        required_cols = ["density_per_sq_km", "mortality_rate", "total_cases", "median_age"]
        if not all(col in df.columns for col in required_cols):
            return px.scatter(title="Insufficient demographic data", template="plotly_white")
        
        # Create bubble chart: density vs mortality, sized by cases, colored by age
        fig = px.scatter(
            df,
            x="density_per_sq_km",
            y="mortality_rate",
            size="total_cases",
            color="median_age",
            hover_name="country_region",
            template="plotly_white",
            color_continuous_scale="Viridis",
            labels={
                "density_per_sq_km": "Population Density (per km²)",
                "mortality_rate": "Mortality Rate (%)",
                "total_cases": "Total Cases",
                "median_age": "Median Age"
            },
            title="Population Density vs Mortality Rate (bubble size = total cases, color = median age)",
            size_max=50,
        )
        fig.update_layout(margin=dict(l=10, r=10, t=50, b=10))
        return fig

    # Callback to save user preferences
    @dash_app.callback(
        Output("preferences-status", "children"),
        [Input("save-preferences-btn", "n_clicks"),
         Input("load-preferences-btn", "n_clicks")],
        [State("user-id-input", "value"),
         State("country-dropdown", "value"),
         State("days-back", "value")],
        prevent_initial_call=True
    )
    def handle_preferences(save_clicks, load_clicks, user_id, country, days_back):
        if not user_id:
            return html.Div("Please enter a user ID", className="text-danger")
            
        ctx = callback_context
        button_id = ctx.triggered[0]["prop_id"].split(".")[0] if ctx.triggered else ""
        
        if button_id == "save-preferences-btn":
            # Save current preferences
            preferences = {
                "default_country": country,
                "default_days_back": days_back,
                "saved_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            }
            
            result = _save_user_preference(user_id, preferences)
            if result.get("success", False):
                return html.Div(f"✅ Preferences saved for user {user_id}", className="text-success")
            else:
                error_msg = result.get("error", "Unknown error")
                print(f"Error saving preferences: {error_msg}")
                return html.Div(f"❌ Error saving preferences: {error_msg}", className="text-danger")
                
        elif button_id == "load-preferences-btn":
            # Load saved preferences
            preferences = _get_user_preference(user_id)
            if preferences and "default_country" in preferences:
                # Update the dropdown and slider in a separate callback
                saved_at = preferences.get("saved_at", "unknown date")
                return html.Div(f"✅ Loaded preferences for user {user_id} (saved on {saved_at})", className="text-success")
            else:
                return html.Div(f"❓ No saved preferences found for user {user_id}", className="text-warning")
                
        return ""
    
    # Callback to apply loaded preferences
    @dash_app.callback(
        [Output("country-dropdown", "value"),
         Output("days-back", "value")],
        [Input("load-preferences-btn", "n_clicks")],
        [State("user-id-input", "value")],
        prevent_initial_call=True
    )
    def apply_preferences(n_clicks, user_id):
        if not user_id:
            return dash.no_update, dash.no_update
            
        preferences = _get_user_preference(user_id)
        
        if not preferences:
            return dash.no_update, dash.no_update
            
        country = preferences.get("default_country", "United States")
        days_back = preferences.get("default_days_back", 365)
        
        return country, days_back

    # Forecasting callback
    @dash_app.callback(
        [Output("forecast-chart", "figure"),
         Output("forecast-status", "children"),
         Output("forecast-summary", "children")],
        [Input("generate-forecast-btn", "n_clicks")],
        [State("forecast-country-dropdown", "value"),
         State("forecast-metric-dropdown", "value"),
         State("forecast-days-slider", "value")],
        prevent_initial_call=True
    )
    def generate_forecast(n_clicks, country, metric, forecast_days):
        if not n_clicks or not country:
            return px.line(title="Click 'Generate Forecast' to see predictions", template="plotly_white"), "", ""
        
        try:
            # Show loading status
            status_loading = html.Span("⏳ Generating forecast...", className="text-info")
            
            # Use ensemble model (simple and effective)
            model_type = "ensemble"
            
            # Get forecast data
            forecast_data = _get_forecast_data(country, metric, model_type, forecast_days, days_back=365)
            
            if not forecast_data:
                error_msg = html.Span("❌ Error generating forecast", className="text-danger")
                empty_fig = px.line(title="Error generating forecast", template="plotly_white")
                return empty_fig, error_msg, ""
            
            # Create visualization
            fig = create_forecast_visualization(forecast_data, country, metric)
            
            # Create summary
            summary = create_forecast_summary(forecast_data)
            
            success_msg = html.Span("✅ Forecast generated successfully", className="text-success")
            
            return fig, success_msg, summary
            
        except Exception as e:
            error_msg = html.Span(f"❌ Error: {str(e)}", className="text-danger")
            empty_fig = px.line(title="Error generating forecast", template="plotly_white")
            return empty_fig, error_msg, ""

    def create_forecast_visualization(forecast_data: Dict, country: str, metric: str):
        """Create the forecast visualization chart."""
        try:
            # Historical data
            hist_dates = pd.to_datetime(forecast_data.get('historical_dates', []))
            hist_values = forecast_data.get('historical_values', [])
            
            # Forecast data  
            forecast_dates = pd.to_datetime(forecast_data.get('forecast_dates', []))
            forecast_values = forecast_data.get('forecast_values', [])
            
            # Confidence intervals
            conf_upper = forecast_data.get('confidence_upper', [])
            conf_lower = forecast_data.get('confidence_lower', [])
            
            # Create figure
            fig = px.line(template="plotly_white")
            
            # Add historical data
            if len(hist_dates) > 0 and len(hist_values) > 0:
                fig.add_scatter(
                    x=hist_dates,
                    y=hist_values,
                    mode='lines',
                    name='Historical Data',
                    line=dict(color='blue'),
                    hovertemplate='<b>Historical</b><br>Date: %{x}<br>Value: %{y:,.0f}<extra></extra>'
                )
            
            # Add forecast
            if len(forecast_dates) > 0 and len(forecast_values) > 0:
                fig.add_scatter(
                    x=forecast_dates,
                    y=forecast_values,
                    mode='lines',
                    name='Forecast',
                    line=dict(color='red', dash='dash'),
                    hovertemplate='<b>Forecast</b><br>Date: %{x}<br>Value: %{y:,.0f}<extra></extra>'
                )
                
                # Add confidence intervals
                if conf_upper and conf_lower and len(conf_upper) == len(forecast_dates):
                    # Upper bound
                    fig.add_scatter(
                        x=forecast_dates,
                        y=conf_upper,
                        mode='lines',
                        name='Upper Confidence',
                        line=dict(color='lightcoral', width=1),
                        showlegend=False,
                        hovertemplate='<b>Upper CI</b><br>Date: %{x}<br>Value: %{y:,.0f}<extra></extra>'
                    )
                    
                    # Lower bound
                    fig.add_scatter(
                        x=forecast_dates,
                        y=conf_lower,
                        mode='lines',
                        name='Lower Confidence',
                        line=dict(color='lightcoral', width=1),
                        fill='tonexty',
                        fillcolor='rgba(255,182,193,0.3)',
                        showlegend=False,
                        hovertemplate='<b>Lower CI</b><br>Date: %{x}<br>Value: %{y:,.0f}<extra></extra>'
                    )
            
            # Update layout
            metric_name = metric.capitalize()
            model_name = forecast_data.get('model_type', 'Unknown Model')
            title = f"{country} - {metric_name} Forecast ({model_name})"
            
            fig.update_layout(
                title=title,
                xaxis_title="Date",
                yaxis_title=f"Total {metric_name}",
                hovermode='x unified',
                legend=dict(
                    orientation="h",
                    yanchor="bottom",
                    y=1.02,
                    xanchor="right",
                    x=1
                ),
                margin=dict(l=10, r=10, t=50, b=10)
            )
            
            return fig
            
        except Exception as e:
            print(f"Error creating forecast visualization: {e}")
            return px.line(title="Error creating visualization", template="plotly_white")

    def create_forecast_summary(forecast_data: Dict):
        """Create a summary of the forecast results."""
        try:
            model_type = forecast_data.get('model_type', 'Unknown')
            mae = forecast_data.get('mae', 0)
            rmse = forecast_data.get('rmse', 0)
            
            # Create summary cards
            summary_content = html.Div([
                html.Div([
                    html.H6("Model Performance", className="card-title"),
                    html.P([
                        html.Strong("Model: "), model_type, html.Br(),
                        html.Strong("MAE: "), f"{mae:,.2f}", html.Br(),
                        html.Strong("RMSE: "), f"{rmse:,.2f}", html.Br(),
                    ], className="card-text")
                ], className="card-body"),
                
                # Additional model info for ensemble
                html.Div([
                    _create_model_details(forecast_data)
                ]) if forecast_data.get('component_models') else html.Div()
                
            ], className="card border-0 bg-light")
            
            return summary_content
            
        except Exception as e:
            print(f"Error creating forecast summary: {e}")
            return html.Div("Error creating summary")

    def _create_model_details(forecast_data: Dict):
        """Create detailed model information for ensemble forecasts."""
        try:
            component_models = forecast_data.get('component_models', [])
            model_weights = forecast_data.get('model_weights', [])
            
            if not component_models:
                return html.Div()
            
            details = [html.H6("Ensemble Components:", className="mt-3")]
            
            for i, (model, weight) in enumerate(zip(component_models, model_weights)):
                details.append(
                    html.P(f"• {model}: {weight:.1%}", className="mb-1")
                )
            
            return html.Div(details)
            
        except Exception:
            return html.Div()

    # Pattern Recognition callback (NEW - Task 9)
    @dash_app.callback(
        [Output("pattern-rising-count", "children"),
         Output("pattern-declining-count", "children"),
         Output("pattern-peaks-count", "children"),
         Output("pattern-stable-count", "children"),
         Output("pattern-status", "children"),
         Output("pattern-details-table", "children")],
        [Input("analyze-patterns-btn", "n_clicks")],
        [State("pattern-country-dropdown", "value"),
         State("pattern-metric-dropdown", "value"),
         State("pattern-days-slider", "value")],
        prevent_initial_call=True
    )
    def analyze_patterns_callback(n_clicks, country, metric, days_back):
        """Handle pattern analysis button click"""
        if not n_clicks or not country:
            return "—", "—", "—", "—", "", html.Div("Click 'Analyze Patterns' to see results")
        
        try:
            # Show loading status
            status_loading = html.Span("⏳ Analyzing patterns...", className="text-info")
            
            # Get pattern data from API
            pattern_data = _get_pattern_data(country, metric, days_back)
            
            if not pattern_data or "patterns_found" not in pattern_data:
                error_msg = html.Span("❌ Error analyzing patterns", className="text-danger")
                return "—", "—", "—", "—", error_msg, html.Div("Error loading pattern data")
            
            patterns = pattern_data["patterns_found"]
            
            # Extract counts
            rising_count = patterns.get("rising_trends", {}).get("count", 0)
            declining_count = patterns.get("declining_trends", {}).get("count", 0)
            peaks_count = patterns.get("peaks", {}).get("count", 0)
            stable_count = patterns.get("stable_periods", {}).get("count", 0)
            
            # Create details table
            details_table = create_pattern_details_table(patterns)
            
            success_msg = html.Span("✅ Pattern analysis completed", className="text-success")
            
            return str(rising_count), str(declining_count), str(peaks_count), str(stable_count), success_msg, details_table
            
        except Exception as e:
            error_msg = html.Span(f"❌ Error: {str(e)}", className="text-danger")
            return "—", "—", "—", "—", error_msg, html.Div("Error during analysis")

    def create_pattern_details_table(patterns_data: Dict):
        """Create a table showing pattern details"""
        try:
            all_patterns = []
            
            # Collect all patterns from different types
            for pattern_type, data in patterns_data.items():
                examples = data.get("examples", [])
                for example in examples:
                    all_patterns.append(example)
            
            if not all_patterns:
                return html.Div("No patterns found in the selected time period.", className="text-muted")
            
            # Sort by most recent first
            all_patterns.sort(key=lambda x: x.get("start_date", ""), reverse=True)
            
            # Take top 10 patterns
            top_patterns = all_patterns[:10]
            
            # Create table headers
            table_header = html.Thead([
                html.Tr([
                    html.Th("Pattern Type", className="text-center"),
                    html.Th("Start Date", className="text-center"),
                    html.Th("End Date", className="text-center"),
                    html.Th("Duration", className="text-center"),
                    html.Th("Details", className="text-center"),
                ])
            ])
            
            # Create table rows
            table_rows = []
            for pattern in top_patterns:
                pattern_type = pattern.get("pattern_type", "Unknown")
                start_date = pattern.get("start_date", "—")
                end_date = pattern.get("end_date", "—")
                duration = pattern.get("duration_days", pattern.get("total_duration", "—"))
                
                # Create details based on pattern type
                details = ""
                if pattern_type == "Rising Trend":
                    increase = pattern.get("total_increase", 0)
                    details = f"+{increase:,} total increase"
                elif pattern_type == "Declining Trend":
                    decrease = pattern.get("total_decrease", 0)
                    details = f"-{decrease:,} total decrease"
                elif pattern_type == "Peak":
                    peak_value = pattern.get("peak_value", 0)
                    details = f"Peak: {peak_value:,}"
                elif pattern_type == "Stable Period":
                    avg_value = pattern.get("avg_value", 0)
                    details = f"Avg: {avg_value:,.1f}"
                
                # Add color coding for pattern types
                if pattern_type == "Rising Trend":
                    badge_class = "badge bg-success"
                elif pattern_type == "Declining Trend":
                    badge_class = "badge bg-primary"
                elif pattern_type == "Peak":
                    badge_class = "badge bg-warning"
                else:
                    badge_class = "badge bg-secondary"
                
                row = html.Tr([
                    html.Td(html.Span(pattern_type, className=badge_class), className="text-center"),
                    html.Td(start_date, className="text-center"),
                    html.Td(end_date, className="text-center"),
                    html.Td(f"{duration} days", className="text-center"),
                    html.Td(details, className="text-center"),
                ])
                table_rows.append(row)
            
            table_body = html.Tbody(table_rows)
            
            return html.Div([
                html.Table([table_header, table_body], className="table table-striped table-hover"),
                html.P(f"Showing top {len(top_patterns)} patterns from {len(all_patterns)} total patterns found.", 
                      className="text-muted mt-2")
            ])
            
        except Exception as e:
            print(f"Error creating pattern table: {e}")
            return html.Div("Error creating pattern details table", className="text-danger")
        
    return dash_app