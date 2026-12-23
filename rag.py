import os
import re
from datetime import date, timedelta

import pandas as pd
import streamlit as st
from dotenv import load_dotenv
from PyPDF2 import PdfReader
from sqlalchemy import text
from langchain_text_splitters import CharacterTextSplitter
from langchain_google_genai import GoogleGenerativeAIEmbeddings
from langchain_community.vectorstores import FAISS
from langchain_google_genai import ChatGoogleGenerativeAI
from langchain_core.prompts import PromptTemplate
from langchain_core.output_parsers import StrOutputParser
from vaderSentiment.vaderSentiment import SentimentIntensityAnalyzer

from smartlogic_auth import get_engine


# ============================================================
# CONFIGURATION
# ============================================================

load_dotenv()

api_key = os.getenv("google_api_key") or os.getenv("GOOGLE_API_KEY")
chat_model = os.getenv("GEMINI_CHAT_MODEL", "gemini-3.5-flash-lite")
embedding_model = os.getenv(
    "GEMINI_EMBEDDING_MODEL",
    "models/gemini-embedding-001",
)

CUSTOMER_TABLE = "customers_table"
ORDERS_TABLE = "order_table"
DELIVERY_TABLE = "delivery_table"
ID_COLUMN = "customer_id"
DATE_COLUMN = "order_date"

CARE_NUMBER = "9999999999"
CARE_MESSAGE = "Please contact customer support at 999-999-9999 for assistance."
GREETING = {
    "hi", "hii", "hello", "hey", "hai", "good morning",
    "good afternoon", "good evening", "vanakkam",
}
GREETING_REPLY = "Hello! How can I help you with your delivery today?"
ADMIN_NO_ANSWER = "I could not find the answer in the database."
CUSTOMER_SCOPE_REPLY = (
    "I can help only with your own order status, delivery ETA, "
    "and rescheduling an eligible delivery."
)

# Set to False in production to hide the technical reason from admins.
SHOW_ADMIN_ERROR_REASON = False

ACTIVE_STATUSES = (
    "pending",
    "in transit",
    "out for delivery",
    "delayed",
    "processing",
)

RESCHEDULE_WORDS = (
    "reschedule",
    "change my delivery",
    "change delivery date",
    "postpone my delivery",
    "postpone delivery",
    "move it to tomorrow",
    "move delivery to tomorrow",
    "tomorrow instead",
    "deliver tomorrow instead",
    "bring it tomorrow instead",
)

# Kept for reference; no longer used to block customer questions.
CUSTOMER_DELIVERY_WORDS = (
    "delivery", "deliver", "arrival", "arrive", "eta", "track",
    "tracking", "order status", "when will", "when is my",
    "where is my", "my order",
)

BLOCKED_TABLES = ("users", "admin_users", "auth")
SENSITIVE_WORDS = ("password",)

analyzer = SentimentIntensityAnalyzer()


# ============================================================
# DATABASE HELPERS
# ============================================================

def query(sql, **params):
    """Run a parameterized read query and remove password columns."""
    df = pd.read_sql_query(text(sql), get_engine(), params=params)
    sensitive_columns = [
        column for column in df.columns
        if any(word in column.lower() for word in SENSITIVE_WORDS)
    ]
    return df.drop(columns=sensitive_columns, errors="ignore")


def get_llm():
    if not api_key:
        raise RuntimeError("Set google_api_key or GOOGLE_API_KEY in the .env file.")
    return ChatGoogleGenerativeAI(
        model=chat_model,
        google_api_key=api_key,
        temperature=0,
    )


def normalize_customer_id(customer_id):
    """Convert numpy/pandas integer types to plain Python so the DB driver accepts them."""
    if hasattr(customer_id, "item"):
        return customer_id.item()
    return customer_id


