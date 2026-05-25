"""
Paraguay Import Cost Calculator — Frontend (Streamlit v3.0)
Multi-Page App: Rechner, Admin, Verlauf
Communicates with FastAPI backend via REST API.
"""
import streamlit as st
import requests
import os

API_BASE = os.environ.get("API_BASE", "http://127.0.0.1:8000")

st.set_page_config(
    page_title="Paraguay Import Calculator",
    page_icon="🇵🇾",
    layout="wide",
    initial_sidebar_state="expanded",
)

# ── CSS ─────────────────────────────────────────────────────────────────────
st.markdown("""
<style>
    .main-header {
        background: linear-gradient(135deg, #e63946 0%, #d90429 50%, #003049 100%);
        padding: 1.5rem 2rem;
        border-radius: 12px;
        color: white;
        margin-bottom: 1.5rem;
    }
    .main-header h1 { color: white !important; margin: 0; }
    .main-header p { opacity: 0.9; margin: 0.25rem 0 0 0; }

    .value-box {
        background: #f8f9fa;
        border: 2px solid #dee2e6;
        border-radius: 8px;
        padding: 1rem;
        text-align: center;
        font-size: 1.2rem;
        font-weight: 600;
    }
    .value-box.fob { border-color: #2a9d8f; background: #e9f5f3; }
    .value-box.cif { border-color: #e63946; background: #fdf0f0; }
    .value-box.total { border-color: #003049; background: #e8edf1; font-size: 1.5rem; }

    .section-divider {
        border: none;
        border-top: 3px solid #003049;
        margin: 2rem 0;
        opacity: 0.3;
    }

    .st-key-reset_button button {
        font-size: 0.75rem !important;
        padding: 0.15rem 0.5rem !important;
    }
</style>
""", unsafe_allow_html=True)

# ── Sidebar Navigation ──────────────────────────────────────────────────────
st.sidebar.image("https://flagcdn.com/w160/py.png", width=80)
st.sidebar.title("Import Calculator")

page = st.sidebar.radio(
    "Navigation",
    ["🧮 Rechner", "⚙️ Admin", "📋 Verlauf"],
    key="nav",
)

# Language switcher
lang = st.sidebar.selectbox(
    "🌐 Sprache / Language / Idioma",
    ["🇩🇪 Deutsch", "🇬🇧 English", "🇪🇸 Español"],
    key="lang_selector",
)
lang_code = {"🇩🇪 Deutsch": "de", "🇬🇧 English": "en", "🇪🇸 Español": "es"}[lang]

# ── Header ──────────────────────────────────────────────────────────────────
st.markdown("""
<div class="main-header">
    <h1>🇵🇾 Paraguay Import-Kostenkalkulator</h1>
    <p>IAS 2 · Ley 6380/19 · FOB → CIF → Costo por Unidad</p>
</div>
""", unsafe_allow_html=True)

# ── Page Routing ──────────────────────────────────────────────────────────
if page == "🧮 Rechner":
    from pages.rechner import show
    show(API_BASE, lang_code)
elif page == "⚙️ Admin":
    from pages.admin import show
    show(API_BASE, lang_code)
elif page == "📋 Verlauf":
    from pages.verlauf import show
    show(API_BASE, lang_code)
