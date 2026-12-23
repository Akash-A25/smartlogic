import logging
import re
import runpy
from html import escape
from pathlib import Path
import os




import joblib
import pandas as pd
import plotly.express as px
import pickle
import streamlit as st
import streamlit.components.v1 as components
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError, SQLAlchemyError


from page_config import PAGE_CONFIG
from rag import admin_data as rag_admin_data
from rag import build_index_from_upload as rag_build_index
from rag import chat as rag_chat
from rag import customer_data as rag_customer_data
from route_optimizer import (
    SUPPORTED_MODES,
    available_vehicles,
    build_route_map,
    optimize_route,
)
from tracking import render_tracking_page
from smartlogic_auth import (
    authenticate,
    create_admin_account,
    get_customer_count,
    get_customers,
    get_engine,
    register_customer,
)
from smartlogic_notifications import EmailDeliveryError, send_account_created_email




logging.basicConfig(level=logging.INFO)
LOGGER = logging.getLogger("smartlogix.auth")
PROJECT_DIR = Path(__file__).resolve().parent


st.set_page_config(
    page_title="SmartLogix AI · Sign in",
    page_icon="🤖",
    layout="wide",
    initial_sidebar_state="expanded",
)


st.markdown(
    """
    <style>
    @import url('https://fonts.googleapis.com/css2?family=DM+Mono:wght@400;500&family=Inter:wght@400;500;600;700;800&display=swap');
    :root { color-scheme: dark; }
    .stApp {
      background:
        radial-gradient(ellipse at 9% 12%, rgba(35,79,189,.30), transparent 40%),
        radial-gradient(ellipse at 91% 36%, rgba(0,177,185,.20), transparent 38%),
        radial-gradient(ellipse at 54% 100%, rgba(105,50,175,.22), transparent 39%),
        linear-gradient(125deg,#050816,#08152b 55%,#07111f);
      font-family: Inter, sans-serif;
    }
    [data-testid="stHeader"], [data-testid="stToolbar"], #MainMenu, footer { visibility: hidden; }
    [data-testid="stSidebar"] {
      width: 240px;
      min-width: 240px;
      max-width: 240px;
      position: relative;
      transform: none !important;
      margin-left: 0 !important;
      display: block !important;
      visibility: visible;
      opacity: 1;
      border-right: 1px solid rgba(255,255,255,.09);
      background: rgba(5,10,24,.92);
    }
    [data-testid="stSidebarContent"] {
      width: 240px;
      min-width: 240px;
      transform: none !important;
    }
    [data-testid="stSidebarCollapsedControl"] {
      display: none !important;
    }
    [data-testid="stSidebar"] > div:first-child {
      width: 240px;
    }
    [data-testid="stSidebar"] [data-testid="stRadio"] {
      margin-top: .35rem;
    }
    [data-testid="stSidebar"] [role="radiogroup"] label {
      border-radius: 8px;
      padding: .42rem .55rem;
    }
    [data-testid="stRadio"] [role="radiogroup"] {
      flex-wrap: wrap;
    }
    .block-container { max-width: 1060px; padding: 1.25rem 1.6rem 1.5rem; }
    [data-testid="stVerticalBlock"] { gap: .62rem; }
    [data-testid="stVerticalBlockBorderWrapper"] {
      background:rgba(9,18,40,.72); border:1px solid rgba(173,197,255,.13);
      box-shadow:0 24px 80px rgba(0,0,0,.32), inset 0 1px rgba(255,255,255,.035);
      border-radius:19px; padding:14px; backdrop-filter:blur(20px);
    }
    .st-key-auth-story { position:relative; min-height:calc(100vh - 3rem); display:flex; flex-direction:column; justify-content:flex-start; padding:1.2rem 2.4rem 1rem .35rem; border-right:1px solid rgba(255,255,255,.07); }
    .st-key-auth-story .brand { position:static; margin-bottom:.25rem; }
    .st-key-auth-story .caption { position:static; margin:.65rem 0 0 .35rem; }
    .st-key-back_to_overview { position:relative; z-index:1; margin:.5rem 0 .65rem; }
    .st-key-back_to_overview .stButton > button { min-height:1.8rem; padding:0 .2rem; border-color:transparent; background:transparent; box-shadow:none; color:#95b8ff; font-size:.76rem; }
    .st-key-auth-card { max-width:490px; margin:0 auto; padding-top:.35rem; }
    .brand { color:#e9f1ff; font-size: .92rem; font-weight:700; letter-spacing:.02em; }
    .brand b { color:#ff8a2a; }
    .brand-dot { display:inline-block; width:11px; height:11px; border-radius:50%;
      background:linear-gradient(135deg,#50d4ff,#5969ff); margin-right:9px; 
      box-shadow:0 0 16px #36aaff; }
    .hero-kicker { color:#63d8e6; text-transform:uppercase; letter-spacing:.17em;
      font:500 .74rem 'DM Mono',monospace; }
    .hero-title { display:block; max-width:100%; color:#f3f6ff;
      font-size:clamp(1.8rem,3vw,2.55rem); font-weight:800;
      letter-spacing:-.03em; line-height:1.16; margin:.45rem 0 .65rem; }
    .hero-title span { color:#ff8a2a; }
    .hero-copy { color:#aab8d2; font-size:.9rem; line-height:1.7; max-width:440px; margin:.35rem 0 .8rem; }
    .feature { display:flex; align-items:center; color:#c8d3e8; font-size:.82rem;
      padding:.32rem 0; margin-bottom:.35rem; }
    .feature i { display:inline-flex; width:23px; height:23px; align-items:center;
      justify-content:center; border-radius:50%; margin-right:10px; font-style:normal;
      background:rgba(107,137,255,.16); color:#90dff6; }
    .auth-drone-scene { width:min(400px,100%); height:190px; margin:.25rem auto .3rem; filter:drop-shadow(0 18px 25px rgba(46,114,255,.24)); }
    .auth-drone-scene .smartlogix-drone-art { width:100%; height:100%; }
    .smartlogix-drone-art { display:block; overflow:visible; }
    @keyframes drone-float { 0%,100% { transform:translateY(0) rotate(-1deg); } 50% { transform:translateY(-8px) rotate(1deg); } }
    .stButton > button, .stFormSubmitButton > button {
      border-radius:11px; min-height:2.8rem; font-weight:650;
      border:1px solid rgba(255,255,255,.11);
      background:linear-gradient(100deg,#3974ff,#635aff); color:#fff;
      box-shadow:0 8px 24px rgba(70,91,255,.2);
    }
    .stTextInput input, .stNumberInput input, .stSelectbox [data-baseweb="select"] > div {
      background:rgba(255,255,255,.045); border-color:rgba(255,255,255,.1); border-radius:10px;
    }
    [data-testid="stSegmentedControl"] { margin-bottom:.75rem; }
    [data-testid="stSegmentedControl"] [role="radiogroup"] { gap:4px; background:rgba(255,255,255,.035);
      padding:5px; border:1px solid rgba(255,255,255,.06); border-radius:11px; }
    [data-testid="stSegmentedControl"] label { justify-content:center; min-height:34px; border-radius:8px; color:#aab8d2; font-size:.8rem; }
    [data-testid="stSegmentedControl"] label[data-checked="true"] { background:linear-gradient(100deg,#3974ff,#635aff); color:#fff; }
    .auth-card-title { margin:.25rem 0 .2rem; color:#f3f6ff; font-size:1.35rem; font-weight:750; letter-spacing:-.035em; }
    .auth-card-subtitle { margin:0 0 .65rem; color:#9eacc6; font-size:.8rem; }
    .auth-notice { margin:.6rem 0 .85rem; padding:.7rem .8rem; border:1px solid rgba(103,146,224,.18); border-radius:8px; background:rgba(45,76,132,.18); color:#b6c7e4; font-size:.72rem; line-height:1.55; }
    .auth-label { margin:.36rem 0 .12rem; color:#a9b7ce; font-size:.76rem; }
    .auth-strength { position:relative; height:16px; margin:-.15rem 0 .3rem; overflow:hidden; border-radius:5px; background:#ffffff0b; }
    .auth-strength i { display:block; height:3px; background:linear-gradient(90deg,#ff5962,#ffb54d,#44d9a1); transition:width .2s ease; }
    .auth-strength span { position:absolute; right:5px; top:2px; color:#aab8d2; font-size:.72rem; }
    .auth-log-panel { margin-top:.65rem; padding:.6rem .75rem; border:1px solid rgba(255,255,255,.08); border-radius:10px; background:#080f22a8; }
    .auth-log-panel p { margin:0; color:#d5dfef; font-size:.75rem; font-weight:600; }
    .auth-log-panel code { display:block; margin-top:.35rem; color:#98a8c1; font-size:.67rem; }
    .landing-nav { display:grid; grid-template-columns:1fr auto auto auto; align-items:center; gap:1.1rem; padding:.25rem 0 1rem; border-bottom:1px solid rgba(255,255,255,.07); }
    .landing-nav-links { display:flex; gap:1.15rem; }
    .landing-nav-links a { color:#aab8d2; font-size:.78rem; text-decoration:none; transition:color .2s ease; }
    .landing-nav-links a:hover { color:#fff; }
    .landing-tracker { padding:.4rem .65rem; border:1px solid rgba(106,145,255,.35); border-radius:20px; color:#afc0df; font:.68rem 'DM Mono',monospace; white-space:nowrap; box-shadow:0 0 18px rgba(67,94,255,.13); }
    .landing-hero { display:grid; grid-template-columns:1.05fr .95fr; align-items:center; gap:1.4rem; min-height:410px; padding:1.45rem 0 1rem; }
    .landing-copy { display:flex; flex-direction:column; align-items:flex-start; gap:.55rem; width:100%; max-width:490px; min-width:0; position:relative; z-index:2; }
    .landing-copy > * { position:relative; max-width:100%; }
    .landing-badge { display:inline-flex; align-items:center; gap:.45rem; padding:.4rem .68rem; border:1px solid rgba(119,168,242,.16); border-radius:18px; background:rgba(96,133,203,.13); color:#bac9e4; font:.72rem 'DM Mono',monospace; }
    .landing-badge i { width:6px; height:6px; border-radius:50%; background:#4de2a2; box-shadow:0 0 9px #4de2a2; }
    .landing-title { display:block; width:100%; margin:0; color:#f3f6ff; font-size:clamp(2.35rem,4.4vw,3.85rem); font-weight:800; letter-spacing:-.075em; line-height:1.12; overflow-wrap:normal; }
    .landing-title span { color:#ff7a1a; }
    .landing-subtitle { margin:0; color:#d5def0; font-size:1.02rem; font-weight:650; line-height:1.45; }
    .landing-description { max-width:465px; margin:0; color:#aab8d2; font-size:.88rem; line-height:1.7; }
    .landing-chips { display:flex; flex-wrap:wrap; gap:.4rem; margin-top:.15rem; }
    .landing-chip { padding:.37rem .58rem; border:1px solid rgba(255,255,255,.07); border-radius:18px; background:rgba(255,255,255,.035); color:#c3d0e5; font-size:.7rem; }
    .landing-hero-actions { display:flex; gap:.55rem; margin-top:.9rem; }
    .landing-hero-actions .stButton > button { min-height:2.4rem; padding:0 .9rem; font-size:.78rem; }
    .landing-visual { position:relative; min-height:350px; display:grid; place-items:center; }
    .landing-visual .smartlogix-drone-art { position:absolute; inset:0; width:100%; height:100%; overflow:visible; filter:drop-shadow(0 22px 28px rgba(34,116,237,.2)); }
    .drone-info-card { position:absolute; z-index:5; display:grid; gap:.3rem; width:178px; min-height:62px; padding:.7rem .75rem; border:1px solid rgba(168,200,255,.14); border-radius:10px; background:rgba(7,15,34,.88); box-shadow:0 14px 35px #02061775; backdrop-filter:blur(12px); line-height:1.35; }
    .drone-info-card small { color:#b5c3da; font:.72rem 'DM Mono',monospace; letter-spacing:.06em; }
    .drone-info-card strong { color:#e6efff; font-size:.74rem; font-weight:600; }
    .drone-card-1 { left:1%; top:5%; }.drone-card-2 { right:0; top:28%; }.drone-card-3 { left:2%; bottom:10%; }.drone-card-4 { right:1%; bottom:2%; }
    .drone-info-progress { height:3px; overflow:hidden; border-radius:5px; background:#192846; }
    .drone-info-progress i { display:block; height:100%; border-radius:inherit; background:linear-gradient(90deg,#33d9ce,#4d75ff); }
    .landing-stats { display:grid; grid-template-columns:repeat(5,1fr); gap:.55rem; margin:.5rem 0 .45rem; }
    .landing-stat { display:grid; gap:.12rem; padding:.65rem .45rem; border:1px solid rgba(178,200,255,.1); border-radius:12px; background:rgba(255,255,255,.045); text-align:center; box-shadow:inset 0 1px rgba(255,255,255,.025); }
    .landing-stat strong { color:#edf3ff; font-size:1.25rem; letter-spacing:-.04em; line-height:1.2; }
    .landing-stat span { color:#aab8d2; font-size:.7rem; line-height:1.35; }
    .landing-section { padding:2.5rem 0 1.2rem; scroll-margin-top:1rem; }
    .landing-section-heading small { color:#57d9e8; font:.74rem 'DM Mono',monospace; letter-spacing:.17em; }
    .landing-section-heading h2 { margin:.5rem 0; color:#edf3ff; font-size:1.8rem; letter-spacing:-.05em; line-height:1.2; }
    .landing-section-heading p { max-width:650px; color:#aab8d2; font-size:.88rem; line-height:1.7; }
    .landing-capability-grid { display:grid; grid-template-columns:repeat(3,1fr); gap:.6rem; margin-top:.8rem; }
    .landing-capability { min-height:130px; padding:1rem; border:1px solid rgba(178,200,255,.1); border-radius:12px; background:rgba(255,255,255,.045); }
    .landing-capability b { color:#dce7fa; font-size:.82rem; }.landing-capability p { margin:.45rem 0 0; color:#aab8d2; font-size:.72rem; line-height:1.6; }
    .landing-workflow { display:flex; gap:.55rem; overflow-x:auto; padding:.2rem 0 .7rem; scrollbar-width:thin; }
    .landing-step { flex:0 0 145px; min-height:112px; padding:.7rem; border:1px solid rgba(178,200,255,.1); border-radius:11px; background:rgba(255,255,255,.045); }
    .landing-step small { color:#57d9e8; font:.72rem 'DM Mono',monospace; }.landing-step b { display:block; margin:.4rem 0; color:#dce7fa; font-size:.82rem; }.landing-step p { margin:0; color:#aab8d2; font-size:.75rem; line-height:1.5; }
    .landing-modules { display:grid; grid-template-columns:repeat(4,1fr); gap:.55rem; }
    .landing-module { padding:.75rem; border:1px solid rgba(178,200,255,.1); border-radius:11px; background:rgba(255,255,255,.045); }
    .landing-module b { color:#dce7fa; font-size:.76rem; }.landing-module p { color:#aab8d2; font-size:.7rem; }
    .landing-module small { display:block; margin-top:.45rem; color:#91bbff; font-size:.66rem; line-height:1.55; }
    .model-metrics-note { margin:.75rem 0 0; color:#899bb8; font-size:.68rem; line-height:1.55; }
    .store-product-art { display:flex; height:126px; flex-direction:column; align-items:center; justify-content:center; gap:.3rem; margin-bottom:.65rem; border:1px solid rgba(178,200,255,.08); border-radius:10px; background:radial-gradient(circle at 50% 25%,rgba(75,125,225,.2),rgba(7,15,34,.5)); }
    .store-product-art span { font-size:2.4rem; line-height:1; }
    .store-product-art small,.store-product-id { color:#8295b3; font:.58rem 'DM Mono',monospace; }
    .store-product-name { display:-webkit-box; min-height:2.5em; overflow:hidden; color:#e7efff; font-size:.78rem; font-weight:650; line-height:1.3; -webkit-box-orient:vertical; -webkit-line-clamp:2; }
    .store-product-sub { min-height:1.4em; margin:.2rem 0; color:#91a2bc; font-size:.65rem; }
    .store-product-rating { margin:.35rem 0; color:#ffd27a; font-size:.66rem; }
    .store-product-price { margin:.35rem 0; color:#f4f7ff; font-size:1rem; font-weight:750; }
    .store-product-stock { margin:.25rem 0 .45rem; color:#82d8a8; font-size:.62rem; }
    .store-product-stock.out { color:#ff9b9b; }
    .landing-stack { display:flex; flex-wrap:wrap; gap:.4rem; }
    .landing-footer { display:flex; justify-content:space-between; gap:1rem; padding:1rem 0; border-top:1px solid rgba(255,255,255,.07); color:#96a6c0; font-size:.76rem; }
    .landing-caption { position:fixed; z-index:10; bottom:14px; left:14px; max-width:290px; padding:.65rem .8rem; border:1px solid rgba(255,255,255,.08); border-left:2px solid #45cfe1; border-radius:8px; background:#071126dc; color:#b6c4dc; font-size:.76rem; backdrop-filter:blur(12px); }
    .model-disclaimer { margin:0 0 2rem; color:#aab8d2; font:.7rem 'DM Mono',monospace; text-align:right; }
    .fine-print { color:#8798b5; font: .75rem 'DM Mono',monospace; text-align:center; padding-top:.35rem; }
    .caption { color:#97a9c8; border-left:2px solid #45cfe1; padding:.5rem .75rem;
      font-size:.76rem; line-height:1.5; margin-top:1rem; max-width:350px; }
    @media (max-width: 760px) {
      .block-container { padding:1rem 1rem 2rem; }
      .st-key-auth-story { min-height:auto; padding:0 0 .8rem; border-right:0; border-bottom:1px solid rgba(255,255,255,.07); }
      .auth-drone-scene { height:145px; margin:0 auto; }
      .caption { display:none; }
      .landing-nav { grid-template-columns:1fr auto; gap:.5rem; }
      .landing-nav-links { grid-column:1 / -1; grid-row:2; justify-content:space-between; gap:.4rem; }
      .landing-hero { grid-template-columns:1fr; gap:.35rem; padding-top:.8rem; }
      .landing-visual { min-height:300px; grid-row:2; }
      .landing-stats { grid-template-columns:repeat(2,1fr); }.landing-stat:last-child { grid-column:1 / -1; }
      .landing-capability-grid { grid-template-columns:1fr 1fr; }
      .landing-modules { grid-template-columns:1fr 1fr; }
      .landing-caption { display:none; }
      .landing-footer { flex-direction:column; }
    }
    </style>
    """,
    unsafe_allow_html=True,
)