def customer_data(customer_id):
    """Return the logged-in customer's profile and order summary only."""
    customer_id = normalize_customer_id(customer_id)
    profile = query(
        f"SELECT * FROM {CUSTOMER_TABLE} WHERE {ID_COLUMN} = :id",
        id=customer_id,
    )
    if profile.empty:
        return None

    total = query(
        f"SELECT COUNT(*) AS total FROM {ORDERS_TABLE} WHERE {ID_COLUMN} = :id",
        id=customer_id,
    )
    latest = query(
        f"SELECT * FROM {ORDERS_TABLE} "
        f"WHERE {ID_COLUMN} = :id "
        f"ORDER BY {DATE_COLUMN} DESC LIMIT 20",
        id=customer_id,
    )

    return (
        f"Customer Profile:\n{profile.to_csv(index=False)}\n\n"
        f"Total Orders: {int(total.iloc[0]['total'])}\n\n"
        f"Latest Orders:\n{latest.to_csv(index=False)}"
    )


def admin_data():
    return "Admin has permission to ask system-wide analytics questions."


# ============================================================
# ADMIN: DIRECT CUSTOMER ID LOOKUP (NEW)
# ============================================================

def extract_customer_ids(question):
    """Find IDs like CUST-04483, cust 4483 or CUST04483 in the question."""
    numbers = re.findall(
        r"cust(?:omer)?(?:\s*id)?[\s\-_:#]*(\d+)",
        str(question),
        re.IGNORECASE,
    )
    return list(dict.fromkeys(f"CUST-{int(number):05d}" for number in numbers))


def admin_customer_context(customer_ids):
    """Fetch the named customers directly, without AI-generated SQL."""
    sections = []
    for customer_id in customer_ids:
        match = query(
            f"SELECT {ID_COLUMN} FROM {CUSTOMER_TABLE} "
            f"WHERE UPPER(TRIM(CAST({ID_COLUMN} AS TEXT))) = :id",
            id=customer_id,
        )
        if match.empty:
            sections.append(f"{customer_id}: not found in {CUSTOMER_TABLE}.")
            continue

        stored_id = normalize_customer_id(match.iloc[0][ID_COLUMN])
        sections.append(f"{customer_id}:\n{customer_data(stored_id)}")

    return "\n\n".join(sections)


# ============================================================
# PDF / RAG HELPERS
# ============================================================

def get_pdf_text(pdf_files):
    extracted_text = ""
    for pdf_file in pdf_files:
        pdf_reader = PdfReader(pdf_file)
        for page in pdf_reader.pages:
            page_text = page.extract_text()
            if page_text:
                extracted_text += page_text + "\n"
    return extracted_text


def get_text_chunks(document_text):
    text_splitter = CharacterTextSplitter(
        separator="\n",
        chunk_size=1000,
        chunk_overlap=200,
        length_function=len,
    )
    return text_splitter.split_text(document_text)


def get_emmbeddings():
    """Original function name retained to avoid breaking existing callers."""
    if not api_key:
        raise RuntimeError("Set google_api_key or GOOGLE_API_KEY in the .env file.")
    return GoogleGenerativeAIEmbeddings(
        model=embedding_model,
        google_api_key=api_key,
    )


def get_embeddings():
    return get_emmbeddings()


def create_vector_store(chunks):
    if not chunks:
        raise ValueError("No text chunks were created from the uploaded PDF files.")
    vectorstore = FAISS.from_texts(chunks, get_emmbeddings())
    vectorstore.save_local("faiss_index")
    return vectorstore


def build_index_from_upload(files):
    document_text = get_pdf_text(files)
    if not document_text.strip():
        return False
    chunks = get_text_chunks(document_text)
    create_vector_store(chunks)
    return True


def retrieve_pdf_context(question, k=4):
    """Retrieve PDF context. Used only when a PDF/document answer is needed."""
    if not os.path.exists("faiss_index"):
        return ""

    store = FAISS.load_local(
        "faiss_index",
        get_emmbeddings(),
        allow_dangerous_deserialization=True,
    )
    docs = store.similarity_search(question, k=k)
    return "\n\n".join(doc.page_content for doc in docs)


