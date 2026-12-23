import pandas as pd
import numpy as np
import streamlit as st
from sqlalchemy import text
import plotly.express as px


#-----connect db-----
def get_db():
    from smartlogic_auth import get_engine
    return get_engine()
def run_query(q):
    with get_db().connect() as conn:
        result = conn.execute(text(q))
        return pd.DataFrame(result.fetchall(), columns=result.keys())

#----- Total Orders--------
query ="""
    SELECT COUNT(*) AS total FROM customer_reviews   
"""
col1,col2,col3=st.columns(3)

total=pd.read_sql(query,get_db())

with col1:
    with st.container(border=True):
      st.metric(
        "Total Reviews",int(total.iloc[0]["total"])
    )
with col2:
   query="""
      SELECT ROUND(AVG(rating)::numeric,2) AS 
      avg_rating FROM customer_reviews
    """
   avg_rating = pd.read_sql(query,get_db())
   with st.container(border=True):
      st.metric(
         "AVG Rating",float(avg_rating.iloc[0]["avg_rating"])
      )
with col3:
    query ="""
          SELECT 
          ROUND (
          COUNT(*) FILTER(
          WHERE LOWER(sentiment_label)='neg')*100.0 /NULLIF(COUNT(*),0),
          2) AS neg_rate FROM customer_reviews
    """
    neg_df=pd.read_sql(query,get_db())
    neg_rate=neg_df.iloc[0]["neg_rate"]
    with st.container(border=True):
       st.metric(
        label="Negative Rate",
        value=f"{neg_rate}%"
        )
       
query = """
    SELECT theme, COUNT(*) AS total_reviews
    FROM (
        SELECT
            CASE
                WHEN LOWER(review_text) LIKE '%packaging%' THEN 'Packaging Quality'
                WHEN LOWER(review_text) LIKE '%delivery%' THEN 'Delivery Experience'
                WHEN LOWER(review_text) LIKE '%product quality%' THEN 'Product Quality'
                WHEN LOWER(review_text) LIKE '%late%' THEN 'Late Delivery'
            END AS theme
        FROM customer_reviews
    ) t
    WHERE theme IS NOT NULL
    GROUP BY theme
    ORDER BY total_reviews DESC
"""
theme_df = run_query(query)

st.subheader("Recurring Themes")
fig=px.bar(
   theme_df,
   x='total_reviews',
   y="theme",
   orientation="h",
   text="total_reviews",
   color="total_reviews",
   color_continuous_scale='Blues'
  )
fig.update_layout(
   xaxis_title="Numbers of Reviews",
   yaxis_title="",
   height=300,
   
   )
st.plotly_chart(fig,width="stretch")

query="""
SELECT sentiment_label,COUNT(*) AS total_reviews
FROM customer_reviews
GrOUP BY sentiment_label
ORDER BY sentiment_label
"""
sentiment_df = pd.read_sql(query,get_db())

fig =px.pie(
   sentiment_df,
    names="sentiment_label",
    values="total_reviews",
    hole=0.5,
    title="Sentiment Label"
   )
fig.update_traces(
   textinfo="percent+label",
   textposition="inside"
)
fig.update_layout(
    height=500,
    showlegend=True
) 
st.plotly_chart(fig,use_container_width=True,key="donut_chart")

query="""
     SELECT rating,
      COUNT(*) AS total_reviews
      FROM customer_reviews
      GROUP BY rating
      ORDER BY rating
"""
rating_df= pd.read_sql(query,get_db())
with st.container(border=True):
   st.subheader("Rating Histogram")
   fig=px.bar(
      rating_df,
      x="rating",
      y="total_reviews",
      text="total_reviews",
      color="total_reviews",
      color_continuous_scale="Reds"
   )
   fig.update_layout(
      xaxis_title="Star Rating",
      yaxis_title="Number of Reviews",
      xaxis=dict(
         tickmode="array",
         tickvals=[1,2,3,4,5]
      ),
      height=500,
      showlegend=False
   )
   st.plotly_chart(fig,width="stretch")


query ="""
     SELECT
      r.review_id,
      c.customer_name,
      p.product_name,
      r.review_text,
      o.transport_mode,
      r.rating,
      r.sentiment_label
      FROM customer_reviews r
      INNER JOIN customers_table c
      ON r.customer_id=c.customer_id
      INNER JOIN products_table p
      ON r.product_id =  p.product_id
      INNER JOIN order_table o
      ON o.order_id = r.order_id
      """
sentiment_filter = st.selectbox(
   "Sentiment Filter",
   ["All","pos","neg","neu"]
)

re_df = pd.read_sql(query,get_db())
if sentiment_filter !="All":
    re_df=re_df[re_df["sentiment_label"]==sentiment_filter]

st.dataframe(
    re_df,
    hide_index=True
)