def render_brand():
    st.markdown(
        '<div class="brand"><span class="brand-dot"></span>SmartLogix <b>AI</b></div>',
        unsafe_allow_html=True,
    )




def _show_database_error(action: str, error: Exception):
    LOGGER.exception("Database error during %s", action)
    detail = str(error).strip().splitlines()[0]
    st.error(
        f"{action.capitalize()} failed ({type(error).__name__}). "
        f"{detail or 'The database request could not be completed.'}"
    )




def _send_account_notification(email: str, name: str, role: str) -> bool:
    try:
        send_account_created_email(email, name, role)
    except EmailDeliveryError as error:
        LOGGER.exception("Account email delivery failed for %s", email)
        st.warning(
            f"The account was created, but its email could not be sent: {error}"
        )
        return False
    return True




def _open_auth(mode: str = "Sign in"):
    st.session_state["show_auth"] = True
    st.session_state["auth_mode"] = mode
    st.rerun()




def _open_landing():
    st.session_state["show_auth"] = False
    st.session_state.pop("auth_mode", None)
    st.rerun()




@st.cache_data(show_spinner=False)
def _load_drone_svg():
    return (PROJECT_DIR / "assets" / "smartlogix_drone.svg").read_text(encoding="utf-8")




@st.cache_data(show_spinner=False)
def _load_model_preview():
    orders = pd.read_csv(PROJECT_DIR / "final_cleaned_orders.csv")


    def package_volume(dimensions):
        parts = re.findall(r"\d+(?:\.\d+)?", str(dimensions))
        if len(parts) != 3:
            return None
        length, width, height = (float(part) for part in parts)
        return length * width * height


    orders["package_volume_cm3"] = orders["package_dimensions_cm"].map(package_volume)
    mode_model = joblib.load(PROJECT_DIR / "best_transport_model.plk")
    eta_model = joblib.load(PROJECT_DIR / "best_delivery_time_model.pkl")
    label_encoder = joblib.load(PROJECT_DIR / "label_encoder.pkl")
    mode_features = list(mode_model.feature_names_in_)
    missing_features = sorted(set(mode_features) - set(orders.columns))
    if missing_features:
        raise ValueError(f"Order data is missing model inputs: {', '.join(missing_features)}")


    eligible_orders = orders.dropna(subset=mode_features)
    if eligible_orders.empty:
        raise ValueError("No complete order row is available for a model preview.")


    sample = eligible_orders.iloc[[0]].copy()
    predicted_class = int(mode_model.predict(sample[mode_features])[0])
    predicted_mode = str(label_encoder.inverse_transform([predicted_class])[0])
    model_score = float(max(mode_model.predict_proba(sample[mode_features])[0]))
    eta_sample = sample.copy()
    eta_sample["transport_mode"] = predicted_mode
    eta_features = list(eta_model.feature_names_in_)
    missing_eta_features = sorted(set(eta_features) - set(eta_sample.columns))
    if missing_eta_features:
        raise ValueError(
            f"Order data is missing ETA model inputs: {', '.join(missing_eta_features)}"
        )
    predicted_eta_hours = float(eta_model.predict(eta_sample[eta_features])[0])


    delivered = orders.loc[
        orders["order_status"].astype(str).str.casefold() == "delivered"
    ].dropna(subset=["actual_delivery_hours", "promised_eta_hours"])
    if delivered.empty:
        raise ValueError("No delivered orders with actual and promised ETAs are available.")
    on_time_percent = float(
        (delivered["actual_delivery_hours"] <= delivered["promised_eta_hours"]).mean() * 100
    )


    fleet = pd.read_csv(PROJECT_DIR / "fleet_vehicles.csv")
    telemetry = pd.read_csv(PROJECT_DIR / "drone_telemetry.csv")
    battery_health = float(telemetry["battery_health_pct"].mean())
    order_id = str(sample.iloc[0]["order_id"])
    origin = str(sample.iloc[0]["origin_city"])
    destination = str(sample.iloc[0]["destination_city"])


    return {
        "cards": [
            {
                "label": "MODEL MODE PREDICTION",
                "value": f"{predicted_mode} · {model_score * 100:.1f}% model score",
            },
            {
                "label": "MODEL ETA PREDICTION",
                "value": f"{predicted_eta_hours:.2f} hours · sample order",
            },
            {
                "label": "SAMPLE ORDER",
                "value": f"{order_id} · {origin} to {destination}",
            },
            {
                "label": "DRONE BATTERY HEALTH IN DATA",
                "value": f"{battery_health:.1f}% average · {len(telemetry):,} readings",
                "progress": battery_health,
            },
        ],
        "stats": [
            {"value": f"{len(orders):,}", "label": "Orders in supplied data"},
            {"value": f"{on_time_percent:.1f}%", "label": "On-time in delivered data"},
            {"value": f"{orders['transport_mode'].nunique()}", "label": "Transport modes"},
            {"value": f"{fleet['vehicle_id'].nunique():,}", "label": "Fleet vehicles in data"},
            {"value": f"{len(telemetry):,}", "label": "Drone telemetry records"},
        ],
    }




