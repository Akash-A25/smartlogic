import streamlit as st
import plotly.graph_objects as go
import pandas as pd
from sqlalchemy import text as sql_text
from ultralytics import YOLO
from PIL import Image
import numpy as np







st.title("Drone Damage Detection")

def get_db():
    from smartlogic_auth import get_engine
    return get_engine()

query = """
    SELECT DISTINCT drone_id
    FROM drone_table
    ORDER BY drone_id
"""
ids_df = pd.read_sql(query, get_db())

with st.container(border=True):
    selected_drone_id = st.selectbox(
        "Select Drone ID",
        ids_df["drone_id"].astype(str).tolist(),
        key="drone_select",
    )

query =query = sql_text("""
    SELECT
        d.flight_id,
        f.vehicle_id AS asset_id,
        f.vehicle_type,
        f.fleet_status AS status,
        d.battery_start_pct,
        d.battery_end_pct,
        d.battery_health_pct,
        f.hub_code
    FROM drone_table d
    INNER JOIN fleet_vehicles f
        ON d.drone_id = f.vehicle_id
    WHERE f.vehicle_type = 'Drone'
      AND d.drone_id = :drone_id
    ORDER BY d.flight_id DESC
""")
df = pd.read_sql(query, get_db(), params={"drone_id": selected_drone_id})


st.write(" selected:", selected_drone_id, "| rows:", len(df))  

with st.container(border=True):
    st.subheader("Drone Overview")
    if not df.empty:
        drone = df.iloc[0]
        col1, col2 = st.columns(2)
        with col1:
            st.write("Flight ID ✈️:", drone["flight_id"])
            st.write("Asset ID 🛸:", drone["asset_id"])
            st.write("Vehicle Type 🛸:", drone["vehicle_type"])
            st.write("Status:", drone["status"])
        with col2:
            st.write("Battery Start Pct:", drone["battery_start_pct"])
            st.write("Battery End Pct:", drone["battery_end_pct"])
            st.write("Battery Health Pct:", drone["battery_health_pct"])
            st.write("Hub Code:", drone["hub_code"])
    else:
        st.warning("No data found for this Drone ID")
#----------------Drone Deduction---------
st.subheader("Drone Deduction")

@st.cache_resource
def load_model():
    return YOLO("best (1).pt")

model = load_model()

uploaded_file = st.file_uploader(
    "Upload Drone Image",
    type=["jpg", "jpeg", "png"]
)

if uploaded_file is not None:
    image = Image.open(uploaded_file).convert("RGB")
    st.image(image, caption="Uploaded Drone Image", use_container_width=True)

    if st.button("Detect Damage"):
        im_array = np.array(image)

        results = model.predict(
            source=im_array,
            conf=0.25,
            iou=0.45
        )

        result = results[0]
        result_image = result.plot()  # BGR numpy array

        st.subheader("Detection Result")
        st.image(
            result_image,
            channels="BGR",
            use_container_width=True
        )

        boxes = result.boxes

        if boxes is not None and len(boxes) > 0:
            st.subheader("Damage Detected!")

            best_detection ={}

            for box in boxes:
                class_id=int(box.cls[0])
                confidence = float(box.conf[0])
                class_name = model.names[class_id]

                if class_name not in best_detection:
                    best_detection[class_name]=confidence
                elif confidence>best_detection[class_name]:
                    best_detection[class_name]=confidence
                for class_name,confidence in best_detection.items():
                    st.write("Damage Type:",class_name)
                    st.write("Confidence:",f"{round(confidence*100,2)}%")
                    st.divider()
        else:
            st.success("No damage detected")