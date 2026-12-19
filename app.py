"""Karachi Roshni Guide — one-question-at-a-time responsive Streamlit experience."""
from __future__ import annotations

import os
from datetime import date

import streamlit as st

from core.ai_coach import generate_gentle_brief
from core.ke_diagnostics import diagnose, load_tariff_config
from core.quiz_engine import answers, initialize_quiz, start_fresh, update_answers
from ui.theme import apply_theme, render_footer

try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass

st.set_page_config(
    page_title="Karachi Roshni Guide",
    page_icon="☀️",
    layout="centered",
    initial_sidebar_state="collapsed",
)
apply_theme()
initialize_quiz()
A = answers()
CONFIG = load_tariff_config()

# The wizard is intentionally linear: only the current question is rendered.
def visible_questions() -> list[str]:
    items = ["ke", "category", "language"]
    if A.get("category") == "Home / Apartment":
        items += ["domestic_tou", "protected_history"]
    items += ["solar_status", "planning_solar"]
    if A.get("solar_status") in ("Net Metering", "Net Billing"):
        items += ["approval_date"]
    items += ["monthly_units", "sanctioned_load", "outage"]
    if A.get("category") != "Home / Apartment":
        items += ["mdi", "power_factor"]
    return items


QUESTION_META = {
    "ke": ("Let's start with your electricity provider", "This helps us decide how cautiously to interpret the result.", "01"),
    "category": ("What kind of connection do you have?", "Choose the option that best matches the tariff category on your bill.", "02"),
    "language": ("Which language feels more comfortable?", "Your gentle summary will use this language.", "03"),
    "domestic_tou": ("Is your home connection on Time of Use (ToU)?", "You can usually find this on your electricity bill or tariff details.", "04"),
    "protected_history": ("Would you like to check protected-slab history?", "For this check, your recent six months of usage may matter—not only this month's units.", "05"),
    "solar_status": ("Do you currently have a solar connection?", "Choose the arrangement shown in your approval or agreement documents.", "06"),
    "planning_solar": ("Are you planning to install solar?", "We can flag the configured policy cutoff as something to verify before you invest.", "07"),
    "approval_date": ("When was your solar approval or agreement issued?", "If you are unsure, check the date on your approval letter. This is used only for an indicative guide.", "08"),
    "monthly_units": ("How many electricity units do you use each month?", "Enter an approximate monthly kWh figure from your latest bill.", "09"),
    "sanctioned_load": ("What is your sanctioned load?", "You can find this in the connection details on your bill.", "10"),
    "outage": ("How long can outages last on a difficult day?", "Choose a typical upper-end estimate. This helps shape backup guidance.", "11"),
    "mdi": ("Do you know your recorded MDI?", "Maximum Demand Indicator (MDI) is usually printed on commercial or industrial bills. Choose 'I don't know' if unavailable.", "12"),
    "power_factor": ("Do you know your power factor?", "Use the value printed on your bill if available. Otherwise, skip it.", "13"),
}

TOTAL_HINT = "A few quick questions · You can go back and change any answer"


def go_to(index: int) -> None:
    st.session_state.question_index = max(0, min(index, len(visible_questions()) - 1))