@st.cache_data(show_spinner=False)
def _load_route_planning_data():
    engine = get_engine()
    orders = pd.read_sql(
        """
        SELECT
            order_id,
            origin_hub,
            origin_city,
            destination_city,
            destination_state,
            destination_lat,
            destination_lon,
            package_weight,
            transport_mode,
            order_status
        FROM order_table
        """,
        engine,
    )
    fleet = pd.read_sql(
        """
        SELECT
            vehicle_id,
            vehicle_type,
            model_name,
            capacity_kg,
            max_range_km,
            avg_speed_kmph,
            hub_code,
            fleet_status
        FROM fleet_vehicles
        """,
        engine,
    )
    telemetry = pd.read_sql(
        """
        SELECT
            drone_id,
            battery_end_pct,
            battery_health_pct,
            flight_date,
            flight_time
        FROM drone_table
        ORDER BY flight_date DESC NULLS LAST, flight_time DESC NULLS LAST
        """,
        engine,
    )
    return orders, fleet, telemetry




@st.cache_data(show_spinner=False)
def _load_product_catalog():
    return pd.read_csv(PROJECT_DIR / "cleand_product_catalog.csv")




def _reset_catalog_page():
    st.session_state["catalog_page"] = 0




def render_model_prediction():
    st.markdown("## Model Prediction")
    st.caption(
        "Enter shipment details to predict the transport mode and estimated delivery time."
    )


    try:
        orders = pd.read_csv(PROJECT_DIR / "final_cleaned_orders.csv")
        mode_model = joblib.load(PROJECT_DIR / "best_transport_model.plk")
        eta_model = joblib.load(PROJECT_DIR / "best_delivery_time_model.pkl")
        label_encoder = joblib.load(PROJECT_DIR / "label_encoder.pkl")
    except (OSError, KeyError, ValueError, AttributeError) as error:
        LOGGER.exception("Could not load prediction models")
        st.error(f"Prediction models could not be loaded: {error}")
        return


    sample = orders.iloc[[0]].copy()


    left, right = st.columns(2)
    with left:
        st.markdown("### Shipment")
        quantity = st.number_input("Quantity", min_value=1, max_value=100, value=max(1, int(sample.iloc[0].get("quantity", 1))))
        
        distance_km = st.number_input("Distance (km)", min_value=0.0, value=float(sample.iloc[0].get("distance_km", 50)), step=1.0)
        package_weight = st.number_input("Package weight (kg)", min_value=0.0, value=float(sample.iloc[0].get("package_weight", 1)), step=0.1)
        length = st.number_input("Length (cm)", min_value=1.0, value=20.0, step=1.0)
        width = st.number_input("Width (cm)", min_value=1.0, value=20.0, step=1.0)
        height = st.number_input("Height (cm)", min_value=1.0, value=20.0, step=1.0)
        is_hazmat = st.toggle("Hazardous material", value=False)
        delivery_priority = st.selectbox(
            "Delivery priority",
            ["Express", "Standard","Economy","Same Day"],
            index=1,
        )


    with right:
        st.markdown("### Cost and ETA")
        destination_lat = st.number_input("Destination latitude", min_value=-90.0, max_value=90.0, value=float(sample.iloc[0].get("destination_lat", 28.4595)))
        destination_lon = st.number_input("Destination longitude", min_value=-180.0, max_value=180.0, value=float(sample.iloc[0].get("destination_lon", 77.0266)))
        order_value = st.number_input("Order value (₹)", min_value=0.0, value=float(sample.iloc[0].get("order_value_inr", 1000)), step=100.0)
        promised_eta = st.number_input("Promised ETA (hours)", min_value=0.0, value=float(sample.iloc[0].get("promised_eta_hours", 24)), step=1.0)
        delivery_cost = st.number_input("Delivery cost (₹)", min_value=0.0, value=float(sample.iloc[0].get("delivery_cost_inr", 0)), step=50.0)


    if st.button("Predict mode and ETA", type="primary", use_container_width=True):
        volume_cm3 = length * width * height
        mode_row = sample.iloc[[0]].copy()
        mode_row["package_volume_cm3"] = volume_cm3
        mode_updates = {
            "quantity": quantity,
            "package_weight": package_weight,
            "is_hazmat": int(is_hazmat),
            "delivery_priority": delivery_priority,
            "order_value_inr": order_value,
            "promised_eta_hours": promised_eta,
            "delivery_cost_inr": delivery_cost,
            "package_volume_cm3": volume_cm3,
        }
        for column, value in mode_updates.items():
            if column in mode_row.columns:
                mode_row.at[mode_row.index[0], column] = value


        mode_features = list(mode_model.feature_names_in_)
        missing_mode = [column for column in mode_features if column not in mode_row.columns]
        if missing_mode:
            st.error(f"Transport model is missing inputs: {', '.join(missing_mode)}")
            return


        predicted_class = int(mode_model.predict(mode_row[mode_features])[0])
        predicted_mode = str(label_encoder.inverse_transform([predicted_class])[0])
        model_score = float(max(mode_model.predict_proba(mode_row[mode_features])[0]))


        eta_row = mode_row.iloc[[0]].copy()
        eta_updates = {
            "destination_lat": destination_lat,
            "destination_lon": destination_lon,
            "transport_mode": predicted_mode,
            "quantity": quantity,
            "distance_km": distance_km,
            "package_weight": package_weight,
            "is_hazmat": int(is_hazmat),
            "delivery_priority": delivery_priority,
            "order_value_inr": order_value,
            "promised_eta_hours": promised_eta,
            "delivery_cost_inr": delivery_cost,
            "package_volume_cm3": volume_cm3,
        }
        for column, value in eta_updates.items():
            eta_row.at[eta_row.index[0], column] = value


        eta_features = list(eta_model.feature_names_in_)
        missing_eta = [column for column in eta_features if column not in eta_row.columns]
        if missing_eta:
            st.error(f"ETA model is missing inputs: {', '.join(missing_eta)}")
            return


        predicted_eta = float(eta_model.predict(eta_row[eta_features])[0])
        predicted_eta = max(predicted_eta, 0.0)


        metric1, metric2 = st.columns(2)
        metric1.metric("Recommended transport mode", predicted_mode)
        metric2.metric("Estimated delivery time", f"{predicted_eta:.2f} hours")
        st.progress(min(model_score, 1.0), text=f"Mode confidence: {model_score * 100:.1f}%")




