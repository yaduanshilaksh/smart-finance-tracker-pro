import streamlit as st
import sqlite3
import pandas as pd
import plotly.express as px # type: ignore
from datetime import datetime
from sklearn.linear_model import LinearRegression # type: ignore
import numpy as np

DB_NAME = "database.db"

# -----------------------
# DATABASE SETUP
# -----------------------
def init_db():
    conn = sqlite3.connect(DB_NAME)
    c = conn.cursor()

    # Users table
    c.execute('''
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT UNIQUE,
            password TEXT
        )
    ''')

    # Transactions table
    c.execute('''
        CREATE TABLE IF NOT EXISTS transactions (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user TEXT,
            date TEXT,
            type TEXT,
            category TEXT,
            amount REAL,
            description TEXT
        )
    ''')

    conn.commit()
    conn.close()


# -----------------------
# DATABASE FUNCTIONS
# -----------------------
def add_user(username, password):
    conn = sqlite3.connect(DB_NAME)
    c = conn.cursor()
    try:
        c.execute("INSERT INTO users (username, password) VALUES (?, ?)", (username, password))
        conn.commit()
        return True
    except:
        return False
    finally:
        conn.close()

def verify_user(username, password):
    conn = sqlite3.connect(DB_NAME)
    c = conn.cursor()
    c.execute("SELECT * FROM users WHERE username=? AND password=?", (username, password))
    user = c.fetchone()
    conn.close()
    return user

def add_transaction(user, date, t_type, category, amount, description):
    conn = sqlite3.connect(DB_NAME)
    c = conn.cursor()
    c.execute('''
        INSERT INTO transactions (user, date, type, category, amount, description)
        VALUES (?, ?, ?, ?, ?, ?)
    ''', (user, date, t_type, category, amount, description))
    conn.commit()
    conn.close()

def load_user_data(user):
    conn = sqlite3.connect(DB_NAME)
    df = pd.read_sql_query("SELECT * FROM transactions WHERE user=?", conn, params=(user,))
    conn.close()
    return df


# -----------------------
# STREAMLIT CONFIG
# -----------------------
st.set_page_config(page_title="Smart Finance SaaS", layout="wide")
init_db()

# -----------------------
# DARK MODE TOGGLE
# -----------------------
theme = st.sidebar.toggle("🌙 Dark Mode")
if theme:
    st.markdown(
        """
        <style>
        body { background-color: #0e1117; color: white; }
        </style>
        """,
        unsafe_allow_html=True
    )

# -----------------------
# LOGIN SYSTEM
# -----------------------
if "user" not in st.session_state:
    st.session_state.user = None

if st.session_state.user is None:
    st.title("🔐 Login / Register")

    choice = st.radio("Select", ["Login", "Register"])

    username = st.text_input("Username")
    password = st.text_input("Password", type="password")

    if choice == "Register":
        if st.button("Create Account"):
            if add_user(username, password):
                st.success("Account Created! Please Login.")
            else:
                st.error("Username already exists!")

    if choice == "Login":
        if st.button("Login"):
            if verify_user(username, password):
                st.session_state.user = username
                st.success("Login Successful!")
                st.rerun()
            else:
                st.error("Invalid Credentials")

    st.stop()

# -----------------------
# MAIN APP
# -----------------------
st.sidebar.success(f"Logged in as: {st.session_state.user}")
if st.sidebar.button("Logout"):
    st.session_state.user = None
    st.rerun()

st.title("💰 Smart Finance Tracker PRO")

menu = st.sidebar.selectbox(
    "Navigation",
    ["Dashboard", "Add Transaction", "Transactions"]
)

df = load_user_data(st.session_state.user)

# -----------------------
# DASHBOARD
# -----------------------
if menu == "Dashboard":

    if df.empty:
        st.warning("No transactions yet.")
    else:
        df['date'] = pd.to_datetime(df['date'])

        # Date Range Filter
        start_date = st.date_input("Start Date", df['date'].min())
        end_date = st.date_input("End Date", df['date'].max())

        df = df[(df['date'] >= pd.to_datetime(start_date)) &
                (df['date'] <= pd.to_datetime(end_date))]

        income = df[df['type'] == 'income']['amount'].sum()
        expense = df[df['type'] == 'expense']['amount'].sum()
        savings = income - expense

        col1, col2, col3 = st.columns(3)
        col1.metric("Income", f"{income:.2f}")
        col2.metric("Expense", f"{expense:.2f}")
        col3.metric("Savings", f"{savings:.2f}")

        # -----------------------
        # Budget Progress
        # -----------------------
        st.subheader("🎯 Monthly Budget Tracker")
        budget = st.number_input("Set Monthly Budget", min_value=0.0)

        progress = 0 if budget == 0 else min(expense / budget, 1.0)
        st.progress(progress)

        if expense > budget:
            st.error("⚠ Budget Exceeded!")
        else:
            st.success(f"Remaining: {budget - expense:.2f}")

        # -----------------------
        # Expense Pie Chart
        # -----------------------
        df_exp = df[df['type'] == 'expense']
        if not df_exp.empty:
            fig = px.pie(df_exp, names="category", values="amount",
                         title="Expense Distribution")
            st.plotly_chart(fig, use_container_width=True)

        # -----------------------
        # AI Forecasting
        # -----------------------
        st.subheader("📈 Expense Forecast (AI)")

        monthly = df_exp.copy()
        monthly['month'] = monthly['date'].dt.to_period("M").astype(str)
        monthly = monthly.groupby('month')['amount'].sum().reset_index()

        if len(monthly) > 2:
            monthly['index'] = range(len(monthly))
            X = monthly[['index']]
            y = monthly['amount']

            model = LinearRegression()
            model.fit(X, y)

            future_index = np.array([[len(monthly)]])
            prediction = model.predict(future_index)[0]

            st.info(f"Predicted Next Month Expense: {prediction:.2f}")

# -----------------------
# ADD TRANSACTION
# -----------------------
elif menu == "Add Transaction":

    with st.form("add_form"):
        date = st.date_input("Date", datetime.now())
        t_type = st.selectbox("Type", ["income", "expense"])
        category = st.text_input("Category")
        amount = st.number_input("Amount", min_value=0.0)
        description = st.text_area("Description")

        submitted = st.form_submit_button("Add")

        if submitted:
            add_transaction(
                st.session_state.user,
                str(date),
                t_type,
                category,
                amount,
                description
            )
            st.success("Transaction Added!")
            st.rerun()

# -----------------------
# TRANSACTIONS VIEW
# -----------------------
elif menu == "Transactions":

    if df.empty:
        st.warning("No transactions found.")
    else:
        st.dataframe(df, use_container_width=True)

        csv = df.to_csv(index=False).encode('utf-8')
        st.download_button(
            "Download CSV",
            csv,
            "transactions.csv",
            "text/csv"
        )