# ============================================================
# ADMIN: DATABASE QUESTION -> SQL -> RESULT
# ============================================================

def get_schema_text():
    schema_df = query(
        "SELECT table_name, column_name, data_type "
        "FROM information_schema.columns "
        "WHERE table_schema = 'public' "
        "ORDER BY table_name, ordinal_position"
    )

    schema_df = schema_df[
        ~schema_df["column_name"].str.contains("password", case=False, na=False)
    ]
    schema_df = schema_df[
        ~schema_df["table_name"].isin(BLOCKED_TABLES)
    ]

    schema_lines = []
    for table_name, group in schema_df.groupby("table_name", sort=True):
        columns = ", ".join(
            f"{row.column_name} {row.data_type}"
            for row in group.itertuples(index=False)
        )
        schema_lines.append(f"{table_name}({columns})")

    return "\n".join(schema_lines)


def is_safe_select(sql):
    """Basic guard: allow one read-only SELECT/WITH statement only."""
    cleaned_sql = sql.strip().rstrip(";").strip()
    lowered_sql = cleaned_sql.lower()

    if not cleaned_sql:
        return False
    if ";" in cleaned_sql:
        return False
    if not (lowered_sql.startswith("select") or lowered_sql.startswith("with")):
        return False

    forbidden_terms = (
        "insert", "update", "delete", "drop", "alter", "create",
        "truncate", "grant", "revoke", "copy", "call", "execute",
        "pg_sleep", "pg_read_file", "pg_ls_dir", "lo_import",
        "dblink", "nextval", "set_config",
    )
    if re.search(r"\b(" + "|".join(forbidden_terms) + r")\b", lowered_sql):
        return False

    if "password" in lowered_sql:
        return False

    # Word-boundary match so e.g. a column named "author" is not blocked by "auth".
    blocked_pattern = r"\b(" + "|".join(re.escape(t) for t in BLOCKED_TABLES) + r")\b"
    if re.search(blocked_pattern, lowered_sql):
        return False

    return True


def admin_sql_result(question):
    """
    Return (csv_result, sql_used, error_reason).
    error_reason is empty when everything worked. Only admins should call this.
    """
    try:
        schema = get_schema_text()
        if not schema.strip():
            return "", "", "Schema is empty. Check that the tables are in the 'public' schema."

        prompt = PromptTemplate.from_template(
            "You write one PostgreSQL SELECT query to answer the admin's question.\n"
            "Use only the tables and columns in this schema:\n{schema}\n\n"
            "Rules:\n"
            "- Output one SELECT query only; no explanation and no markdown.\n"
            "- Do not use INSERT, UPDATE, DELETE, DDL, or multiple statements.\n"
            "- If the schema cannot answer the question, output exactly NO_SQL.\n"
            "- For Total Orders, count rows from the appropriate orders table.\n"
            "- For Total Sales / Total Revenue, use a genuine order/sales amount column "
            "(for example price, amount, total, order_value) if one exists in the schema.\n"
            "- Do not use delivery_cost as sales revenue unless the admin explicitly asks for delivery cost.\n"
            "- If the question asks for several figures (for example total orders and "
            "total revenue), return them together in ONE query as separate columns.\n"
            "- Customer IDs are text in the form CUST-04483. Keep the hyphen and zeros.\n"
            "- Never query password or authentication data.\n\n"
            "Admin question: {question}"
        )

        sql = (prompt | get_llm() | StrOutputParser()).invoke(
            {"schema": schema, "question": question}
        ).strip()
        sql = sql.replace("```sql", "").replace("```", "").strip()
        sql = sql.rstrip(";").strip()

        if sql.lower().startswith("sql"):
            sql = sql[3:].strip()

        print("ADMIN GENERATED SQL:", sql)

        if sql == "NO_SQL":
            return "", "", (
                "The model decided the database schema cannot answer this question "
                "(for example, no revenue/amount column exists)."
            )
        if not is_safe_select(sql):
            return "", "", f"The generated query was blocked by the safety check: {sql}"

        # Execute inside a read-only transaction with a short timeout.
        with get_engine().begin() as connection:
            connection.execute(text("SET TRANSACTION READ ONLY"))
            connection.execute(text("SET LOCAL statement_timeout = 5000"))
            result_df = pd.read_sql_query(
                text(f"SELECT * FROM ({sql}) AS admin_query_result LIMIT 100"),
                connection,
            )

        result_df = result_df[
            [column for column in result_df.columns if "password" not in column.lower()]
        ]

        if result_df.empty:
            return "", sql, "The query ran but returned no rows."

        return result_df.to_csv(index=False), sql, ""

    except Exception as error:
        print("ADMIN SQL ERROR:", repr(error))
        return "", "", repr(error)


