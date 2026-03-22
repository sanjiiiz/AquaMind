import requests
import pandas as pd
import streamlit as st
import plotly.express as px
import pydeck as pdk

st.set_page_config(
    page_title="AquaMind",
    page_icon="🌊",
    layout="wide"
)

COUNTRIES = {
    "Uzbekistan": {"lat": 41.2995, "lon": 69.2401, "city": "Tashkent"},
    "Kazakhstan": {"lat": 51.1694, "lon": 71.4491, "city": "Astana"},
    "India": {"lat": 28.6139, "lon": 77.2090, "city": "New Delhi"},
    "Germany": {"lat": 52.5200, "lon": 13.4050, "city": "Berlin"},
    "USA": {"lat": 38.9072, "lon": -77.0369, "city": "Washington, D.C."},
}

st.markdown("""
<style>
.block-container {
    padding-top: 1.2rem;
    padding-bottom: 2rem;
    max-width: 1350px;
}
.hero {
    padding: 28px 30px;
    border-radius: 24px;
    background:
        radial-gradient(circle at top left, rgba(110,231,255,0.18), transparent 35%),
        radial-gradient(circle at bottom right, rgba(16,185,129,0.15), transparent 30%),
        linear-gradient(135deg, #0E1B2E, #132645);
    border: 1px solid rgba(255,255,255,0.08);
    box-shadow: 0 12px 30px rgba(0,0,0,0.25);
    margin-bottom: 20px;
}
.hero h1 {
    font-size: 3rem;
    margin-bottom: 0.2rem;
}
.hero p {
    font-size: 1.05rem;
    color: #D7E3F4;
    margin-bottom: 0.4rem;
}
.metric-card {
    border-radius: 22px;
    padding: 18px;
    background: linear-gradient(180deg, rgba(255,255,255,0.04), rgba(255,255,255,0.02));
    border: 1px solid rgba(255,255,255,0.08);
    box-shadow: 0 8px 24px rgba(0,0,0,0.18);
}
.score-box {
    border-radius: 22px;
    padding: 24px;
    text-align: center;
    background: linear-gradient(135deg, rgba(110,231,255,0.18), rgba(16,185,129,0.15));
    border: 1px solid rgba(255,255,255,0.10);
    box-shadow: 0 8px 24px rgba(0,0,0,0.18);
}
.score-number {
    font-size: 3.2rem;
    font-weight: 800;
    margin: 0;
}
.score-label {
    font-size: 1rem;
    color: #D7E3F4;
}
.note {
    color: #9FB3C8;
    font-size: 0.92rem;
}
</style>
""", unsafe_allow_html=True)

@st.cache_data(ttl=900)
def fetch_live_data(lat: float, lon: float):
    weather_url = (
        "https://api.open-meteo.com/v1/forecast"
        f"?latitude={lat}&longitude={lon}"
        "&current=temperature_2m,relative_humidity_2m,wind_speed_10m"
        "&timezone=auto"
    )

    air_url = (
        "https://air-quality-api.open-meteo.com/v1/air-quality"
        f"?latitude={lat}&longitude={lon}"
        "&current=pm2_5,us_aqi,european_aqi"
        "&timezone=auto"
    )

    weather_resp = requests.get(weather_url, timeout=20)
    air_resp = requests.get(air_url, timeout=20)

    weather_resp.raise_for_status()
    air_resp.raise_for_status()

    weather = weather_resp.json().get("current", {})
    air = air_resp.json().get("current", {})

    return {
        "temperature": weather.get("temperature_2m"),
        "humidity": weather.get("relative_humidity_2m"),
        "wind_speed": weather.get("wind_speed_10m"),
        "weather_time": weather.get("time"),
        "pm2_5": air.get("pm2_5"),
        "us_aqi": air.get("us_aqi"),
        "eu_aqi": air.get("european_aqi"),
        "air_time": air.get("time"),
    }

def clip_0_100(value):
    if value is None:
        return 0
    return max(0, min(100, value))

def calculate_live_score(pm25, us_aqi, temperature, humidity, wind_speed):
    pm_score = clip_0_100((pm25 or 0) / 75 * 100)
    aqi_score = clip_0_100(us_aqi or 0)
    temp_score = clip_0_100(abs((temperature or 22) - 22) * 4)
    humidity_score = clip_0_100(abs((humidity or 50) - 50) * 1.8)
    wind_score = clip_0_100((wind_speed or 0) * 3)

    total = round(
        0.30 * pm_score +
        0.30 * aqi_score +
        0.20 * temp_score +
        0.10 * humidity_score +
        0.10 * wind_score,
        1
    )

    breakdown = {
        "PM2.5": round(pm_score, 1),
        "US AQI": round(aqi_score, 1),
        "Temperature stress": round(temp_score, 1),
        "Humidity deviation": round(humidity_score, 1),
        "Wind intensity": round(wind_score, 1),
    }
    return total, breakdown