def render_route_optimization():
    st.markdown("## Route Optimization")
    st.caption(
        "Create a route preview from pending orders and available vehicles. "
        "This does not dispatch vehicles or change order records."
    )
    try:
        orders, fleet, telemetry = _load_route_planning_data()
    except (OSError, ValueError, KeyError, SQLAlchemyError) as error:
        LOGGER.exception("Could not load route-planning data")
        st.error(f"Route optimization data could not be loaded: {error}")
        return


    selected_order_id = st.session_state.get("route_selected_order")
    route_selected = (
        orders.loc[
            orders["order_id"].astype(str).str.strip()
            == str(selected_order_id).strip()
        ]
        if selected_order_id
        else pd.DataFrame()
    )
    if not route_selected.empty:
        selected_row = route_selected.iloc[0]
        st.info(
            f"Routing selected order {selected_row['order_id']} "
            f"from {selected_row['origin_hub']}."
        )
        if st.button("Clear selected order", key="clear_route_selected_order"):
            st.session_state.pop("route_selected_order", None)
            st.session_state.pop("route_plan", None)
            st.session_state.pop("route_plan_signature", None)
            st.rerun()


    preselected_mode = (
        str(route_selected.iloc[0]["transport_mode"]).strip()
        if not route_selected.empty
        else "Truck"
    )
    mode_lookup = {str(mode).casefold(): str(mode) for mode in SUPPORTED_MODES}
    preselected_mode = mode_lookup.get(preselected_mode.casefold(), "Truck")
    default_mode_index = SUPPORTED_MODES.index(preselected_mode)
    mode = st.selectbox(
        "Transport mode",
        SUPPORTED_MODES,
        index=default_mode_index,
        key="route_mode",
    )
    mode_fleet = available_vehicles(fleet, mode)
    pending = orders.loc[
        orders["transport_mode"].astype(str).str.casefold().eq(mode.casefold())
        & orders["order_status"].astype(str).str.strip().str.casefold().eq("pending")
    ]
    if not route_selected.empty:
        pending = route_selected.copy()
    pending_hubs = pending["origin_hub"].dropna().astype(str)
    order_hubs = set(pending_hubs)
    vehicle_hubs = set(mode_fleet["hub_code"].dropna().astype(str))
    hub_counts = pending_hubs.value_counts()
    hubs = sorted(
        order_hubs & vehicle_hubs,
        key=lambda hub_code: (-int(hub_counts.get(hub_code, 0)), hub_code),
    )
    if not hubs:
        st.info(f"No available {mode.lower()} vehicles share a hub with pending orders.")
        return


    preselected_hub = (
        str(route_selected.iloc[0]["origin_hub"]).strip()
        if not route_selected.empty
        else None
    )
    if preselected_hub in hubs:
        hub_index = hubs.index(preselected_hub)
    else:
        hub_index = 0
    hub = st.selectbox("Origin hub", hubs, index=hub_index, key="route_hub")
    hub_fleet = mode_fleet.loc[mode_fleet["hub_code"].astype(str).eq(hub)].sort_values(
        ["max_range_km", "capacity_kg"],
        ascending=[False, False],
    )
    vehicle_ids = hub_fleet["vehicle_id"].astype(str).tolist()
    vehicle_id = st.selectbox("Available vehicle", vehicle_ids, key="route_vehicle")
    vehicle = hub_fleet.loc[hub_fleet["vehicle_id"].astype(str).eq(vehicle_id)].iloc[0]
    reserve = 20.0
    if mode.casefold() == "drone":
        reserve = st.slider(
            "Required battery reserve (%)",
            min_value=0.0,
            max_value=50.0,
            value=20.0,
            step=5.0,
            key="route_battery_reserve",
        )


    pending_at_hub = pending.loc[pending["origin_hub"].astype(str).eq(hub)]
    st.caption(
        f"{len(pending_at_hub):,} pending {mode.lower()} order(s) at {hub} · "
        f"{len(hub_fleet):,} available vehicle(s)"
    )
    signature = (mode, hub, vehicle_id, reserve, str(selected_order_id or ""))
    if st.button("Optimize route", type="primary", key="run_route_optimization"):
        with st.spinner("Checking vehicle limits and sequencing pending stops…"):
            try:
                st.session_state["route_plan"] = optimize_route(
                    route_selected if not route_selected.empty else orders,
                    vehicle,
                    telemetry=telemetry,
                    battery_reserve_pct=reserve,
                )
                st.session_state["route_plan_signature"] = signature
            except (KeyError, ValueError, TypeError, AttributeError) as error:
                LOGGER.exception("Route optimization failed")
                st.session_state.pop("route_plan", None)
                st.session_state.pop("route_plan_signature", None)
                st.error(f"Route optimization could not be updated: {error}")
                return


    plan = st.session_state.get("route_plan")
    if plan is None or st.session_state.get("route_plan_signature") != signature:
        st.info("Choose a mode, hub and vehicle, then select Optimize route.")
        return


    if plan["feasible"]:
        st.success(f"Route is feasible for vehicle {vehicle_id}.")
    else:
        st.warning(plan["error"] or "The route does not meet all vehicle constraints.")


    metric_cols = st.columns(3)
    metric_cols[0].metric("Assigned stops", len(plan["stops"]))
    metric_cols[1].metric("Estimated route", f'{plan["distance_km"]:.1f} km')
    metric_cols[2].metric("Total payload", f'{plan["payload_kg"]:.1f} kg')
    if plan["checks"]:
        check_rows = [
            {
                "Constraint": check["name"],
                "Status": "Pass" if check["ok"] else "Needs attention",
                "Details": check["detail"],
            }
            for check in plan["checks"]
        ]
        st.dataframe(pd.DataFrame(check_rows), use_container_width=True, hide_index=True)


    if plan["stops"]:
        st.markdown("### Planned stops")
        st.dataframe(
            pd.DataFrame(
                [
                    {
                        "Stop": stop["route_seq"],
                        "Order": stop["order_id"],
                        "Destination": stop["label"],
                        "Leg estimate (km)": round(stop["leg_km"], 2),
                        "Payload (kg)": round(stop["weight_kg"], 2),
                    }
                    for stop in plan["stops"]
                ]
            ),
            use_container_width=True,
            hide_index=True,
        )
        st.markdown("### Route map")
        try:
            route_map = build_route_map(plan)
            components.html(route_map.get_root().render(), height=520, scrolling=False)
        except (KeyError, ValueError, TypeError, AttributeError) as error:
            LOGGER.exception("Could not render the route map")
            st.warning(f"The route was optimized, but the map could not be updated: {error}")
    if plan["unassigned"]:
        st.markdown("### Orders not assigned")
        st.dataframe(
            pd.DataFrame(plan["unassigned"]),
            use_container_width=True,
            hide_index=True,
        )
    st.caption(
        "Distance is an estimate: road routes use straight-line distance × 1.25; "
        "drone routes use direct-line distance."
    )




def render_landing():
    hero = PAGE_CONFIG["hero"]
    drone_svg = _load_drone_svg()
    try:
        model_preview = _load_model_preview()
    except (OSError, ValueError, KeyError, ImportError, AttributeError) as error:
        LOGGER.exception("Could not generate the landing-page model preview")
        model_preview = None
    with st.container(key="landing-page"):
        if model_preview is None:
            st.warning(
                "Model preview is unavailable. Check that the supplied datasets and saved model files are present."
            )
        brand_col, links_col, sign_in_col, tracker_col = st.columns(
            [1.05, 2.25, .6, .8],
            vertical_alignment="center",
        )
        with brand_col:
            render_brand()
        with links_col:
            links = "".join(
                f'<a href="#{anchor}">{label}</a>'
                for label, anchor in (
                    ("Capabilities", "capabilities"),
                    ("Workflow", "workflow"),
                    ("Stack", "stack"),
                    ("AI Modules", "ai-modules"),
                )
            )
            st.markdown(
                f'<nav class="landing-nav-links">{links}</nav>',
                unsafe_allow_html=True,
            )
        with sign_in_col:
            if st.button("Sign in", key="landing_signin"):
                _open_auth("Sign in")
        with tracker_col:
            st.markdown('<div class="landing-tracker">1 / 14 · Landing</div>', unsafe_allow_html=True)


        st.markdown('<div style="border-top:1px solid rgba(255,255,255,.07);margin:.1rem 0 .4rem"></div>', unsafe_allow_html=True)
        copy_col, visual_col = st.columns([1.05, .95], gap="medium")
        with copy_col:
            technology_chips = "".join(
                '<span class="landing-chip">{}</span>'.format(escape(chip))
                for chip in hero["technology"]
            )
            st.markdown(
                f'<div class="landing-copy">'
                f'<div class="landing-badge"><i></i>{escape(hero["badge"])}</div>'
                f'<div class="landing-title">{escape(hero["title"])} '
                f'<span>{escape(hero["accent"])}</span></div>'
                f'<div class="landing-subtitle">{escape(hero["subtitle"])}</div>'
                f'<p class="landing-description">{escape(hero["description"])}</p>'
                f'<div class="landing-chips">{technology_chips}</div></div>',
                unsafe_allow_html=True,
            )
            launch_col = st.columns([1], gap="small")[0]
            with launch_col:
                if st.button(f'{hero["primary_action"]}  →', key="landing_launch", use_container_width=True):
                    _open_auth("Sign in")


        with visual_col:
            drone_cards = []
            for index, card in enumerate(
                model_preview["cards"] if model_preview else [],
                start=1,
            ):
                progress = card.get("progress")
                progress_markup = (
                    f'<div class="drone-info-progress"><i style="width:{progress}%"></i></div>'
                    if progress is not None
                    else ""
                )
                drone_cards.append(
                    f'<div class="drone-info-card drone-card-{index}">'
                    f'<small>{escape(card["label"])}</small>'
                    f'<strong>{escape(card["value"])}</strong>{progress_markup}</div>'
                )
            st.markdown(
                f'<div class="landing-visual">{drone_svg}{"".join(drone_cards)}</div>',
                unsafe_allow_html=True,
            )


        stats = "".join(
            f'<div class="landing-stat"><strong>{escape(item["value"])}</strong>'
            f'<span>{escape(item["label"])}</span></div>'
            for item in (model_preview["stats"] if model_preview else [])
        )
        st.markdown(f'<div class="landing-stats">{stats}</div>', unsafe_allow_html=True)
        if model_preview:
            st.markdown(
                '<div class="model-disclaimer">Sample model scores are not validation accuracy; '
                'predictions are not live dispatch decisions.</div>',
                unsafe_allow_html=True,
            )


        capabilities = PAGE_CONFIG["capabilities"]
        st.markdown(
            f'<section class="landing-section" id="capabilities">'
            f'<div class="landing-section-heading"><small>{escape(capabilities["eyebrow"])}</small>'
            f'<h2>{escape(capabilities["title"])}</h2><p>{escape(capabilities["description"])}</p></div>'
            f'<div class="landing-capability-grid">'
            + "".join(
                f'<article class="landing-capability"><b>{escape(icon)} &nbsp;{escape(title)}</b>'
                f'<p>{escape(description)}</p></article>'
                for icon, title, description in capabilities["items"]
            )
            + "</div></section>",
            unsafe_allow_html=True,
        )


        workflow = PAGE_CONFIG["workflow"]
        st.markdown(
            f'<section class="landing-section" id="workflow">'
            f'<div class="landing-section-heading"><small>{escape(workflow["eyebrow"])}</small>'
            f'<h2>{escape(workflow["title"])}</h2><p>{escape(workflow["description"])}</p></div>'
            f'<div class="landing-workflow">'
            + "".join(
                f'<article class="landing-step"><small>{index:02d} · {escape(icon)}</small>'
                f'<b>{escape(title)}</b><p>{escape(description)}</p>'
                f'<p>{escape(technology)}</p></article>'
                for index, (icon, title, description, technology) in enumerate(workflow["steps"], start=1)
            )
            + "</div></section>",
            unsafe_allow_html=True,
        )


        modules = PAGE_CONFIG["modules"]
        st.markdown(
            f'<section class="landing-section" id="ai-modules">'
            f'<div class="landing-section-heading"><small>{escape(modules["eyebrow"])}</small>'
            f'<h2>{escape(modules["title"])}</h2></div><div class="landing-modules">'
            + "".join(
                f'<article class="landing-module"><b>{escape(title)}</b>'
                f'<p>{escape(description)}</p><small>{escape(metric)} · {escape(value)}</small></article>'
                for title, description, metric, value, _progress in modules["items"]
            )
            + "</div></section>",
            unsafe_allow_html=True,
        )
        st.markdown(
            '<p class="model-metrics-note">Metrics are from the project notebook test splits and YOLO checkpoint '
            'validation, not live production monitoring. ¹ False-alarm share is 1 − precision among predicted '
            'boxes; it is not the false-positive rate.</p>',
            unsafe_allow_html=True,
        )


        stack = PAGE_CONFIG["stack"]
        st.markdown(
            f'<section class="landing-section" id="stack">'
            f'<div class="landing-section-heading"><small>{escape(stack["eyebrow"])}</small>'
            f'<h2>{escape(stack["title"])}</h2><p>{escape(stack["description"])}</p></div>'
            f'<div class="landing-stack">'
            + "".join(f'<span class="landing-chip">{escape(chip)}</span>' for chip in stack["chips"])
            + "</div></section>",
            unsafe_allow_html=True,
        )


        cta = PAGE_CONFIG["cta"]
        st.markdown(
            f'<section class="landing-section"><div class="landing-section-heading">'
            f'<h2>{escape(cta["title"])}</h2><p>{escape(cta["description"])}</p></div></section>',
            unsafe_allow_html=True,
        )
        create_col, login_col = st.columns([1, 1])
        with create_col:
            if st.button("Create an account  →", key="landing_create_account", use_container_width=True):
                _open_auth("Create account")
        with login_col:
            if st.button("Sign in to the console", key="landing_console_signin", use_container_width=True):
                _open_auth("Sign in")
        footer = PAGE_CONFIG["footer"]
        st.markdown(
            f'<footer class="landing-footer"><span>{escape(footer["left"])}</span>'
            f'<span>{escape(footer["right"])}</span></footer>'
            '<div class="landing-caption"><strong>Capabilities</strong><br>'
            'Saved model previews from the supplied order and telemetry data.</div>',
            unsafe_allow_html=True,
        )




