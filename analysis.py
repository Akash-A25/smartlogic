import json
import pandas as pd
import plotly.express as px
import streamlit as st



def get_db():
    from smartlogic_auth import get_engine
    return get_engine()


col1,col2,col3=st.columns(3)

query="""
    SELECT actual_delivery_hours,promised_eta_hours
    FROM order_table     
"""
on_time = pd.read_sql(query,get_db())

on_time =on_time.dropna(subset=["actual_delivery_hours","promised_eta_hours"])
on_time_percentage =(
    on_time["actual_delivery_hours"]
      <=on_time["promised_eta_hours"]
).mean()*100

with col1:
    with st.container(border=True):
        st.metric(
        label="On-Time Delivery",
        value=f"{on_time_percentage:.1f}%"
    )

with col2:
    with open("eta_metrics.json","r") as f:
        metrics=json.load(f)
    
    mae=metrics["mae"]
    with st.container(border=True):
        st.metric(
            "ETA Model Error (MAE)",
            f"{mae:.2f} hours"
        )
with col3:
    query="""
        SELECT SUM(delivery_cost_inr) AS total_spend
        FROM order_table
    """
    spend_df = pd.read_sql(query,get_db())
    total_spend = spend_df["total_spend"].iloc[0]
    with st.container(border=True):
        st.metric("logistics",
                  f"₹{total_spend:.2f}")
col4,col5 =st.columns([1,1])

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
line_df = pd.read_sql(query,get_db())
with col4:
    fig =px.line(
        line_df,
        x="order_month",
        y="total",
        color="order_status",
        markers=True,
        title="Delivery Volume & Exception"
    )
    with st.container(border=True):
        st.plotly_chart(fig,use_container_width=True,key='delivery_line_chart')

with col5:
    query ="""
       SELECT transport_mode,
       COUNT(*) AS total
       FROM order_table
       GROUP BY transport_mode
       """
    donut_df= pd.read_sql(query,get_db())
    donut_fig = px.pie(
        donut_df,
        names="transport_mode",
        values="total",
        hole=0.55,
        title="Transport Mode Distribution"
    )
    with st.container(border=True):
        st.plotly_chart(donut_fig,use_container_width=True,key='transport_donut_chart')

col6,col7=st.columns([1,1])

query="""
     SELECT location_city, COUNT(*) AS total_orders FROM delivery_table
     GROUP BY location_city ORDER BY total_orders DESC
"""
orders_df=pd.read_sql(query,get_db())
with col6:
    fig = px.bar(
    orders_df.head(10),
       x="location_city", 
            y="total_orders", 
            title="Top Destination Cities by Orders")
    with st.container(border=True):
        st.plotly_chart(fig, use_container_width=True)

query = """
SELECT
    transport_mode,
    actual_delivery_hours,
    promised_eta_hours
FROM order_table
"""

mode_df = pd.read_sql(query, get_db())
with col7:
    mode_df = mode_df.dropna(
    subset=[
        "transport_mode",
        "actual_delivery_hours",
        "promised_eta_hours"
    ]
    )
    mode_df["on_time"] = (
    mode_df["actual_delivery_hours"]
    <= mode_df["promised_eta_hours"]
    )
    ontime_df = (
    mode_df.groupby("transport_mode")["on_time"]
    .mean()
    .mul(100)
    .reset_index(name="on_time_percentage")
  )
    fig = px.bar(
    ontime_df,
    x="on_time_percentage",
    y="transport_mode",
    orientation="h",
    title="On-Time Delivery % by Mode",
    text_auto=".1f"
   )
    with st.container(border=True):
        st.plotly_chart(fig,use_container_width=True,key="ontime_by_mode")






#-----Clasical model Transport Mode Confusion matrix----
with open("mode_confusion.json") as f:
    data = json.load(f)
st.subheader("Transport Model Classifier-Confusion Matrix")
st.caption(f"macro-F1{data['macro_f1']}")

df=pd.DataFrame(data["matrix"],index=data["labels"],columns=data["labels"])
st.dataframe(df.style.background_gradient(cmap="Blues",axis=1))

#-------clasical maintences model----
with open(r"D:\final project\maint_confusion.json") as file:
    m= json.load(file)
st.subheader("Maintain Model Classifier-Confusion Matrix")
st.caption(f"Recall{m['recall']}.Recall:{m['macro_f1']}")

df=pd.DataFrame(m["matrix"],index=m["labels"],columns=m["labels"])
st.dataframe(df.style.background_gradient(cmap="Reds",axis=1))

eta_df = pd.DataFrame(metrics["point"])

fig = px.scatter(
    eta_df,
    x="actual",
    y="predicted",
    title="ETA Predicted vs Actual"
)

fig.update_layout(
    xaxis_title="Actual Delivery Time",
    yaxis_title="Predicted Delivery Time"
)

st.plotly_chart(
    fig,
    use_container_width=True,
    key="eta_predicted_actual"
)