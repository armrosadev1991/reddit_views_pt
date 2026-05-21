"""Shared visual constants and Streamlit page setup for the dashboard."""

from __future__ import annotations

import os

import streamlit as st

DATA_ROOT = os.environ.get("DATA_ROOT", "/data")
GOLD_PATH = f"{DATA_ROOT}/gold/price_analytics"
REFRESH_INTERVAL_SECONDS = 30

PT_COLOR = "#27ae60"
ES_COLOR = "#c0392b"
ZONE_COLORS = {"PT": PT_COLOR, "ES": ES_COLOR}

ACCENT_BLUE = "#3498db"
ACCENT_RED = "#e74c3c"
ACCENT_AMBER = "#f39c12"
NEUTRAL = "#7f8c8d"


def setup_page(title: str, icon: str = "⚡") -> None:
    st.set_page_config(
        page_title=f"Energy Monitor · {title}",
        page_icon=icon,
        layout="wide",
        initial_sidebar_state="expanded",
    )
    st.markdown(
        """
        <style>
        section[data-testid="stSidebar"] {background: #0f1419;}
        section[data-testid="stSidebar"] * {color: #e8ecef;}
        div[data-testid="stMetric"] {
            background: #ffffff;
            border: 1px solid #e1e8ed;
            border-radius: 8px;
            padding: 12px 16px;
            box-shadow: 0 1px 2px rgba(0,0,0,0.04);
        }
        div[data-testid="stMetricValue"] {font-size: 1.6rem;}
        div[data-testid="stMetricLabel"] {color: #5c6b7a; font-weight: 500;}
        h1, h2, h3 {color: #1a252f;}
        </style>
        """,
        unsafe_allow_html=True,
    )
