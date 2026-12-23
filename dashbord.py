import pandas as pd
import numpy as np
import streamlit as st
from sqlalchemy import text
import plotly.express as px

st.title("Dashboard")

#----Data Base  Connection-------
def get_db():
    from smartlogic_auth import get_engine
    return get_engine()


#----- Total Orders--------
query ="""
    SELECT COUNT(*) AS total FROM order_table   
"""
total=pd.read_sql(query,get_db())

st.metric(
    "📦Total Order",
    int(total.iloc[0]["total"])
)
#---------deliver,in transit,pending-----
query ="""
      SELECT order_status , COUNT(*) AS total
      FROM order_table
      GROUP BY order_status 
"""

df =pd.read_sql(query,get_db())

col1,col2,col3,col4=st.columns(4)

delivery =df.loc[df["order_status"]=="Delivered","total"].sum()

in_transit = df.loc[df["order_status"]=="In Transit","total"].sum()

pending =df.loc[df["order_status"]=="Pending","total"].sum()



with col1:
    with st.container(border=True):
        st.metric("📨Delivered",int(delivery))
with col2:
    with st.container(border=True):
        st.metric("🚚 In Transit",int(in_transit))
with col3:
    with st.container(border=True):
        st.metric("Pending",int(pending))

#------Total revenue-------
query ="""
       SELECT SUM(delivery_cost_inr) AS revenue
        FROM order_table
"""
revenue = pd.read_sql(query,get_db())
total_cost = revenue.iloc[0]["revenue"]

if pd.isna(total_cost):
    total_cost=0

total_cost=float(total_cost)

with col4:
     with st.container(border=True):
            
            st.metric("Total Revenu",f"₹{total_cost/10000000:,.2f}C")

query="""
    SELECT
       DATE_TRUNC('month',order_date) AS
       order_month,order_status,
       COUNT(*) AS total FROM order_table
       WHERE order_status IN ('Delivered','In Transit','Pending')
       GROUP BY DATE_TRUNC('month',order_date),
       order_status
       ORDER BY order_month
"""
df=pd.read_sql(query,get_db())

pivot_df=df.pivot_table(
    index="order_month",
    columns="order_status",
    values="total",
    fill_value=0
)

col5,col6=st.columns([2,1])

with col5:
    st.subheader("monthly Order Status")
    fig_line = px.line(
        df,
        x="order_month",
        y="total",
        color="order_status",
        markers=True,
        color_discrete_map={
            "Delivered":"green",
           "In Transit":"orange",
           "Pending":"red"
        }
    )
    fig_line.update_layout(legend_title_text="Order Status")
    st.plotly_chart(fig_line,use_container_width=True,key="line_chart")
with col6:
    query = """
            SELECT transport_mode, COUNT(*) AS total
           FROM order_table
           GROUP BY transport_mode
           """
    df_vechile =pd.read_sql(query,get_db())

    fig =px.pie(
    df_vechile,
    names="transport_mode",
    values="total",
    hole=0.5,
    title="Vehicle-wise Distribution"
   )
    total_vechile = int(df_vechile["total"].sum())
    fig.update_layout(
    annotations=[
        dict(
            text=str(total_vechile),
            x=0.5,
            y=0.5,
            font_size=20,
            showarrow=False
        ),
    
    ]
   )
    st.plotly_chart(fig,use_container_width=True,key="donut_chart")

col7,col8=st.columns(2)
with col7:
    query="""
    SELECT
    o.order_id,
    c.customer_name,
    o.origin_city||'➡️'||o.destination_city AS route,
    o.promised_eta_hours,
    o.transport_mode,
    o.order_status
    FROM order_table o
    JOIN customers_table c
      ON o.customer_id=c.customer_id
    ORDER BY o.order_date DESC 
    LIMIT 10
    """
    with st.container(border=True):
        recent_df = pd.read_sql(query,get_db())
        st.subheader("Recent Order")
        st.dataframe(recent_df,use_container_width=True)

with col8:
    query ="""
       SELECT drone_id,flight_id,flight_date,flight_time,battery_health_pct
       FROM drone_table 
       """
    df_d = pd.read_sql(query,get_db())
    df_d["flight_ts"] = pd.to_datetime(df_d["flight_date"].astype(str)+" "+df_d["flight_time"].astype(str))
    latest = df_d.sort_values("flight_ts").groupby("drone_id").tail(1)
    top = latest.sort_values("flight_ts",ascending=False).head(5)
    with st.container(border=True):
        st.markdown("####Recent Drones")
        for _,r in top.iterrows():
            pct=int(r["battery_health_pct"])
            color ="#2ca02c" if pct>=70 else "#ff7f0e" if pct>=40 else "#d62728"
            html =(
            f'<div style ="margin-bottom:14px">'
            f'<div style=display:flex;"justifty-content:space-between">'
            f'<b>{r["drone_id"]}</b><span style="color:gray">.{r["flight_id"]}</span><b>{pct}%</b></div>'
            f'<div style="background:#333;border-radius:6px;height:6px">'
            f'<div style="widht:{pct}%;background:{color};height:6px;border-radius:6px"></div>'
            f'</div>'
            f'<smal style ="color:gray">last flight{str(r["flight_ts"])[:16]}</smal>'
            f'</div>'
        )
            st.markdown(html,unsafe_allow_html=True)


query="""
        SELECT transport_mode , COUNT(DISTINCT assigned_vehicle_id) AS total_vehicles
             FROM order_table
        GROUP BY transport_mode
"""
vehicle_df=pd.read_sql(query,get_db())

col9,col10,col11,col12,col13,col14=st.columns(6)

drone = vehicle_df.loc[vehicle_df["transport_mode"]=="Drone","total_vehicles"].sum()
bike  = vehicle_df.loc[vehicle_df["transport_mode"]=="Bike","total_vehicles"].sum()
van = vehicle_df.loc[vehicle_df["transport_mode"]=="Van","total_vehicles"].sum()
truck = vehicle_df.loc[vehicle_df["transport_mode"]=="Truck","total_vehicles"].sum()

with col9:
    with st.container(border=True):
        st.metric("✈️ Drone",int(drone))

with col10:
    with st.container(border=True):
        st.metric("🏍️Bike",int(bike))

with col11:
    with st.container(border=True):
        st.metric("🚐 Van",int(van))

with col12:
    with st.container(border=True):
        st.metric("🚛Truck",int(truck))

query ="""
       SELECT ROUND(100.0*SUM(CASE WHEN actual_delivery_hours<=promised_eta_hours THEN 1 ELSE 0 END)/COUNT(*),1)
       AS on_time FROM order_table
       WHERE order_status='Delivered' 

       """
on_time =float(pd.read_sql(query,get_db()).iloc[0]["on_time"])

mae_hours=0.992444
mae_min =mae_hours*60

query="""
      SELECT SUM(delivery_cost_inr) AS spend FROM order_table
"""
spend =float(pd.read_sql(query,get_db()).iloc[0]["spend"])

c1,c2,c3=st.columns(3)

with c1:
    with st.container(border=True):
        st.metric("On-Time Delivery",f"{on_time}%")
        st.caption("SLA = actual<promised ETA")
with c2:
    with st.container(border=True):
        st.metric("ETA Model Error",f"{mae_min:.1f}min")
        st.caption("MAE of regression endpoint")
with c3:
    with st.container(border=True):
        st.metric("Logistics Spend ",f"₹{spend:,.0f}")
        st.caption("Total delivery cost")