# ============================================================
# CUSTOMER: DELIVERY STATUS / ETA
# ============================================================

def find_order_id_in_question(customer_id, question):
    """Return the customer's own order id if the question mentions one."""
    customer_id = normalize_customer_id(customer_id)
    owned = query(
        "SELECT CAST(order_id AS TEXT) AS order_id "
        "FROM order_table WHERE customer_id = :customer_id",
        customer_id=customer_id,
    )["order_id"].tolist()

    lowered_question = str(question).lower()
    for order_id in owned:
        if re.search(rf"\b{re.escape(order_id.lower())}\b", lowered_question):
            return order_id
    return None


def delivery_traking(customer_id, order_id=None):
    """Return delivery rows for the logged-in customer only."""
    customer_id = normalize_customer_id(customer_id)
    sql = """
        SELECT o.order_id, o.order_status, o.order_date,
               d.event_type, d.event_timestamp
        FROM order_table o
        LEFT JOIN delivery_table d ON o.order_id = d.order_id
        WHERE o.customer_id = :customer_id
    """
    params = {"customer_id": customer_id}

    if order_id is not None:
        sql += " AND CAST(o.order_id AS TEXT) = :order_id"
        params["order_id"] = str(order_id)

    sql += " ORDER BY o.order_date DESC, d.event_timestamp DESC LIMIT 50"

    result = query(sql, **params)

    if result.empty:
        return "No delivery records found"
    return result.to_string(index=False)


def delivery_information(customer_id, order_id):
    """Return one order's delivery information after checking customer ownership."""
    result = delivery_traking(customer_id, order_id)
    if result == "No delivery records found":
        return "No delivery information found for this order"
    return result


def is_customer_delivery_question(question):
    lowered_question = question.lower()
    return any(word in lowered_question for word in CUSTOMER_DELIVERY_WORDS)


def wants_reschedule(question):
    lowered_question = question.lower()
    return any(word in lowered_question for word in RESCHEDULE_WORDS)


# ============================================================
# CUSTOMER: RESCHEDULE TODAY'S DELIVERY TO TOMORROW
# ============================================================