def render_question(question_id: str):
    """Render exactly one prompt and its answer control."""
    if question_id == "ke":
        current = "Yes, K-Electric" if A.get("is_ke_consumer", True) else "No, another utility"
        choice = st.radio(
            "Is your electricity connection with K-Electric?",
            ["Yes, K-Electric", "No, another utility"],
            index=["Yes, K-Electric", "No, another utility"].index(current),
            label_visibility="collapsed",
            key="answer_ke",
        )
        if choice == "No, another utility":
            st.warning(
                "This guide is configured with K-Electric assumptions. Results for "
                "LESCO, IESCO, MEPCO, FESCO, GEPCO, HESCO, SEPCO and other utilities "
                "may be inaccurate."
            )
        return {"is_ke_consumer": choice == "Yes, K-Electric"}

    if question_id == "category":
        options = [
            "Home / Apartment",
            "Shop / Office (Commercial)",
            "Factory / Warehouse (Industrial)",
        ]
        choice = st.radio(
            "Select your connection type",
            options,
            index=options.index(A.get("category", options[0])),
            label_visibility="collapsed",
            key="answer_category",
        )
        return {"category": choice}

    if question_id == "language":
        choice = st.segmented_control(
            "Choose your summary language",
            options=["English", "Roman Urdu"],
            default=A.get("language", "English"),
            label_visibility="collapsed",
            key="answer_language",
            width="stretch",
        )
        return {"language": choice or "English"}

    if question_id == "domestic_tou":
        choice = st.radio(
            "Is your domestic connection on ToU?",
            ["Yes", "No", "I'm not sure"],
            index={"Yes": 0, "No": 1, "I'm not sure": 2}.get(
                "Yes" if A.get("domestic_tou") else "No", 1
            ),
            label_visibility="collapsed",
            key="answer_tou",
        )
        return {"domestic_tou": choice == "Yes"}

    if question_id == "protected_history":
        choice = st.radio(
            "Do you want to include the six-month usage-history reminder?",
            ["Yes, check my recent history", "No, just this month's usage"],
            index=0 if A.get("protected_rolling_history") else 1,
            label_visibility="collapsed",
            key="answer_history",
        )
        return {"protected_rolling_history": choice.startswith("Yes")}

    if question_id == "solar_status":
        options = ["No solar system", "Net Metering", "Net Billing", "I'm not sure"]
        old = A.get("solar_status", "No solar system")
        if old not in options:
            old = "No solar system"
        choice = st.radio(
            "Choose your current solar arrangement",
            options,
            index=options.index(old),
            label_visibility="collapsed",
            key="answer_solar",
        )
        return {"solar_status": choice if choice != "I'm not sure" else "No solar system"}

    if question_id == "planning_solar":
        choice = st.radio(
            "Are you planning a solar installation or new approval?",
            ["Yes", "No"],
            index=0 if A.get("planning_solar") else 1,
            label_visibility="collapsed",
            key="answer_planning",
        )
        return {"planning_solar": choice == "Yes"}

    if question_id == "approval_date":
        existing = A.get("solar_approval_date")
        try:
            existing_date = date.fromisoformat(existing) if isinstance(existing, str) else date(2025, 1, 1)
        except ValueError:
            existing_date = date(2025, 1, 1)
        chosen = st.date_input(
            "Select the date shown on your approval / agreement",
            value=existing_date,
            min_value=date(2000, 1, 1),
            max_value=date.today(),
            label_visibility="collapsed",
            key="answer_approval_date",
        )
        return {"solar_approval_date": chosen.isoformat()}

    if question_id == "monthly_units":
        value = st.number_input(
            "Monthly units (kWh)",
            min_value=0, max_value=100000,
            value=int(A.get("monthly_units", 250)),
            step=10,
            label_visibility="collapsed",
            key="answer_units",
        )
        return {"monthly_units": int(value)}

    if question_id == "sanctioned_load":
        value = st.number_input(
            "Sanctioned load (kW)",
            min_value=0.0, max_value=10000.0,
            value=float(A.get("sanctioned_load_kw", 5.0)),
            step=0.5,
            label_visibility="collapsed",
            key="answer_load",
        )
        return {"sanctioned_load_kw": float(value)}

    if question_id == "outage":
        value = st.slider(
            "Typical outage duration",
            min_value=0, max_value=12,
            value=int(A.get("outage_hours", 2)),
            step=1,
            format="%d hours",
            label_visibility="collapsed",
            key="answer_outage",
        )
        st.markdown(f'<div class="range-value">{value} <span>hours</span></div>', unsafe_allow_html=True)
        return {"outage_hours": int(value)}

    if question_id == "mdi":
        known = st.radio(
            "Do you have an MDI value from your bill?",
            ["I know it", "I don't know"],
            index=0 if A.get("mdi_kw") is not None else 1,
            label_visibility="collapsed",
            key="answer_mdi_known",
        )
        if known == "I don't know":
            return {"mdi_kw": None}
        value = st.number_input(
            "Recorded MDI (kW)",
            min_value=0.0, max_value=10000.0,
            value=float(A.get("mdi_kw") or 0.0),
            step=0.5,
            key="answer_mdi_value",
        )
        return {"mdi_kw": float(value)}

    if question_id == "power_factor":
        known = st.radio(
            "Do you have a power-factor reading?",
            ["I know it", "I don't know"],
            index=0 if A.get("power_factor") is not None else 1,
            label_visibility="collapsed",
            key="answer_pf_known",
        )
        if known == "I don't know":
            return {"power_factor": None}
        value = st.number_input(
            "Power factor",
            min_value=0.0, max_value=1.0,
            value=float(A.get("power_factor") if A.get("power_factor") is not None else 0.95),
            step=0.01,
            format="%.2f",
            key="answer_pf_value",
        )
        return {"power_factor": float(value)}

    return {}


