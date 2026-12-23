# smartlogic
AI-powered logistics app built with Streamlit, featuring LightGBM models for transport mode, ETA and vehicle maintenance prediction, live order tracking, route optimization and a Gemini RAG chatbot.
# SmartLogix AI

An AI-powered logistics management application built with Streamlit. It combines machine learning models, live order tracking, route optimization and a RAG chatbot, with separate access for admins and customers.

## Features

- Login and authentication connected to a database
- Admin dashboard and All Orders page
- Live order tracking and route optimization
- Transport mode and ETA prediction on a model deployment page
- Vehicle maintenance prediction on its own page
- Model analysis page with confusion matrices
- Customer reviews dashboard
- Product categories for customers
- RAG chatbot for admins and customers
- Settings, managed by the admin

## Machine Learning Workflow

1. **Data collection**
2. **Exploratory Data Analysis (EDA)**
3. **Outlier treatment:** outliers were checked and clipped to upper and lower boundaries.
4. **Feature selection:** correlation analysis for ETA prediction; ANOVA and t-tests for the transport mode and vehicle maintenance models. The top 10 features were used for the final models.
5. **Model training and evaluation**
6. **Deployment:** trained models were saved as pickle files and loaded into the Streamlit application.

## Models

LightGBM performed best on all three tasks.

| Task | Models compared | Best model | Score |
|---|---|---|---|
| Transport mode (classification) | Logistic Regression, KNN, Decision Tree, Random Forest, XGBoost, LightGBM | LightGBM | Accuracy: 97.84%, F1: 0.9784 |
| ETA (regression) | Linear Regression, KNN, Decision Tree, Random Forest, XGBoost, LightGBM | LightGBM | R²: 0.9727 |
| Vehicle maintenance (classification) | Logistic Regression, KNN, Decision Tree, Random Forest, XGBoost, LightGBM | LightGBM | Accuracy: 92.96%, F1: 0.9290 |

## RAG Chatbot

The admin uploads a PDF, which is split into chunks and converted into embeddings. The chatbot retrieves the relevant chunks to answer questions. It also answers from database records, and customers can see only their own data.

- **LLM:** Gemini Flash
- **Embeddings:** Gemini Embedding

## Tech Stack

- **Language:** Python
- **Web framework:** Streamlit
- **Database:** PostgreSQL
- **Machine learning:** Scikit-learn, XGBoost, LightGBM
- **Visualization:** Plotly
- **Generative AI:** Google Gemini API

## Getting Started

```bash
git clone <your-repository-url>
cd <repository-folder>
pip install -r requirements.txt
streamlit run app.py
```

Before running, set up your database connection and Gemini API key. Do not commit passwords or API keys to GitHub.

## AI Assistance

GitHub Copilot, Claude, ChatGPT and Gemini were used as coding assistants for parts such as page layouts and index creation.