def schedule_for_tomorrow(customer_id, question):
    """
    Add a Scheduled Delivery event for one active order owned by this customer.

    IMPORTANT:
    The current schema stores event history (Order Pickup / Order Delivered),
    not a planned delivery date. Therefore this function cannot prove that
    the order was originally due today. It records a requested schedule event
    only for an order that has been picked up and not yet delivered.
    """
    customer_id = normalize_customer_id(customer_id)

    orders = query(
        """
        SELECT o.order_id
        FROM order_table o
        WHERE o.customer_id = :customer_id
          AND EXISTS (
              SELECT 1
              FROM delivery_table d
              WHERE d.order_id = o.order_id
                AND LOWER(TRIM(d.event_type)) = 'order pickup'
          )
          AND NOT EXISTS (
              SELECT 1
              FROM delivery_table d
              WHERE d.order_id = o.order_id
                AND LOWER(TRIM(d.event_type)) = 'order delivered'
          )
        ORDER BY o.order_date DESC
        """,
        customer_id=customer_id,
    )

    if orders.empty:
        return "No active picked-up delivery was found for your account."

    # Match an Order ID if the customer included one in the message.
    orders["order_id"] = orders["order_id"].astype(str)
    question_text = str(question).lower()

    matching_ids = [
        order_id for order_id in orders["order_id"]
        if order_id.lower() in question_text
    ]

    if matching_ids:
        order_id = matching_ids[0]
    elif len(orders) == 1:
        order_id = orders.iloc[0]["order_id"]
    else:
        return "You have multiple active orders. Please provide your Order ID."

    tomorrow = date.today() + timedelta(days=1)

    # Check whether this order already has a Scheduled Delivery event.
    existing = query(
        """
        SELECT event_timestamp
        FROM delivery_table
        WHERE CAST(order_id AS TEXT) = :order_id
          AND LOWER(TRIM(event_type)) = 'scheduled delivery'
        ORDER BY event_timestamp DESC
        LIMIT 1
        """,
        order_id=order_id,
    )

    if not existing.empty:
        return (
            f"Order {order_id} already has a Scheduled Delivery event. "
            "Please contact customer support if you need to change it again."
        )

    # Recheck customer ownership in the write statement's transaction.
    with get_engine().begin() as connection:
        owned_order = connection.execute(
            text(
                """
                SELECT order_id
                FROM order_table
                WHERE CAST(order_id AS TEXT) = :order_id
                  AND customer_id = :customer_id
                """
            ),
            {
                "order_id": order_id,
                "customer_id": customer_id,
            },
        ).first()

        if owned_order is None:
            return "Order not found in your account."

        connection.execute(
            text(
                """
                INSERT INTO delivery_table (order_id, event_type, event_timestamp)
                VALUES (:order_id, :event_type, :event_date)
                """
            ),
            {
                "order_id": order_id,
                "event_type": "Scheduled Delivery",
                "event_date": tomorrow,
            },
        )

    return (
        f"Your request for order {order_id} has been recorded with "
        f"a Scheduled Delivery event dated {tomorrow:%d %b %Y}. "
        "Please note that this records the request; it does not by itself "
        "confirm that the delivery team has approved the new schedule."
    )


# ============================================================
# CUSTOMER: PRODUCT RECOMMENDATION AND FAQ
# ============================================================

RECOMMEND_WORDS = ("recommend", "suggest", "looking for", "want to buy")
FAQ_WORDS = ("return", "refund", "cancel", "payment", "warranty",
             "password", "account", "policy", "support", "damaged")


def recommend_products(question):
    path = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                        "cleand_product_catalog.csv")
    catalog = pd.read_csv(path)
    catalog = catalog[pd.to_numeric(catalog["stock_qty"], errors="coerce") > 0]

    skip = {"recommend", "suggest", "product", "best", "good", "buy", "want",
            "looking", "for", "the", "me", "my", "some", "any", "can", "you",
            "please", "need", "show", "with", "and", "under", "item", "to"}
    words = [w.rstrip("s") for w in re.findall(r"[a-z]+", question.lower())]
    words = [w for w in words if len(w) > 1 and w not in skip]

    if not words:
        return "Which product are you looking for?"

    searchable = (
        catalog[["product_name", "category", "sub_category"]]
        .fillna("").astype(str).agg(" ".join, axis=1).str.lower()
    )
    score = sum(
        searchable.str.contains(rf"\b{w}(?:s|es)?\b").astype(int)
        for w in words
    )

    if catalog.empty or score.max() == 0:
        return "Sorry, we don't have that product in stock right now."

    matches = catalog[score == score.max()]
    top = matches.sort_values("avg_rating", ascending=False).head(5)

    lines = [
        f"- {p.product_name}: {p.price_currency} {p.price_amount}, "
        f"rating {p.avg_rating}"
        for p in top.itertuples()
    ]
    return "Here is what we have:\n\n" + "\n".join(lines)