def risk_level(score):
    if score < 25:
        return "Low"
    elif score < 50:
        return "Moderate"
    elif score < 75:
        return "High"
    return "Very High"

def explanation(score, breakdown, country, city):
    top_factor = max(breakdown, key=breakdown.get)

    if score < 25:
        return f"{country} currently shows a relatively stable live environmental profile in {city}. The main pressure factor right now is {top_factor.lower()}."
    elif score < 50:
        return f"{country} currently shows moderate live environmental pressure in {city}. The dominant driver at the moment is {top_factor.lower()}."
    elif score < 75:
        return f"{country} currently shows high live environmental pressure in {city}. The strongest contributor right now is {top_factor.lower()}."
    return f"{country} currently shows very high live environmental pressure in {city}. The biggest live contributor right now is {top_factor.lower()}."

st.markdown("""
<div class="hero">
    <h1>🌊 AquaMind</h1>
    <p>Real-time environmental intelligence dashboard</p>
    <p class="note">Live metrics only: PM2.5, AQI, temperature, humidity, and wind speed</p>
</div>
""", unsafe_allow_html=True)

country = st.selectbox("Choose a country", list(COUNTRIES.keys()))
meta = COUNTRIES[country]

try:
    data = fetch_live_data(meta["lat"], meta["lon"])
    score, breakdown = calculate_live_score(
        data["pm2_5"],
        data["us_aqi"],
        data["temperature"],
        data["humidity"],
        data["wind_speed"]
    )
    level = risk_level(score)

    col1, col2, col3 = st.columns([1.1, 1, 1])

    with col1:
        st.markdown(
            f"""
            <div class="score-box">
                <div class="score-number">{score}</div>
                <div class="score-label">Live Risk Score</div>
                <div class="score-label">{level}</div>
            </div>
            """,
            unsafe_allow_html=True
        )

    with col2:
        st.metric("PM2.5", f"{data['pm2_5']} µg/m³" if data["pm2_5"] is not None else "N/A")
        st.metric("US AQI", data["us_aqi"] if data["us_aqi"] is not None else "N/A")
        st.metric("EU AQI", data["eu_aqi"] if data["eu_aqi"] is not None else "N/A")

    with col3:
        st.metric("Temperature", f"{data['temperature']} °C" if data["temperature"] is not None else "N/A")
        st.metric("Humidity", f"{data['humidity']} %" if data["humidity"] is not None else "N/A")
        st.metric("Wind Speed", f"{data['wind_speed']} km/h" if data["wind_speed"] is not None else "N/A")

    st.markdown("### Why is the score like this?")
    st.write(explanation(score, breakdown, country, meta["city"]))

    chart_df = pd.DataFrame({
        "Metric": list(breakdown.keys()),
        "Score": list(breakdown.values())
    })

    fig = px.bar(
        chart_df,
        x="Metric",
        y="Score",
        title=f"Live Risk Breakdown — {country}",
        text="Score"
    )
    fig.update_traces(textposition="outside")
    fig.update_layout(
        height=500,
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)"
    )
    st.plotly_chart(fig, use_container_width=True)

    st.markdown("### Data timestamps")
    st.write(f"Weather current timestamp: {data['weather_time']}")
    st.write(f"Air quality current timestamp: {data['air_time']}")

except Exception as e:
    st.error(f"Failed to load live data: {e}")

st.markdown("## 🌍 Global Risk Map")

map_data = []

for country_name, meta in COUNTRIES.items():
    try:
        d = fetch_live_data(meta["lat"], meta["lon"])
        score, _ = calculate_live_score(
            d["pm2_5"],
            d["us_aqi"],
            d["temperature"],
            d["humidity"],
            d["wind_speed"]
        )

        map_data.append({
            "country": country_name,
            "lat": meta["lat"],
            "lon": meta["lon"],
            "score": score
        })

    except:
        pass

df_map = pd.DataFrame(map_data)

layer = pdk.Layer(
    "ScatterplotLayer",
    data=df_map,
    get_position='[lon, lat]',
    get_fill_color='[score * 2, 100, 200]',
    get_radius=50000,
)

view_state = pdk.ViewState(
    latitude=30,
    longitude=30,
    zoom=1.2,
)

st.pydeck_chart(pdk.Deck(
    layers=[layer],
    initial_view_state=view_state,
    tooltip={"text": "{country}\nRisk Score: {score}"}
))