from math import asin, cos, radians, sin, sqrt
from pathlib import Path
import re

import folium
import joblib
import pandas as pd
import streamlit as st
from sqlalchemy import text
from streamlit_folium import st_folium

from smartlogic_auth import get_engine


HUBS = {
    "HUB-LUC": ("Lucknow", 26.8467, 80.9462),
    "HUB-CHE": ("Chennai", 13.0827, 80.2707),
    "HUB-BLR": ("Bengaluru", 12.9716, 77.5946),
    "HUB-MAD": ("Madurai", 9.9252, 78.1198),
    "HUB-AMD": ("Ahmedabad", 23.0225, 72.5714),
    "HUB-DEL": ("Delhi", 28.6139, 77.2090),
    "HUB-CHD": ("Chandigarh", 30.7333, 76.7794),
    "HUB-GGN": ("Gurugram", 28.4595, 77.0266),
    "HUB-HYD": ("Hyderabad", 17.3850, 78.4867),
    "HUB-GAU": ("Guwahati", 26.1445, 91.7362),
    "HUB-MUM": ("Mumbai", 19.0760, 72.8777),
    "HUB-BBI": ("Bhubaneswar", 20.2961, 85.8245),
    "HUB-NAG": ("Nagpur", 21.1458, 79.0882),
    "HUB-PUN": ("Pune", 18.5204, 73.8567),
    "HUB-KOC": ("Kochi", 9.9312, 76.2673),
    "HUB-CBE": ("Coimbatore", 11.0168, 76.9558),
    "HUB-VIS": ("Visakhapatnam", 17.6868, 83.2185),
    "HUB-JAI": ("Jaipur", 26.9124, 75.7873),
    "HUB-KOL": ("Kolkata", 22.5726, 88.3639),
    "HUB-MYS": ("Mysuru", 12.2958, 76.6394),
}

ICONS = {
    "truck": "TRUCK",
    "bike": "BIKE",
    "van": "VAN",
    "car": "CAR",
    "air cargo": "AIR CARGO",
    "drone": "DRONE",
    "ship": "SHIP",
}

PROJECT_DIR = Path(__file__).resolve().parent
REFRESH_SECONDS = 5


# --------------------------------------------------------------------------
# Models and predictions
# --------------------------------------------------------------------------
def _find_model_file(*names):
    for name in names:
        path = PROJECT_DIR / name
        if path.exists():
            return path
    raise FileNotFoundError(f"None of these model files were found: {names}")


@st.cache_resource(show_spinner=False)
def load_prediction_models():
    return (
        joblib.load(_find_model_file("best_transport_model.pkl", "best_transport_model.plk")),
        joblib.load(_find_model_file("best_delivery_time_model.pkl")),
        joblib.load(_find_model_file("label_encoder.pkl")),
    )


@st.cache_data(show_spinner=False)
def load_cleaned_orders():
    return pd.read_csv(PROJECT_DIR / "final_cleaned_orders.csv")


def _package_volume(dimensions):
    parts = re.findall(r"\d+(?:\.\d+)?", str(dimensions))
    if len(parts) != 3:
        return None
    length, width, height = (float(part) for part in parts)
    return length * width * height


@st.cache_data(show_spinner=False, ttl=600)
def predict_transport_and_eta(order_id):
    try:
        mode_model, eta_model, label_encoder = load_prediction_models()
        orders = load_cleaned_orders()
    except Exception:
        return None

    matches = orders[
        orders["order_id"].astype(str).str.strip() == str(order_id).strip()
    ]
    if matches.empty:
        return None

    sample = matches.iloc[[0]].copy()
    if "package_volume_cm3" not in sample.columns and "package_dimensions_cm" in sample.columns:
        sample["package_volume_cm3"] = sample["package_dimensions_cm"].map(_package_volume)

    mode_features = list(mode_model.feature_names_in_)
    if any(name not in sample.columns for name in mode_features):
        return None

    mode_input = sample[mode_features].dropna()
    if mode_input.empty:
        return None

    predicted_class = int(mode_model.predict(mode_input)[0])
    predicted_mode = str(label_encoder.inverse_transform([predicted_class])[0])
    confidence = float(max(mode_model.predict_proba(mode_input)[0]))

    eta_input = sample.loc[mode_input.index].copy()
    eta_input["transport_mode"] = predicted_mode
    eta_features = list(eta_model.feature_names_in_)
    if any(name not in eta_input.columns for name in eta_features):
        return None

    eta_input = eta_input[eta_features].dropna()
    if eta_input.empty:
        return None

    predicted_eta = float(eta_model.predict(eta_input)[0])
    return {
        "mode": predicted_mode,
        "confidence": confidence,
        "eta_hours": max(predicted_eta, 0.0),
    }