def render_auth():
    left, right = st.columns([1.05, 1], gap="large")
    with left:
        with st.container(key="auth-story"):
            render_brand()
            if st.button("← Back to overview", key="back_to_overview"):
                _open_landing()
            st.markdown(
                f'<div class="auth-drone-scene">{_load_drone_svg()}</div>',
                unsafe_allow_html=True,
            )
            st.markdown('<div class="hero-title">Intelligent logistics,<br>from order to doorstep.</div>', unsafe_allow_html=True)
            st.markdown(
                '<div class="hero-copy">Sign in to the operations console — mode selection, ETA prediction, '
                'route optimisation, drone inspection and the AI assistant.</div>',
                unsafe_allow_html=True,
            )
            for icon, feature in zip(("◉", "↗", "◎", "✦"), PAGE_CONFIG["login"]["features"]):
                st.markdown(f'<div class="feature"><i>{icon}</i>{feature}</div>', unsafe_allow_html=True)
            st.markdown(
                '<div class="caption"><strong>SmartLogix AI</strong><br>Intelligent logistics, from order to doorstep.</div>',
                unsafe_allow_html=True,
            )


    with right:
        with st.container(key="auth-card"):
            auth_options = {
                "options": ["Sign in", "Create account"],
                "label_visibility": "collapsed",
                "key": "auth_mode",
            }
            if "auth_mode" not in st.session_state:
                auth_options["default"] = "Create account"
            auth_mode = st.segmented_control("Authentication", **auth_options)


            with st.container(border=True):
                if auth_mode == "Sign in":
                    st.markdown('<div class="hero-kicker">SECURE ACCESS</div>', unsafe_allow_html=True)
                    st.markdown('<div class="auth-card-title">Welcome back</div>', unsafe_allow_html=True)
                    st.markdown('<div class="auth-card-subtitle">Sign in to your SmartLogix account.</div>', unsafe_allow_html=True)
                    with st.form("sign_in_form", clear_on_submit=False):
                        email = st.text_input("Work email", placeholder="you@company.com")
                        password = st.text_input("Password", type="password", placeholder="Your password")
                        submitted = st.form_submit_button("Sign in  →", use_container_width=True)
                    if submitted:
                        try:
                            user = authenticate(email, password)
                            if user is None:
                                st.error("Email or password is incorrect.")
                            else:
                                st.session_state["smartlogix_user"] = user.__dict__
                                st.rerun()
                        except ValueError as error:
                            st.error(str(error))
                        except (RuntimeError, SQLAlchemyError) as error:
                            _show_database_error("sign-in", error)
                elif auth_mode == "Create account":
                    st.markdown('<div class="hero-kicker">NEW CUSTOMER PROFILE</div>', unsafe_allow_html=True)
                    st.markdown('<div class="auth-card-title">Create your account</div>', unsafe_allow_html=True)
                    st.markdown('<div class="auth-card-subtitle">Set up your customer profile for SmartLogix.</div>', unsafe_allow_html=True)
                    st.markdown(
                        '<div class="auth-notice"><strong>Customer registration</strong> — public sign-up creates a customer account. '
                        'Admin accounts can only be created by an existing admin from the Admin Dashboard.</div>',
                        unsafe_allow_html=True,
                    )
                    name_col, role_col = st.columns([1.15, .85])
                    with name_col:
                        full_name = st.text_input("Full name", placeholder="Enter Name", key="signup_name")
                    with role_col:
                        st.selectbox("Role", ["Customer"], disabled=True, key="signup_role")
                    new_email = st.text_input("Work email", placeholder="you@company.com", key="signup_email")
                    password_col, hub_col = st.columns([1, 1])
                    with password_col:
                        new_password = st.text_input(
                            "Password",
                            type="password",
                            placeholder="At least 8 characters",
                            key="signup_password",
                        )
                    with hub_col:
                        hub = st.selectbox(
                            "Default hub",
                            ["Bengaluru", "Chennai", "Mumbai", "Delhi", "Hyderabad"],
                            key="signup_hub",
                        )
                    score = sum(
                        (
                            len(new_password) >= 8,
                            any(char.isupper() for char in new_password),
                            any(char.isdigit() for char in new_password),
                            any(not char.isalnum() for char in new_password),
                        )
                    )
                    strength = ("Start typing", "Weak", "Fair", "Good", "Very strong")[score]
                    st.markdown(
                        f'<div class="auth-strength"><i style="width:{max(8, score * 25)}%"></i>'
                        f'<span>Password strength — {strength}</span></div>',
                        unsafe_allow_html=True,
                    )
                    accepted = st.checkbox(
                        "I understand this is a customer account.",
                        value=True,
                        key="signup_terms",
                    )
                    if st.button("Create account  →", use_container_width=True, key="create_customer"):
                        if not accepted:
                            st.error("Please confirm the account terms to continue.")
                        else:
                            try:
                                register_customer(
                                    full_name,
                                    new_email,
                                    new_password,
                                )
                                if _send_account_notification(new_email, full_name.strip(), "customer"):
                                    st.success("Account created. A confirmation email was sent.")
                                else:
                                    st.success("Account created. You can now sign in.")
                            except ValueError as error:
                                st.error(str(error))
                            except IntegrityError:
                                st.error("That email is already registered.")
                            except (RuntimeError, SQLAlchemyError) as error:
                                _show_database_error("customer registration", error)
                st.markdown('<div class="fine-print">SmartLogix AI · secure account access · AWS Cloud</div>', unsafe_allow_html=True)
            st.markdown(
                '<div class="auth-log-panel"><p>● Auth flow (simulated)</p>'
                '<code>Actions on this page narrate their authentication steps here.</code></div>',
                unsafe_allow_html=True,
            )