def answer_from_faq(question):
    context = retrieve_pdf_context(question)
    print("FAQ CONTEXT:", context)
    if not context:
        return CARE_MESSAGE

    prompt = PromptTemplate.from_template(
        "Answer the customer in English using only this information. "
        "If the answer is not in it, say you don't know and give the support contact.\n\n"
        "{context}\n\nQuestion: {question}"
    )
    return (prompt | get_llm() | StrOutputParser()).invoke(
        {"context": context, "question": question}
    )


# ============================================================
# MAIN CHAT ROUTER: ADMIN AND CUSTOMER ARE KEPT SEPARATE
# ============================================================

def get_answer(question, data="", is_admin=False, customer_id=None):

    print("DEBUG is_admin:", is_admin, "customer_id:", customer_id)

    cleaned_question = question.strip()
    greeting_check = cleaned_question.lower().strip("!.? ")

    # -------- GREETING --------
    if greeting_check in GREETING:
        return GREETING_REPLY

    # -------- API KEY CHECK --------
    if not api_key:
        return "Chatbot Error: Set GOOGLE_API_KEY in the .env file."

    try:

        # =====================================
        # ADMIN ONLY
        # =====================================

        if is_admin:

            # Look up any customer ID named in the question first.
            mentioned_ids = extract_customer_ids(question)
            lookup = admin_customer_context(mentioned_ids) if mentioned_ids else ""
            print("CUSTOMER IDS:", mentioned_ids)

            db_result, sql_used, sql_error = admin_sql_result(question)

            if lookup:
                db_result = (
                    f"Direct customer lookup:\n{lookup}\n\n"
                    f"Other query result:\n{db_result or 'No additional rows.'}"
                )

            if not db_result:
                if SHOW_ADMIN_ERROR_REASON and sql_error:
                    return f"{ADMIN_NO_ANSWER}\n\nReason: {sql_error}"
                return ADMIN_NO_ANSWER

            answer_prompt = PromptTemplate.from_template(
                """
                You are an Admin Data Analytics Assistant.

                Admin Question:
                {question}

                Live Database Result:
                {db_result}

                Rules:
                - Always answer in English.
                - Answer using only the live database result.
                - Give exact total orders and sales when available.
                - Give exact counts and amounts.
                - Do not invent or estimate values.
                - If no matching records exist, explain clearly.
                - The direct customer lookup decides whether a customer exists.
                """
            )

            answer = (
                answer_prompt
                | get_llm()
                | StrOutputParser()
            ).invoke({
                "question": question,
                "db_result": db_result
            })

            return answer

        # =====================================
        # CUSTOMER ONLY
        # =====================================

        if customer_id is None:
            return "Customer ID not found. Please login again."

        customer_id = normalize_customer_id(customer_id)

        # -------- RESCHEDULE DELIVERY --------

        if wants_reschedule(question):

            try:
                return schedule_for_tomorrow(
                    customer_id,
                    question
                )

            except Exception as error:
                print("RESCHEDULE ERROR:", repr(error))
                return CARE_MESSAGE

        # -------- PRODUCT RECOMMENDATION --------
        if any(word in question.lower() for word in RECOMMEND_WORDS):
            return recommend_products(question)

        # -------- FAQ (FROM UPLOADED PDF) --------
        if any(word in question.lower() for word in FAQ_WORDS):
            return answer_from_faq(question)

        # -------- CUSTOMER DELIVERY DATA --------
        # No keyword filter: the prompt below already restricts the answer
        # to this customer's own delivery information.

        order_id = find_order_id_in_question(customer_id, question)
        customer_delivery_info = delivery_traking(customer_id, order_id)

        if customer_delivery_info == "No delivery records found":
            return "No delivery records found for your account."

        # -------- CUSTOMER PROMPT --------

        customer_prompt = PromptTemplate.from_template(
            """
            You are a Customer Delivery Assistant.

            Customer Delivery Information:
            {customer_delivery_info}

            Customer Question:
            {question}

            Rules:
            - Always answer in English.
            - Answer only about this customer's own orders and deliveries.
            - If the question is not about orders or deliveries, reply exactly:
              "I can help only with your own order status, delivery ETA, and rescheduling an eligible delivery."
            - Explain order status using available event information.
            - Explain delivery date only when available.
            - If multiple orders exist and the customer did not name one, summarise
              them briefly and ask which Order ID they mean.
            - Never invent delivery dates or ETA.
            - Never reveal another customer's information.
            - Never provide total sales or system-wide order counts.
            - Never provide admin reports, fleet reports or drone reports.
            - If information is missing, clearly say it is unavailable.
            """
        )

        answer = (
            customer_prompt
            | get_llm()
            | StrOutputParser()
        ).invoke({
            "customer_delivery_info": customer_delivery_info,
            "question": question
        })

        return answer

    except Exception as error:

        print("CHATBOT ERROR:", repr(error))

        return f"Chatbot Error: {str(error)}"


