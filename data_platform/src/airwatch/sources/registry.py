"""Formal Data Source Registry for AirWatch.

Documents every external dataset, its update cadence, authentication,
licensing, known limitations, and target Bronze schema table.
"""

from typing import TypedDict


class SourceDefinition(TypedDict):
    source_id: str
    display_name: str
    category: str
    base_url: str
    auth_type: str
    cadence: str
    license: str
    reliability_notes: str
    limitations: str
    target_schema: str


SOURCE_REGISTRY: list[SourceDefinition] = [
    {
        "source_id": "openaq_v3",
        "display_name": "OpenAQ v3 Government Sensor Network",
        "category": "Ground Air Quality (CPCB / State PCBs)",
        "base_url": "https://api.openaq.org/v3",
        "auth_type": "API Key (Free tier: 60 req/min, 2000 req/hr)",
        "cadence": "Hourly incremental + 90-day backfill",
        "license": "Open Government / CC BY / Public Domain (varies by station)",
        "reliability_notes": (
            "Authoritative ground-truth stations operated by CPCB, DPCC, MPCB, KSPCB, WBPCB, TNPCB. "
            "Captures PM2.5, PM10, NO2, and O3."
        ),
        "limitations": (
            "Real-world sensor faults (stuck values, >900 ug/m3 spikes, intermittent gaps, delayed uploads). "
            "Requires quality scoring and anomaly filtering in Silver/ML."
        ),
        "target_schema": "bronze.raw_stations, bronze.raw_aq_measurements",
    },
    {
        "source_id": "open_meteo_weather",
        "display_name": "Open-Meteo Weather & Boundary Layer API",
        "category": "Meteorology & Atmospheric Dispersion",
        "base_url": "https://api.open-meteo.com/v1/forecast",
        "auth_type": "None (Open-access)",
        "cadence": "Hourly (up to 92 days history + 7 days forecast)",
        "license": "CC BY 4.0 (Non-commercial / Open Data)",
        "reliability_notes": (
            "Provides gridded hourly temperature, humidity, wind speed/direction, pressure, "
            "precipitation, and planetary boundary layer height (PBLH)."
        ),
        "limitations": (
            "Reanalysis/NWP grid model values rather than localized airport METAR stations."
        ),
        "target_schema": "bronze.raw_weather_hourly",
    },
    {
        "source_id": "open_meteo_cams",
        "display_name": "Copernicus CAMS Atmospheric Composition (via Open-Meteo)",
        "category": "Satellite / Modelled Atmospheric Composition",
        "base_url": "https://air-quality-api.open-meteo.com/v1/air-quality",
        "auth_type": "None (Open-access)",
        "cadence": "Hourly (92 days history + 5 days forecast)",
        "license": "Copernicus CAMS License / CC BY 4.0",
        "reliability_notes": (
            "Enables direct satellite/CAMS vs. ground-station cross-source verification, "
            "desert dust concentration, and UV index tracking."
        ),
        "limitations": (
            "Global CAMS ~40km spatial resolution smooths hyper-local street/industrial hotspots."
        ),
        "target_schema": "bronze.raw_cams_aq_hourly",
    },
    {
        "source_id": "nasa_power",
        "display_name": "NASA POWER Agroclimatology & Solar Radiation",
        "category": "Satellite Solar & Surface Meteorology",
        "base_url": "https://power.larc.nasa.gov/api/temporal/daily/point",
        "auth_type": "None (Open-access)",
        "cadence": "Daily (2-5 day satellite processing lag)",
        "license": "NASA Open Data (Public Domain)",
        "reliability_notes": (
            "Provides satellite-derived all-sky and clear-sky solar irradiance (photochemical ozone driver) "
            "plus independent temperature, RH, and wind verification."
        ),
        "limitations": (
            "Near-real-time feed has a 2-5 day latency; missing values encoded as -999 are filtered in ingestion."
        ),
        "target_schema": "bronze.raw_nasa_power_daily",
    },
    {
        "source_id": "nasa_eonet",
        "display_name": "NASA EONET Natural Hazard & Fire/Dust Events",
        "category": "Geospatial Wildfire & Dust Events",
        "base_url": "https://eonet.gsfc.nasa.gov/api/v3/events/geojson",
        "auth_type": "None (Open-access)",
        "cadence": "Daily",
        "license": "NASA Open Data (Public Domain)",
        "reliability_notes": (
            "Tracks major wildfire complexes and dust/haze events globally in GeoJSON format "
            "for spatial proximity correlation with urban pollution spikes."
        ),
        "limitations": (
            "Captures major named events rather than every small agricultural crop-burning pixel "
            "(for sub-km thermal anomalies, optional NASA FIRMS MAP_KEY can supplement)."
        ),
        "target_schema": "bronze.raw_env_events",
    },
    {
        "source_id": "openweather_current",
        "display_name": "OpenWeather Current Weather (Optional)",
        "category": "Meteorology Cross-Check",
        "base_url": "https://api.openweathermap.org/data/2.5/weather",
        "auth_type": "API Key (Optional free tier)",
        "cadence": "Hourly (current observation only)",
        "license": "OpenWeather Free Tier",
        "reliability_notes": (
            "Preserves original AirWatch Week-3 connector for real-time observational cross-validation."
        ),
        "limitations": (
            "Free tier provides no historical archive; skipped gracefully when OPENWEATHER_API_KEY is unset."
        ),
        "target_schema": "bronze.raw_weather_hourly (source='openweather')",
    },
]
