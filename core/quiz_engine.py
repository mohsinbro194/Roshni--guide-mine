"""Session-state helpers for the one-question-at-a-time quiz."""
from __future__ import annotations
import streamlit as st

DEFAULT_ANSWERS = {
    "is_ke_consumer": True,
    "category": "Home / Apartment",
    "language": "English",
    "domestic_tou": False,
    "protected_rolling_history": False,
    "solar_status": "No solar system",
    "solar_approval_date": None,
    "planning_solar": False,
    "monthly_units": 250,
    "sanctioned_load_kw": 5.0,
    "outage_hours": 2,
    "mdi_kw": None,
    "power_factor": None,
}

def initialize_quiz() -> None:
    if "question_index" not in st.session_state:
        st.session_state.question_index = 0
    if "quiz_answers" not in st.session_state:
        st.session_state.quiz_answers = DEFAULT_ANSWERS.copy()
    else:
        for key, value in DEFAULT_ANSWERS.items():
            st.session_state.quiz_answers.setdefault(key, value)

def answers() -> dict:
    return st.session_state.quiz_answers

def update_answers(**kwargs) -> None:
    st.session_state.quiz_answers.update(kwargs)

def start_fresh() -> None:
    st.session_state.quiz_answers = DEFAULT_ANSWERS.copy()
    st.session_state.question_index = 0
    st.session_state.pop("last_diagnosis", None)
    st.session_state.pop("last_brief", None)