def render_customer_dashboard(user):
    render_brand()
    st.sidebar.markdown("### Customer workspace")
    selected_page = st.sidebar.radio(
        "Navigation",
        ["Product Store", "Customer Support","Customer Setting"],
        key="customer_navigation",
    )
    cart = st.session_state.setdefault("smartlogix_cart", {})
    if not isinstance(cart, dict):
        cart = {}
        st.session_state["smartlogix_cart"] = cart
    cart_count = sum(max(0, int(quantity)) for quantity in cart.values())
    customer_id = str(user.get("customer_id") or "").strip()
    title_col, cart_col, action_col = st.columns([3.2, 1, 1])
    with title_col:
        st.markdown(f"## Welcome, {escape(str(user['name']))}")
        st.caption(
            "Your SmartLogix customer store"
            if selected_page == "Product Store"
            else "Your SmartLogix support chat"
        )
    with cart_col:
        cart_metric_placeholder = st.empty()
    with action_col:
        if st.button("Sign out", key="customer_signout"):
            st.session_state.pop("smartlogix_user", None)
            st.session_state.pop("smartlogix_cart", None)
            st.session_state.pop("catalog_page", None)
            customer_id = str(user.get("customer_id") or "").strip()
            if customer_id:
                st.session_state.pop(f"rag_customer_chat_{customer_id}", None)
            _open_landing()


    if selected_page == "Customer Support":
        st.markdown("### Customer Support Chatbot")
        customer_id = str(user.get("customer_id") or "").strip()
        if not customer_id:
            st.info("A customer ID is required to load your support data.")
            return
        try:
            support_data = rag_customer_data(customer_id)
        except (RuntimeError, SQLAlchemyError, pd.errors.DatabaseError) as error:
            _show_database_error("customer chatbot", error)
        else:
            if support_data is None:
                st.info("No customer support data was found for this account.")
            else:
                rag_chat(f"rag_customer_chat_{customer_id}", support_data, customer_id=customer_id)
        return
    
    elif selected_page == "Customer Setting":
        if not customer_id:
            st.info("A customer ID is required to load your settings.")
            return
        import customer_setting
        customer_setting.customer_setting_page(customer_id)
        return

    try:
        catalog = _load_product_catalog().copy()
    except (OSError, ValueError) as error:
        LOGGER.exception("Could not load the customer product catalog")
        st.error(f"The product catalog could not be loaded: {error}")
        return


    required_columns = {
        "product_id",
        "product_name",
        "category",
        "sub_category",
        "stock_qty",
        "avg_rating",
        "price_currency",
        "price_amount",
    }
    missing_columns = sorted(required_columns - set(catalog.columns))
    if missing_columns:
        LOGGER.error("Product catalog is missing required columns: %s", missing_columns)
        st.error("The product catalog is missing required fields.")
        return


    catalog = catalog.dropna(subset=["product_id", "product_name"]).copy()
    catalog["product_id"] = catalog["product_id"].astype(str).str.strip()
    catalog["product_name"] = catalog["product_name"].astype(str).str.strip()
    catalog = catalog.loc[catalog["product_id"].ne("")].drop_duplicates(
        subset=["product_id"],
        keep="first",
    )
    catalog["_price"] = pd.to_numeric(catalog["price_amount"], errors="coerce")
    catalog["_stock"] = (
        pd.to_numeric(catalog["stock_qty"], errors="coerce")
        .fillna(0)
        .clip(lower=0)
        .astype(int)
    )
    catalog["_rating"] = pd.to_numeric(catalog["avg_rating"], errors="coerce")


    st.markdown("### Shop the product catalog")
    st.write(
        "Browse products from the supplied SmartLogix catalog. Search by product, "
        "filter by category, and add in-stock items to your cart."
    )
    filter_cols = st.columns([2, 1, 1])
    with filter_cols[0]:
        search = st.text_input(
            "Search products",
            placeholder="Product name, category or product ID",
            key="catalog_search",
            on_change=_reset_catalog_page,
        ).strip().casefold()
    categories = sorted(catalog["category"].dropna().astype(str).unique())
    with filter_cols[1]:
        category = st.selectbox(
            "Category",
            ["All categories", *categories],
            key="catalog_category",
            on_change=_reset_catalog_page,
        )
    with filter_cols[2]:
        sort_order = st.selectbox(
            "Sort by",
            ["Featured", "Top rated", "Price: low to high", "Price: high to low"],
            key="catalog_sort",
            on_change=_reset_catalog_page,
        )


    filtered = catalog
    if category != "All categories":
        filtered = filtered.loc[filtered["category"].astype(str).eq(category)]
    if search:
        searchable = (
            filtered[["product_id", "product_name", "category", "sub_category"]]
            .fillna("")
            .astype(str)
            .agg(" ".join, axis=1)
            .str.casefold()
        )
        filtered = filtered.loc[searchable.str.contains(search, regex=False)]
    if sort_order == "Top rated":
        filtered = filtered.sort_values(
            ["_rating", "product_name"],
            ascending=[False, True],
            na_position="last",
        )
    elif sort_order == "Price: low to high":
        filtered = filtered.sort_values(
            ["_price", "product_name"],
            ascending=[True, True],
            na_position="last",
        )
    elif sort_order == "Price: high to low":
        filtered = filtered.sort_values(
            ["_price", "product_name"],
            ascending=[False, True],
            na_position="last",
        )


    if filtered.empty:
        st.info("No products match these filters.")
    else:
        page_size = 12
        page_count = (len(filtered) + page_size - 1) // page_size
        page = min(max(0, int(st.session_state.get("catalog_page", 0))), page_count - 1)
        st.session_state["catalog_page"] = page
        previous_col, page_col, next_col = st.columns([1, 2, 1])
        with previous_col:
            if st.button("← Previous", disabled=page == 0, key="catalog_previous"):
                st.session_state["catalog_page"] = page - 1
                st.rerun()
        with page_col:
            st.caption(
                f"Showing {len(filtered):,} product(s) · Page {page + 1} of {page_count}"
            )
        with next_col:
            if st.button("Next →", disabled=page >= page_count - 1, key="catalog_next"):
                st.session_state["catalog_page"] = page + 1
                st.rerun()


        product_icons = {
            "apparel": "👕",
            "books": "📚",
            "electronics": "🔌",
            "groceries": "🥬",
            "home appliance": "🏠",
            "industrial": "⚙️",
        }
        page_products = filtered.iloc[page * page_size : (page + 1) * page_size]
        for row_start in range(0, len(page_products), 3):
            product_cols = st.columns(3)
            for column, (_, product) in zip(
                product_cols,
                page_products.iloc[row_start : row_start + 3].iterrows(),
            ):
                product_id = str(product["product_id"])
                product_name = str(product["product_name"])
                product_category = str(product["category"])
                sub_category = (
                    str(product["sub_category"])
                    if pd.notna(product["sub_category"])
                    else ""
                )
                product_stock = int(product["_stock"])
                cart_quantity = max(0, int(cart.get(product_id, 0)))
                price_available = pd.notna(product["_price"]) and float(product["_price"]) > 0
                currency = (
                    str(product["price_currency"])
                    if pd.notna(product["price_currency"])
                    else "INR"
                )
                price_text = (
                    f"₹{float(product['_price']):,.2f}"
                    if price_available and currency == "INR"
                    else f"{escape(currency)} {float(product['_price']):,.2f}"
                    if price_available
                    else "Price unavailable"
                )
                rating = (
                    f"★ {float(product['_rating']):.1f} / 5"
                    if pd.notna(product["_rating"])
                    else "Rating not available"
                )
                icon = product_icons.get(product_category.casefold(), "📦")
                with column:
                    with st.container(border=True):
                        st.markdown(
                            f'<div class="store-product-art"><span>{icon}</span>'
                            f'<small>{escape(product_category)}</small></div>'
                            f'<div class="store-product-id">{escape(product_id)}</div>'
                            f'<div class="store-product-name">{escape(product_name)}</div>'
                            f'<div class="store-product-sub">{escape(sub_category)}</div>'
                            f'<div class="store-product-rating">{rating}</div>'
                            f'<div class="store-product-price">{price_text}</div>'
                            f'<div class="store-product-stock{" out" if product_stock <= 0 else ""}">'
                            f'{"Out of stock" if product_stock <= 0 else f"In stock · {product_stock:,} available"}</div>',
                            unsafe_allow_html=True,
                        )
                        if st.button(
                            "Add to cart",
                            key=f"add_product_{product_id}",
                            disabled=not price_available or product_stock <= cart_quantity,
                            use_container_width=True,
                        ):
                            cart[product_id] = cart_quantity + 1
                            st.session_state["smartlogix_cart"] = cart
                            st.toast(f"{product_name} added to your cart.", icon="✅")


    cart = st.session_state.get("smartlogix_cart", {})
    cart_count = sum(max(0, int(quantity)) for quantity in cart.values())
    cart_metric_placeholder.metric("Cart items", cart_count)
    with st.expander(f"🛒 Your cart · {cart_count} item(s)", expanded=cart_count > 0):
        if not cart:
            st.info("Your cart is empty. Add a product to get started.")
        else:
            subtotal = 0.0
            for product_id, quantity in list(cart.items()):
                matches = catalog.loc[catalog["product_id"].eq(product_id)]
                if matches.empty:
                    st.warning(f"Product {product_id} is no longer in the catalog.")
                    continue
                product = matches.iloc[0]
                price = product["_price"]
                if pd.isna(price) or float(price) <= 0:
                    st.warning(f"{product['product_name']} no longer has a listed price.")
                    continue
                line_total = float(price) * int(quantity)
                subtotal += line_total
                currency = str(product["price_currency"])
                price_symbol = "₹" if currency == "INR" else f"{currency} "
                item_col, remove_col = st.columns([4, 1])
                with item_col:
                    st.write(
                        f"**{product['product_name']}** · {int(quantity)} × "
                        f"{price_symbol}{float(price):,.2f} = "
                        f"{price_symbol}{line_total:,.2f}"
                    )
                with remove_col:
                    if st.button("Remove", key=f"remove_product_{product_id}"):
                        if int(quantity) <= 1:
                            cart.pop(product_id, None)
                        else:
                            cart[product_id] = int(quantity) - 1
                        st.session_state["smartlogix_cart"] = cart
                        st.rerun()
            st.metric("Cart subtotal", f"₹{subtotal:,.2f}")
            st.caption("Cart items are kept for this signed-in session; checkout is not connected yet.")




