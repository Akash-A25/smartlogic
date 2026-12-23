import pandas as pd
import numpy as np
import streamlit as st
from sqlalchemy import text
import plotly.express as px
import pickle
import os

st.title("Vehicles Maintenance")

BASE=r"D:\final project"
#----Load manitenenaces Model----
@st.cache_resource
def load_artifacts():
    with open(os.path.join(BASE,"best_maintain_model.plk"),"rb") as file:
        model = pickle.load(file)
        #-----load encoder------
    with open(os.path.join(BASE,"best_maintain_model_le.plk"),"rb") as le_file:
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
         a.write(f"{ICONS.get(r["vehicle_type"],'📦')}{r["vehicle_type"]}") 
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