# --------------------------------------------------------------------------
# Geometry
# --------------------------------------------------------------------------
def haversine(a, b):
    """Distance in km between two (lat, lon) points."""
    lat1, lon1, lat2, lon2 = map(radians, [a[0], a[1], b[0], b[1]])
    h = (
        sin((lat2 - lat1) / 2) ** 2
        + cos(lat1) * cos(lat2) * sin((lon2 - lon1) / 2) ** 2
    )
    return 6371 * 2 * asin(sqrt(h))


# --------------------------------------------------------------------------
# Database access
# --------------------------------------------------------------------------
@st.cache_data(ttl=300, show_spinner=False)
def _fetch_orders():
    # No try/except here: st.cache_data does not cache exceptions,
    # so a temporary DB failure is never stored for 5 minutes.
    return pd.read_sql(
        text(
            """
            SELECT order_id, origin_hub, origin_city, destination_city,
                   destination_lat, destination_lon,
                   transport_mode, order_status
            FROM order_table
            WHERE destination_lat IS NOT NULL
              AND destination_lon IS NOT NULL
              AND transport_mode IS NOT NULL
            ORDER BY order_date DESC
            LIMIT 500
            """
        ),
        get_engine(),
    )


def load_orders():
    try:
        df = _fetch_orders().copy()
    except Exception as error:
        st.error(f"Could not load orders from the database: {error}")
        return pd.DataFrame()

    if df.empty:
        return df

    df["dest_lat"] = pd.to_numeric(df["destination_lat"], errors="coerce")
    df["dest_lon"] = pd.to_numeric(df["destination_lon"], errors="coerce")

    # Fix swapped lat/lon columns if the data was stored the wrong way round.
    if df["dest_lat"].median() > 40 and df["dest_lon"].median() < 40:
        df[["dest_lat", "dest_lon"]] = df[["dest_lon", "dest_lat"]].values

    df["hub_lat"] = df["origin_hub"].map(
        lambda hub: HUBS.get(str(hub).strip().upper(), (None, None, None))[1]
    )
    df["hub_lon"] = df["origin_hub"].map(
        lambda hub: HUBS.get(str(hub).strip().upper(), (None, None, None))[2]
    )

    df = df.dropna(subset=["dest_lat", "dest_lon", "hub_lat", "hub_lon"])
    df = df[df["dest_lat"].between(6, 38) & df["dest_lon"].between(68, 98)]
    return df.reset_index(drop=True)