def render_admin_dashboard(user):
    render_brand()
    if user.get("role") != "admin":
        st.error("Admin access required.")
        return


    st.sidebar.markdown(
        '<div class="brand"><span class="brand-dot"></span>SmartLogix <b>AI</b></div>',
        unsafe_allow_html=True,
    )
    st.sidebar.markdown("### Admin workspace")
    st.sidebar.caption("Navigation")
    selected_page = st.sidebar.radio(
        "Navigation",
        ["Dashboard", "All Orders", "Model Prediction", "Live Tracking", "Route Optimizer",
         "Vehicles Maintenance", "Drone Deaction","RAG","Analysis","Customer Reviews","Admin Setting"],
        key="admin_navigation",
        label_visibility="collapsed",
    )


    title_col, action_col = st.columns([4, 1])
    with title_col:
        st.markdown(f"## {selected_page}")
        st.caption(f"Signed in as {user['name']} · {user['email']}")
    with action_col:
        if st.button("Sign out", key="admin_signout"):
            st.session_state.pop("smartlogix_user", None)
            st.session_state.pop("rag_admin_chat", None)
            _open_landing()


    if selected_page == "Dashboard":
        try:
            runpy.run_path(str(PROJECT_DIR / "dashbord.py"), run_name="smartlogix_admin_dashboard")
        except (RuntimeError, SQLAlchemyError, pd.errors.DatabaseError) as error:
            _show_database_error("admin dashboard", error)
        _render_admin_overview(user)
    elif selected_page == "All Orders":
        _render_admin_orders()
    elif selected_page == "RAG":
        _render_admin_rag()
    elif selected_page == "Route Optimizer":
        render_route_optimization()
    elif selected_page == "Model Prediction":
        render_model_prediction()
    elif selected_page == "Live Tracking":
        render_tracking_page()
    elif selected_page =="Vehicles Maintenance":
        _render_vehicles_maintenance()
    elif selected_page == "Drone Deaction":
        _render__drone_deaction()
    elif selected_page == "Analysis":
        _render_analysis()
    elif selected_page=="Customer Reviews":
        _render__customer_reviews()
    elif selected_page =="Admin Setting":
        _render_admin_setting()



def _open_admin_route(order_id, transport_mode, origin_hub):
    st.session_state["route_selected_order"] = str(order_id)
    st.session_state["route_mode"] = str(transport_mode).strip().title()
    st.session_state["route_hub"] = str(origin_hub).strip()
    st.session_state.pop("route_plan", None)
    st.session_state.pop("route_plan_signature", None)
    st.session_state["admin_navigation"] = "Route Optimizer"




def _open_admin_tracking(order_id):
    st.session_state["selected_order"] = str(order_id)
    st.session_state["admin_navigation"] = "Live Tracking"




def _render_admin_orders():
    st.markdown("### All Orders")
    query = """
        SELECT
            o.order_id,
            c.customer_name,
            p.product_name,
            o.order_date,
            o.origin_city,
            o.origin_hub,
            o.destination_city,
            o.origin_city || ' -> ' || o.destination_city AS route,
            o.transport_mode,
            o.order_status,
            o.promised_eta_hours,
            o.actual_delivery_hours,
            o.delivery_cost_inr,
            CASE
                WHEN o.actual_delivery_hours IS NOT NULL
                     AND o.promised_eta_hours IS NOT NULL
                THEN o.actual_delivery_hours - o.promised_eta_hours
                ELSE NULL
            END AS delivery_delay_hours
        FROM order_table o
        LEFT JOIN customers_table c ON o.customer_id = c.customer_id
        LEFT JOIN products_table p ON p.product_id = o.product_id
        ORDER BY o.order_date DESC
    """
    try:
        orders = pd.read_sql(query, get_engine())
        if orders.empty:
            st.info("No orders have been created yet.")
            return
        for column in (
            "promised_eta_hours",
            "actual_delivery_hours",
            "delivery_cost_inr",
            "delivery_delay_hours",
        ):
            orders[column] = pd.to_numeric(orders[column], errors="coerce")
        orders["order_date"] = pd.to_datetime(orders["order_date"], errors="coerce")


        status_values = ["All"] + sorted(
            orders["order_status"].dropna().astype(str).unique().tolist()
        )
        mode_values = ["All"] + sorted(
            orders["transport_mode"].dropna().astype(str).unique().tolist()
        )
        status_pick = st.selectbox("Order status", status_values)


        filtered = orders.copy()
        if status_pick != "All":
            filtered = filtered[
                filtered["order_status"].astype(str).str.casefold()
                == status_pick.casefold()
            ]


        st.caption(f"{len(filtered):,} of {len(orders):,} orders")
        metric1, metric2, metric3, metric4 = st.columns(4)
        metric1.metric("Delayed", int((filtered["delivery_delay_hours"] > 0).sum()))
        metric2.metric("On time", int((filtered["delivery_delay_hours"] <= 0).sum()))
        metric3.metric(
            "Avg delay",
            f"{filtered['delivery_delay_hours'].dropna().mean():.1f} h"
            if filtered["delivery_delay_hours"].notna().any()
            else "-",
        )
        metric4.metric(
            "Total delivery cost",
            f"₹{filtered['delivery_cost_inr'].fillna(0).sum():,.0f}",
        )


        order_ids = filtered["order_id"].astype(str).tolist()
        if not order_ids:
            st.info("No orders match the selected filters.")
            return
        selected_order = st.selectbox(
            "Select order",
            order_ids,
            key="admin_selected_tracking_order",
        )
        selected_row = filtered.loc[
            filtered["order_id"].astype(str) == str(selected_order)
        ].iloc[0]
        st.button(
            "View live map",
            type="primary",
            key="open_admin_tracking",
            on_click=_open_admin_tracking,
            args=(str(selected_order),),
        )
        st.button(
            "Optimize this order",
            key="open_admin_route",
            on_click=_open_admin_route,
            args=(
                str(selected_order),
                str(selected_row["transport_mode"]),
                str(selected_row["origin_hub"]),
            ),
        )


        with st.expander("Change order", expanded=False):
            status_choices = sorted(
                set(status_values[1:])
                | {"Pending", "In Transit", "Out for Delivery", "Delivered", "Returned"}
            )
            current_status = str(selected_row["order_status"]).strip()
            status_index = (
                status_choices.index(current_status)
                if current_status in status_choices
                else 0
            )
            new_status = st.selectbox(
                "Order status",
                status_choices,
                index=status_index,
                key=f"change_status_{selected_order}",
            )


            mode_choices = sorted(
                set(mode_values[1:])
                | {"Drone", "Bike", "Van", "Truck", "Air Cargo", "Ship"}
            )
            current_mode = str(selected_row["transport_mode"]).strip()
            mode_index = (
                mode_choices.index(current_mode)
                if current_mode in mode_choices
                else 0
            )
            new_mode = st.selectbox(
                "Transport mode",
                mode_choices,
                index=mode_index,
                key=f"change_mode_{selected_order}",
            )


            promised_default = (
                float(selected_row["promised_eta_hours"])
                if pd.notna(selected_row["promised_eta_hours"])
                else 24.0
            )
            actual_default = (
                float(selected_row["actual_delivery_hours"])
                if pd.notna(selected_row["actual_delivery_hours"])
                else 0.0
            )
            cost_default = (
                float(selected_row["delivery_cost_inr"])
                if pd.notna(selected_row["delivery_cost_inr"])
                else 0.0
            )
            promised_eta = st.number_input(
                "Promised ETA (hours)",
                min_value=0.0,
                value=promised_default,
                step=0.5,
                key=f"change_promised_{selected_order}",
            )
            actual_eta = st.number_input(
                "Actual delivery (hours)",
                min_value=0.0,
                value=actual_default,
                step=0.5,
                key=f"change_actual_{selected_order}",
            )
            delivery_cost = st.number_input(
                "Delivery cost (₹)",
                min_value=0.0,
                value=cost_default,
                step=50.0,
                key=f"change_cost_{selected_order}",
            )


            if st.button("Save order changes", type="primary", key=f"save_order_{selected_order}"):
                try:
                    engine = get_engine()
                    with engine.begin() as connection:
                        connection.execute(
                            text(
                                """
                                UPDATE order_table
                                SET order_status = :order_status,
                                    transport_mode = :transport_mode,
                                    promised_eta_hours = :promised_eta_hours,
                                    actual_delivery_hours = :actual_delivery_hours,
                                    delivery_cost_inr = :delivery_cost_inr
                                WHERE order_id = :order_id
                                """
                            ),
                            {
                                "order_status": new_status,
                                "transport_mode": new_mode,
                                "promised_eta_hours": promised_eta,
                                "actual_delivery_hours": actual_eta,
                                "delivery_cost_inr": delivery_cost,
                                "order_id": selected_order,
                            },
                        )
                    st.success(f"Order {selected_order} updated.")
                    st.rerun()
                except (SQLAlchemyError, ValueError, TypeError) as error:
                    LOGGER.exception("Could not update order")
                    _show_database_error("order update", error)


        st.dataframe(
            filtered,
            use_container_width=True,
            hide_index=True,
            height=620,
        )
    except (RuntimeError, SQLAlchemyError, pd.errors.DatabaseError) as error:
        _show_database_error("all orders", error)