def render_result():
    diagnosis = diagnose(A, CONFIG)
    st.session_state.last_diagnosis = diagnosis
    brief = generate_gentle_brief(A, diagnosis)
    st.session_state.last_brief = brief

    st.markdown('<div class="result-kicker">YOUR PERSONAL ROSHNI GUIDE</div>', unsafe_allow_html=True)
    if not A.get("is_ke_consumer", True):
        st.warning(
            "Non-KE warning: these results use K-Electric assumptions. They may be "
            "inaccurate for LESCO, IESCO, MEPCO, FESCO, GEPCO, HESCO, SEPCO and other utilities."
        )

    st.markdown(
        f'<div class="roshni-card result-card"><span class="roshni-badge">{diagnosis.confidence}</span>'
        f'<h2>{diagnosis.headline}</h2><p class="roshni-muted">{diagnosis.summary}</p>'
        f'<p><b>Guide path:</b> {diagnosis.tariff_path}</p></div>',
        unsafe_allow_html=True,
    )

    one, two, three = st.columns(3)
    floor = (
        f"PKR {diagnosis.estimated_fixed_floor_pkr:,.0f}"
        if diagnosis.estimated_fixed_floor_pkr is not None else "Not estimated"
    )
    one.metric("Est. Fixed Floor", floor)
    two.metric(
        "PF Penalty Risk",
        f"{diagnosis.pf_penalty_risk_pct:.2f}%" if A["category"] != "Home / Apartment" else "N/A",
    )
    three.metric("Focus Scale", diagnosis.focus_scale)

    if diagnosis.warnings:
        st.markdown("#### A few things to check")
        for warning in diagnosis.warnings:
            st.warning(warning)

    st.markdown("#### Your gentle expert checklist")
    for tip in diagnosis.tips:
        st.markdown(f"- {tip}")

    if diagnosis.calculation_notes:
        with st.expander("See how the estimate was worked out"):
            for note in diagnosis.calculation_notes:
                st.write(f"- {note}")
            st.caption(f"Configuration {diagnosis.config_version} · assumptions dated {CONFIG['as_of_date']}")

    st.markdown("#### A simple summary")
    st.markdown(
        f'<div class="roshni-card summary-card">{brief.replace(chr(10), "<br>")}</div>',
        unsafe_allow_html=True,
    )
    report = [
        "KARACHI ROSHNI GUIDE — PERSONAL SUMMARY",
        f"Configuration: {diagnosis.config_version}",
        "",
        brief,
        "",
        "DIAGNOSTIC DETAILS",
        f"Path: {diagnosis.tariff_path}",
        f"Confidence: {diagnosis.confidence}",
        f"Estimated fixed floor: {floor}",
        f"PF penalty risk: {diagnosis.pf_penalty_risk_pct:.2f}%",
        "",
        "CALCULATION NOTES",
        *diagnosis.calculation_notes,
        "",
        "WARNINGS",
        *diagnosis.warnings,
        "",
        "ADVISORY: Educational estimate only. Verify with your utility and latest bill.",
    ]
    st.download_button(
        "Download my summary",
        data="\n".join(report).encode("utf-8"),
        file_name="karachi_roshni_guide_summary.txt",
        mime="text/plain",
        use_container_width=True,
    )

    st.markdown('<div class="bottom-actions">', unsafe_allow_html=True)
    back_col, fresh_col = st.columns(2)
    with back_col:
        if st.button("← Review answers", use_container_width=True):
            st.session_state.question_index = 0
            st.rerun()
    with fresh_col:
        if st.button("Start fresh", type="primary", use_container_width=True):
            start_fresh()
            st.session_state.question_index = 0
            for key in list(st.session_state.keys()):
                if str(key).startswith("answer_"):
                    del st.session_state[key]
            st.rerun()
    st.markdown("</div>", unsafe_allow_html=True)


# Top brand / visual identity
st.markdown(
    """
    <div class="brand-row">
      <div class="brand-mark">☀</div>
      <div><div class="brand-name">Karachi Roshni Guide</div>
      <div class="brand-subtitle">Understand your power, one step at a time.</div></div>
      <div class="brand-spacer"></div>
      <div class="brand-tag">2026 GUIDE</div>
    </div>
    """,
    unsafe_allow_html=True,
)

questions = visible_questions()
if "question_index" not in st.session_state:
    st.session_state.question_index = 0

# If an answer changes the conditional flow, keep the index within the new list.
index = min(int(st.session_state.question_index), len(questions))
if index >= len(questions):
    render_result()
else:
    question_id = questions[index]
    title, subtitle, number = QUESTION_META[question_id]
    progress = (index + 1) / len(questions)

    st.markdown(
        f"""
        <div class="progress-meta">
          <span>YOUR QUICK CHECK-IN</span>
          <span>{index + 1} OF {len(questions)}</span>
        </div>
        <div class="progress-track"><div class="progress-fill" style="width:{progress * 100:.1f}%"></div></div>
        """,
        unsafe_allow_html=True,
    )

    st.markdown(
        f"""
        <div class="question-panel" key="{question_id}">
          <div class="question-number">QUESTION {number}</div>
          <h1>{title}</h1>
          <p>{subtitle}</p>
        </div>
        """,
        unsafe_allow_html=True,
    )

    with st.container():
        st.markdown('<div class="answer-panel">', unsafe_allow_html=True)
        changes = render_question(question_id)
        st.markdown("</div>", unsafe_allow_html=True)

    st.markdown('<div class="wizard-controls">', unsafe_allow_html=True)
    previous_col, continue_col = st.columns([1, 1.5])
    with previous_col:
        if index > 0:
            if st.button("← Back", use_container_width=True):
                st.session_state.question_index = index - 1
                st.rerun()
        else:
            st.caption("No rush. Take your time.")
    with continue_col:
        if st.button("Continue →", type="primary", use_container_width=True):
            update_answers(**changes)
            # If category/provider changed, recalculate the conditional question list.
            refreshed = visible_questions()
            st.session_state.question_index = min(index + 1, len(refreshed))
            st.rerun()
    st.markdown("</div>", unsafe_allow_html=True)

    st.markdown(
        '<div class="privacy-note">🔒 Your answers stay in this app session. '
        'No account number, name or address is needed.</div>',
        unsafe_allow_html=True,
    )

render_footer()