# --------------------------------------------------------------------------
# Page
# --------------------------------------------------------------------------
def render_tracking_page():
    st.title("Live Tracking")

    orders = load_orders()
    if orders.empty:
        st.warning(
            "No orders with a known hub and delivery coordinates. "
            "Check that the HUBS keys match order_table.origin_hub."
        )
        return

    c1, c2, c3 = st.columns([2, 4, 1])

    status_options = ["All"] + sorted(
        orders["order_status"].dropna().astype(str).unique().tolist()
    )
    status_pick = c1.selectbox("Status", status_options)

    if status_pick == "All":
        view = orders
    else:
        view = orders[
            orders["order_status"].astype(str).str.casefold() == status_pick.casefold()
        ]
    view = view.drop_duplicates(subset="order_id").reset_index(drop=True)

    if view.empty:
        st.info("No orders for this status.")
        return

    rows_by_id = {str(row["order_id"]): row for _, row in view.iterrows()}
    order_ids = list(rows_by_id.keys())

    def label_for(order_id):
        row = rows_by_id[order_id]
        return (
            f"{order_id} · {row['transport_mode']} · "
            f"{row['origin_city']} -> {row['destination_city']}"
        )

    default_idx = 0
    selected_order = st.session_state.get("selected_order")
    if selected_order is not None and str(selected_order) in order_ids:
        default_idx = order_ids.index(str(selected_order))

    chosen_id = c2.selectbox(
        "Order", order_ids, index=default_idx, format_func=label_for
    )
    live = c3.toggle("Live", value=True)

    selected_row = rows_by_id[chosen_id]
    start = (float(selected_row["hub_lat"]), float(selected_row["hub_lon"]))
    end = (float(selected_row["dest_lat"]), float(selected_row["dest_lon"]))
    mode = str(selected_row["transport_mode"]).strip()
    icon = ICONS.get(mode.lower(), "VEHICLE")
    status_text = str(selected_row["order_status"]).strip()
    is_delivered = status_text.casefold() == "delivered"
    total_km = haversine(start, end)

    @st.fragment(run_every=REFRESH_SECONDS if live else None)
    def live_panel():
        # No GPS table exists, so the vehicle sits at the hub until the
        # order is delivered, then at the destination.
        current = end if is_delivered else start

        left_km = 0.0 if is_delivered else haversine(current, end)
        fraction = 1.0 if is_delivered else (
            min(max(1 - left_km / total_km, 0.0), 1.0) if total_km > 0 else 1.0
        )
        progress = round(fraction * 100)

        route_map = folium.Map(location=current, zoom_start=6, tiles="OpenStreetMap")

        # One straight line: hub -> destination
        folium.PolyLine(
            [start, end], color="#2563eb", weight=5, tooltip="Route"
        ).add_to(route_map)

        folium.Marker(
            start,
            tooltip=f"Hub: {selected_row['origin_city']}",
            icon=folium.Icon(color="green", icon="home", prefix="fa"),
        ).add_to(route_map)
        folium.Marker(
            end,
            tooltip=f"Delivery: {selected_row['destination_city']}",
            icon=folium.Icon(color="red", icon="flag", prefix="fa"),
        ).add_to(route_map)
        folium.Marker(
            current,
            tooltip=f"{mode} · {chosen_id}",
            icon=folium.DivIcon(
                html=(
                    '<div style="font-size:12px;font-weight:bold;'
                    'text-shadow:0 0 4px #fff">'
                    f"{icon}</div>"
                )
            ),
        ).add_to(route_map)

        route_map.fit_bounds([start, end], padding=(40, 40))
        st_folium(
            route_map,
            height=500,
            use_container_width=True,
            returned_objects=[],
            key=f"live_map_{chosen_id}",
        )

        k1, k2, k3, k4 = st.columns(4)
        k1.metric("Vehicle", icon)
        k2.metric("Progress", f"{progress}%")
        k3.metric("Distance left", f"{left_km:.1f} km")
        k4.metric("Status", status_text)
        st.progress(fraction)

        prediction = predict_transport_and_eta(chosen_id)
        if prediction:
            p1, p2 = st.columns(2)
            with p1:
                st.markdown("#### Transport Prediction")
                st.metric(
                    "Predicted transport mode",
                    prediction["mode"],
                    f'{prediction["confidence"] * 100:.1f}% confidence',
                )
            with p2:
                st.markdown("#### ETA Prediction")
                eta_hours = prediction["eta_hours"]
                if eta_hours < 1:
                    eta_text = f"{eta_hours * 60:.0f} min"
                else:
                    eta_text = f"{eta_hours:.1f} h"
                st.metric("Predicted delivery time", eta_text)

        if is_delivered or progress >= 100:
            st.success("Delivered. The vehicle has reached the delivery point.")

    live_panel()


if __name__ == "__main__":
    render_tracking_page()