def _render_vehicles_maintenance():
    
    st.title("Vehicles Maintenance")
    
    
    #----Load manitenenaces Model----
    @st.cache_resource
    def load_artifacts():
        with open(PROJECT_DIR /"best_maintain_model.plk","rb") as file:
            model = pickle.load(file)
            #-----load encoder------
        with open(PROJECT_DIR /"best_maintain_model_le.plk","rb") as le_file:
            le=pickle.load(le_file)
            return model,le
    clf_model,loaded_le=load_artifacts()    
    
    #-----DB connection------
    def get_db():
        from smartlogic_auth import get_engine
        return get_engine()
    
    st.markdown("""
    <style>
    /*Metric cards stylin*/
    div[data-testid="stMetric"]{
        width:100%;
        height:120px;
        border:1px solid #8A9BB8;
        padding:15px;
        box-sizing:border-box;
        display:flex;
        flex-direction:column;
        justify-content:center;
    }
    </style>
    """,unsafe_allow_html=True
    )
    # ----Total Vehicle query----
    col1,col2,col3=st.columns(3)
    
    query="""
        SELECT COUNT(DISTINCT vehicle_id) AS total_vehicle
        FROM fleet_vehicles
    """
    with col1:
        with st.container(border=True):
             total=pd.read_sql(query,get_db())
             st.metric("🚛Total Assets",
                       (int(total.iloc[0]["total_vehicle"])))
             st.caption("Total Hub")
    query="""
                SELECT fleet_status , COUNT(*) AS total
                FROM fleet_vehicles
                GROUP BY fleet_status 
            """
    df=pd.read_sql(query,get_db())
    service = df.loc[df["fleet_status"]=="Active","total"].sum()
    maintenance= df.loc[df["fleet_status"]=="Maintenance","total"].sum()
    
    with col2:
        with st.container(border=True):
            st.metric("IN SERVICE",int(service))  
    with col3:
        with st.container(border=True):
            st.metric("Maintenaces",int(maintenance))
    
    
    query="""
         SELECT vehicle_type,
         COUNT(*) AS total,
         COUNT (*) FILTER(WHERE fleet_status='Active') AS active
         FROM fleet_vehicles
         GROUP BY vehicle_type
         ORDER BY total DESC
        """
        
    avail=pd.read_sql(query,get_db())
    ICONS={"Drone":"🛸","Bike":"🏍️","Van":"🚐","Truck":"🚚",
            "Air Cargo":"✈️","Ship":"🚢"}
    with st.container(border=True):
         h1,h2=st.columns([3,1])
         h1.markdown("**Availability by Vehicle Type** ")
         h2.caption("in service/total")
         
         for _, r in avail.iterrows():
             total =int(r["total"])
             in_service = int(r["active"])
             a,b =st.columns([4,1])
             vtype = r["vehicle_type"]
             a.write(f"{ICONS.get(vtype, '📦')} {vtype}")
             b.write(f"**{in_service}/{total}**")
             st.progress(in_service/total if total else 0)
    
    
    query ="""
           SELECT fleet_status , COUNT(*) AS total
           FROM fleet_vehicles
           GROUP BY fleet_status 
         """
    df_status = pd.read_sql(query,get_db())
    total_assets =int(df_status["total"].sum())
    COLORS={
            "Active":"#16a34a",
            "Maintenance":"#94a3b8",
            "Idle":"#f59e09",
            "Retired":"#dc2626"
        }
    fig=px.pie(
            df_status,
            names="fleet_status",
            values="total",
            hole=0.65,
            color="fleet_status",
            color_discrete_map=COLORS
        )
    fig.update_traces(textinfo="none",sort=False)
    fig.update_layout(
            margin=dict(l=0,r=0,t=0,b=0),
            height=380,
            annotations=[
                dict(text=f"<b>{total_assets}</b>",x=0.5,y=0.5,font_size=28,showarrow=False),
                dict(text="assets",x=0.5,y=0.43,font_size=12,showarrow=False),
            ]
        )
    with st.container(border=True):
         st.subheader("Fleet Status Split")
         st.plotly_chart(fig,use_container_width=True,key="fleet_donut")
    
    query = """
           SELECT * FROM fleet_vehicles
    """
    df = pd.read_sql(query,get_db())
    
    with st.container(border=True):
        st.subheader("Fleet Register")
        st.dataframe(df,use_container_width=True)
    
    
    
    st.subheader("Maintenences")
    col1,col2,col3,col4=st.columns(4)
    
    with col1:
        with st.container(border=True):
            vehicles_type = st.selectbox(
                "Select vehicle",
                ["Select","Drone","Bike","Van","Truck","Air cargo","Ship"],
                key="clf_vehicles"
            )
    
        with st.container(border=True):
            Hub_code =st.selectbox(
                "Select HUB ",['Select','HUB-LUC', 'HUB-CHE', 'HUB-BEN', 'HUB-MAD', 'HUB-AHM', 'HUB-DEL', 'HUB-CHA',
             'HUB-GUR', 'HUB-HYD', 'HUB-GUW', 'HUB-MUM', 'HUB-BHU', 'HUB-NAG', 'HUB-PUN',
                'HUB-KOC', 'HUB-COI', 'HUB-VIS', 'HUB-JAI', 'HUB-KOL', 'HUB-MYS'],
                key="clf_hub"
    
            )
        with st.container(border=True):
            max_range=st.number_input("Enter range",key="clf_max_range")
    
        with st.container(border=True):
            avg_speed=st.number_input("Enter Avg_Speed",key="clf_avg_speed")
        with st.container(border=True):
            labour_hours=st.number_input("Enter labour_hours",key="clf_labour_hours")
    
    with col2:
        with st.container(border=True):
            capacity_kg = st.number_input("Enter_capacity_kg",key="clf_capacity")
        with st.container(border=True):
            odometer_km=st.number_input("odometer_km",key="clf_odometer_km")
        with st.container(border=True):
            cost_inr =st.number_input("Enter Servies Cost",key="cost_inr")
        with st.container(border=True):
            downtime_hours = st.number_input("downtime_hours",key="clf_downtime_hours")
        with st.container(border=True):
            failure_reported = st.selectbox("failure_reported",["select","Y","N"],key="clf_failure_reported")
    with col3:
        with st.container(border=True):
            parts_replaced = st.selectbox(
                "Select Parts Replaced",["select","Motor,ESC",
                                         "Propeller x2", "Brake Pads,Fluid",
                                         "Landing Skid","Battery Pack"],
                                         key="clf_parts_replaced"
            )
        with st.container(border=True):
            insurance_expiry_day = st.date_input("insurance_expiry_day",key="clf_ insurance_expiry_day")
        with st.container(border=True):
            last_service_day= st.date_input("last_service_day",key="clf_")
        
    
    if st.button("predict mainten",key="clf_button"):
        if "Select" in (vehicles_type, Hub_code) or "select" in (failure_reported, parts_replaced):
            st.warning("Please choose all dropdown values first.")
            st.stop()

        insurance_year =insurance_expiry_day.year
        insurance_month =insurance_expiry_day.month
        insurance_day = insurance_expiry_day.day
        last_year = last_service_day.year
        last_month = last_service_day.month
        last_day =last_service_day.day
    
    
        input_data = pd.DataFrame([[
            str(vehicles_type), 
            capacity_kg,
            max_range,
            avg_speed,
            str(Hub_code),
             odometer_km,
            str(parts_replaced),
            labour_hours,
            cost_inr,
            downtime_hours,
        str(failure_reported),
           int(insurance_year),
            int(insurance_month),
            int(insurance_day),
            int(last_year),
            int(last_month),
            int(last_day)
    
        ]],
        columns=[
            "vehicle_type",
            "capacity_kg",
            "max_range_km",
            "avg_speed_kmph",
           "hub_code",
            "odometer_km",
            "parts_replaced",
            "labour_hours",
            "cost_inr",
           "downtime_hours",
           "failure_reported",
            "insurance_expiry_year",
           "insurance_expiry_month",
           "insurance_expiry_day", 
           "last_service_year",
           "last_service_month",
           "last_service_day"
        ]
        
        )
        prediction =clf_model.predict(input_data)
        status_lable = loaded_le.inverse_transform(prediction)[0]
        st.success(f"vehicle_prediction:{status_lable}")
def _render_admin_rag():
    st.markdown("### Admin RAG Support")
    with st.expander("Upload document for chatbot"):
        files = st.file_uploader(
            "Upload PDF",
            type="pdf",
            accept_multiple_files=True,
            key="admin_pdf_files",
        )
        if st.button("Process document", key="admin_process_pdf") and files:
            with st.spinner("Processing"):
                ok = rag_build_index(files)
            if ok:
                st.success("Document read. The chatbot can answer from it now.")
            else:
                st.error("No readable text found in this PDF.")
    try:
        rag_chat("rag_admin_chat", rag_admin_data(),is_admin=True)
    except (RuntimeError, SQLAlchemyError, pd.errors.DatabaseError) as error:
        _show_database_error("admin chatbot", error)


def _render__drone_deaction():

    try:
        runpy.run_path(
            str(PROJECT_DIR / "drone_deaction.py"),
            run_name="Drone Deaction",
        )
    except(RuntimeError, SQLAlchemyError, pd.errors.DatabaseError) as error:
        _show_database_error("Drone Deaction",error)
   


def _render_analysis():
    try:
        runpy.run_path(
            str(PROJECT_DIR / "analysis.py"),
            run_name="Analysis",
        )
    except (RuntimeError, SQLAlchemyError, pd.errors.DatabaseError) as error:
        _show_database_error("Analysis", error)

def _render__customer_reviews():
    try:
        runpy.run_path(
            str(PROJECT_DIR / "customer_reviews.py"),
            run_name="smartlogix_customer_reviews",
        )
    except (RuntimeError, SQLAlchemyError, pd.errors.DatabaseError) as error:
        _show_database_error("customer reviews", error) 

def _render_admin_setting():
    runpy.run_path(
        str(PROJECT_DIR / "admin_setting.py"),
        run_name="AdminSettings",
    )      
    import admin_setting
    admin_setting.admin_settings_page()  

   

def _render_admin_overview(user):
    try:
        engine = get_engine()
        customer_count = get_customer_count(engine)
        customers = get_customers(engine)
    except (RuntimeError, SQLAlchemyError) as error:
        _show_database_error("admin dashboard", error)
        return


    st.metric("Registered customers", customer_count)
    st.markdown("### Customer accounts")
    if customers:
        st.dataframe(pd.DataFrame(customers), use_container_width=True, hide_index=True)
    else:
        st.info("No customer accounts have been created yet.")


    with st.expander("Create an admin account · admin-only"):
        st.caption("Use this form to provision another administrator. Public registration is customer-only.")
        with st.form("create_admin_form", clear_on_submit=True):
            admin_name = st.text_input("Admin full name")
            admin_email = st.text_input("Admin email")
            admin_password = st.text_input("Temporary password", type="password")
            company_id = st.number_input("Company ID", min_value=0, step=1)
            create_admin = st.form_submit_button("Create admin")
        if create_admin:
            try:
                create_admin_account(
                    admin_name,
                    admin_email,
                    admin_password, int(company_id),
                    actor_email=user["email"],
                    engine=engine,
                )
                if _send_account_notification(admin_email, admin_name.strip(), "admin"):
                    st.success("Admin account created. A confirmation email was sent.")
                else:
                    st.success("Admin account created.")
            except PermissionError as error:
                st.error(str(error))
            except ValueError as error:
                st.error(str(error))
            except IntegrityError:
                st.error("That email is already registered, or the company ID is invalid.")
            except SQLAlchemyError as error:
                _show_database_error("admin account creation", error)




def main():
    user = st.session_state.get("smartlogix_user")
    if not user:
        if st.session_state.get("show_auth"):
            render_auth()
        else:
            render_landing()
        return


    if user.get("role") == "admin":
        render_admin_dashboard(user)
    elif user.get("role") == "customer":
        render_customer_dashboard(user)
    else:
        st.error("This account has an unsupported role. Contact an administrator.")
        if st.button("Sign out"):
            st.session_state.pop("smartlogix_user", None)
            _open_landing()




if __name__ == "__main__":
    main()