# ============================================================
# SENTIMENT ANALYSIS
# ============================================================

def analyzer_sentiment(review_text):
    scores = analyzer.polarity_scores(review_text)
    sentiment_score = scores["compound"]

    if sentiment_score >= 0.05:
        sentiment_label = "pos"
    elif sentiment_score <= -0.05:
        sentiment_label = "neg"
    else:
        sentiment_label = "neu"

    return sentiment_score, sentiment_label


# ============================================================
# CUSTOMER REVIEW COLLECTION
# ============================================================

def save_customer_review(
    order_id,
    product_id,
    customer_id,
    rating,
    review_title,
    review_text,
    delivery_mode_experienced,
):
    try:
        rating = int(rating)
    except (TypeError, ValueError):
        return "Please enter a rating between 1 and 5."

    if not 1 <= rating <= 5:
        return "Please enter a rating between 1 and 5."

    if not str(review_text).strip():
        return "Please enter your review."

    sentiment_score, sentiment_label = analyzer_sentiment(review_text)

    sql = """
        INSERT INTO customer_reviews
        (
            order_id,
            product_id,
            customer_id,
            rating,
            review_title,
            review_text,
            review_date,
            verified_purchase,
            helpful_votes,
            delivery_mode_experienced,
            experience_sentiment,
            sentiment_label,
            review_time
        )
        VALUES
        (
            :order_id,
            :product_id,
            :customer_id,
            :rating,
            :review_title,
            :review_text,
            CURRENT_DATE,
            FALSE,
            0,
            :delivery_mode_experienced,
            :sentiment_score,
            :sentiment_label,
            CURRENT_TIME
        )
    """

    try:
        with get_engine().begin() as connection:
            connection.execute(
                text(sql),
                {
                    "order_id": order_id,
                    "product_id": product_id,
                    "customer_id": normalize_customer_id(customer_id),
                    "rating": rating,
                    "review_title": str(review_title).strip(),
                    "review_text": review_text,
                    "delivery_mode_experienced": delivery_mode_experienced,
                    "sentiment_score": sentiment_score,
                    "sentiment_label": sentiment_label,
                },
            )
        return f"Review saved successfully! Sentiment: {sentiment_label}"

    except Exception as error:
        print("REVIEW ERROR:", repr(error))
        return "Unable to save review. Please contact support."


# ============================================================
# STREAMLIT CHAT UI
# ============================================================

def chat(key, data="", is_admin=False, customer_id=None):
    """Render chat history and route each new question by user role."""
    history = st.session_state.setdefault(key, [])

    for role, message in history:
        st.chat_message(role).write(message)

    question = st.chat_input("What is your question?", key=f"{key}_input")

    if question:
        st.chat_message("user").write(question)

        with st.spinner("Thinking..."):
            answer = get_answer(
                question,
                data,
                is_admin=is_admin,
                customer_id=customer_id,
            )

        st.chat_message("assistant").write(answer)
        history.append(("user", question))
        history.append(("assistant", answer))