"""Karachi Roshni Guide — one-question-at-a-time responsive Streamlit experience."""
from __future__ import annotations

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


def visible_questions() -> list[str]:
    items = ["ke", "category", "connection_phase", "language"]
    if A.get("category") == "Home / Apartment":
        items += ["domestic_tou", "protected_history"]
    items += ["solar_status"]
    if A.get("solar_status") in ("Net Metering", "Net Billing"):
        items += ["expanding_existing_solar", "approval_date", "import_export_units"]
    items += ["planning_solar", "monthly_units", "daytime_share"]
    if A.get("category") != "Home / Apartment" or A.get("domestic_tou") == "yes":
        items += ["tou_units"]
    items += ["sanctioned_load", "outage"]
    if A.get("category") != "Home / Apartment":
        items += ["mdi", "power_factor"]
    return items


QUESTION_META = {
    "ke": ("Let's start with your electricity provider", "This helps us decide how cautiously to interpret the result.", "01"),
    "category": ("What kind of connection do you have?", "Choose the option that best matches the tariff category on your bill.", "02"),
    "connection_phase": ("Is your connection single-phase or three-phase?", "Three-phase power is generally required for net billing or net metering.", "03"),
    "language": ("Which language feels more comfortable?", "Your gentle summary will use this language.", "04"),
    "domestic_tou": ("Is your home connection on Time of Use (ToU)?", "Check your bill or choose 'I'm not sure' so we flag uncertainty.", "05"),
    "protected_history": ("Would you like to check protected-slab history?", "Six months of usage matters—not only this month's units.", "06"),
    "solar_status": ("Do you currently have a solar connection?", "Choose the arrangement shown in your approval or agreement documents.", "07"),
    "expanding_existing_solar": ("Are you expanding an existing solar system?", "Adding panels or capacity can affect legacy net-metering protection.", "08"),
    "approval_date": ("When was your solar approval or agreement issued?", "Used to check the 9 February 2026 NEPRA policy cutoff.", "09"),
    "import_export_units": ("Optional: recent import and export units", "Enter meter readings if available, or leave them skipped.", "10"),
    "planning_solar": ("Are you planning a solar installation or new approval?", "We can flag DISCO vs. NEPRA concurrence and sizing limits.", "11"),
    "monthly_units": ("How many electricity units do you use each month?", "Enter an approximate monthly kWh figure from your latest bill.", "12"),
    "daytime_share": ("Roughly what share of your power is used in daytime?", "Higher daytime self-use protects you under 2026 net billing.", "13"),
    "tou_units": ("Optional: peak and off-peak units", "Skip if you do not have ToU readings on your bill.", "14"),
    "sanctioned_load": ("What is your sanctioned load?", "You can find this in the connection details on your bill.", "15"),
    "outage": ("How long can outages last on a difficult day?", "Helps estimate hybrid battery backup capacity.", "16"),
    "mdi": ("Do you know your recorded MDI?", "Maximum Demand Indicator (MDI) is printed on commercial/industrial bills.", "17"),
    "power_factor": ("Do you know your power factor?", "Use the value printed on your bill if available. Otherwise, skip it.", "18"),
}


def render_question(question_id: str):
    if question_id == "ke":
        current = "Yes, K-Electric" if A.get("is_ke_consumer", True) else "No, another utility"
        choice = st.radio(
            "Provider",
            ["Yes, K-Electric", "No, another utility"],
            index=["Yes, K-Electric", "No, another utility"].index(current),
            label_visibility="collapsed",
            key="answer_ke",
        )
        if choice == "No, another utility":
            st.warning("Configured with K-Electric assumptions; DISCO bills may differ.")
        return {"is_ke_consumer": choice == "Yes, K-Electric"}

    if question_id == "category":
        options = ["Home / Apartment", "Shop / Office (Commercial)", "Factory / Warehouse (Industrial)"]
        choice = st.radio(
            "Category",
            options,
            index=options.index(A.get("category", options[0])),
            label_visibility="collapsed",
            key="answer_category",
        )
        return {"category": choice}

    if question_id == "connection_phase":
        options = ["Single-phase", "Three-phase (400V / 11kV)"]
        old = A.get("connection_phase", options[0])
        choice = st.radio(
            "Phase",
            options,
            index=options.index(old) if old in options else 0,
            label_visibility="collapsed",
            key="answer_phase",
        )
        return {"connection_phase": choice}

    if question_id == "language":
        choice = st.segmented_control(
            "Language",
            options=["English", "Roman Urdu"],
            default=A.get("language", "English"),
            label_visibility="collapsed",
            key="answer_language",
            width="stretch",
        )
        return {"language": choice or "English"}

    if question_id == "domestic_tou":
        mapping = {"yes": 0, "no": 1, "unknown": 2}
        current_idx = mapping.get(str(A.get("domestic_tou", "unknown")), 2)
        choice = st.radio(
            "ToU",
            ["Yes", "No", "I'm not sure"],
            index=current_idx,
            label_visibility="collapsed",
            key="answer_tou",
        )
        value = {"Yes": "yes", "No": "no", "I'm not sure": "unknown"}[choice]
        return {"domestic_tou": value}

    if question_id == "protected_history":
        choice = st.radio(
            "History",
            ["Yes, check my recent history", "No, just this month's usage"],
            index=0 if A.get("protected_rolling_history") else 1,
            label_visibility="collapsed",
            key="answer_history",
        )
        return {"protected_rolling_history": choice.startswith("Yes")}

    if question_id == "solar_status":
        options = ["No solar system", "Net Metering", "Net Billing", "I'm not sure"]
        old = A.get("solar_status", "No solar system")
        choice = st.radio(
            "Solar status",
            options,
            index=options.index(old) if old in options else 0,
            label_visibility="collapsed",
            key="answer_solar",
        )
        return {"solar_status": choice if choice != "I'm not sure" else "No solar system"}

    if question_id == "expanding_existing_solar":
        choice = st.radio(
            "Expanding",
            ["No", "Yes"],
            index=1 if A.get("expanding_existing_solar") == "Yes" else 0,
            label_visibility="collapsed",
            key="answer_expanding",
        )
        return {"expanding_existing_solar": choice}

    if question_id == "approval_date":
        existing = A.get("solar_approval_date")
        try:
            existing_date = date.fromisoformat(existing) if isinstance(existing, str) else date(2025, 1, 1)
        except ValueError:
            existing_date = date(2025, 1, 1)
        chosen = st.date_input(
            "Approval date",
            value=existing_date,
            min_value=date(2000, 1, 1),
            max_value=date.today(),
            label_visibility="collapsed",
            key="answer_approval_date",
        )
        return {"solar_approval_date": chosen.isoformat()}

    if question_id == "import_export_units":
        known = st.radio(
            "Meter readings",
            ["I don't know", "I know them"],
            index=1 if A.get("import_units") is not None else 0,
            label_visibility="collapsed",
            key="answer_ie_known",
        )
        if known == "I don't know":
            return {"import_units": None, "export_units": None}
        imp = st.number_input("Import units (kWh)", min_value=0.0, value=float(A.get("import_units") or 0.0), key="answer_imp")
        exp = st.number_input("Export units (kWh)", min_value=0.0, value=float(A.get("export_units") or 0.0), key="answer_exp")
        return {"import_units": float(imp), "export_units": float(exp)}

    if question_id == "planning_solar":
        choice = st.radio(
            "Planning",
            ["Yes", "No"],
            index=0 if A.get("planning_solar") else 1,
            label_visibility="collapsed",
            key="answer_planning",
        )
        return {"planning_solar": choice == "Yes"}

    if question_id == "monthly_units":
        value = st.number_input(
            "Monthly units (kWh)",
            min_value=0,
            max_value=100000,
            value=int(A.get("monthly_units", 250)),
            step=10,
            label_visibility="collapsed",
            key="answer_units",
        )
        return {"monthly_units": int(value)}

    if question_id == "daytime_share":
        pct = st.slider(
            "Daytime share (%)",
            min_value=10,
            max_value=90,
            value=int(A.get("daytime_share_pct", CONFIG["solar_sizing"]["default_daytime_share_pct"])),
            step=5,
            label_visibility="collapsed",
            key="answer_daytime_share",
        )
        st.markdown(f'<div class="range-value">{pct} <span>% daytime</span></div>', unsafe_allow_html=True)
        return {"daytime_share_pct": int(pct)}

    if question_id == "tou_units":
        known = st.radio(
            "ToU split",
            ["I don't know", "I know them"],
            index=1 if A.get("peak_units") is not None else 0,
            label_visibility="collapsed",
            key="answer_tou_known",
        )
        if known == "I don't know":
            return {"peak_units": None, "off_peak_units": None}
        peak = st.number_input("Peak units (kWh)", min_value=0.0, value=float(A.get("peak_units") or 0.0), key="answer_peak")
        off_peak = st.number_input("Off-peak units (kWh)", min_value=0.0, value=float(A.get("off_peak_units") or 0.0), key="answer_offpeak")
        return {"peak_units": float(peak), "off_peak_units": float(off_peak)}

    if question_id == "sanctioned_load":
        value = st.number_input(
            "Sanctioned load (kW)",
            min_value=0.0,
            max_value=10000.0,
            value=float(A.get("sanctioned_load_kw", 5.0)),
            step=0.5,
            label_visibility="collapsed",
            key="answer_load",
        )
        return {"sanctioned_load_kw": float(value)}

    if question_id == "outage":
        value = st.slider(
            "Outage duration",
            min_value=0,
            max_value=12,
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
            "MDI",
            ["I don't know", "I know it"],
            index=0 if A.get("mdi_kw") is None else 1,
            label_visibility="collapsed",
            key="answer_mdi_known",
        )
        if known == "I don't know":
            return {"mdi_kw": None}
        value = st.number_input("Recorded MDI (kW)", min_value=0.0, max_value=10000.0, value=float(A.get("mdi_kw") or 0.0), step=0.5, key="answer_mdi_value")
        return {"mdi_kw": float(value)}

    if question_id == "power_factor":
        known = st.radio(
            "Power factor",
            ["I don't know", "I know it"],
            index=0 if A.get("power_factor") is None else 1,
            label_visibility="collapsed",
            key="answer_pf_known",
        )
        if known == "I don't know":
            return {"power_factor": None}
        value = st.number_input(
            "Power factor",
            min_value=0.0,
            max_value=1.0,
            value=float(A.get("power_factor") if A.get("power_factor") is not None else 0.95),
            step=0.01,
            format="%.2f",
            key="answer_pf_value",
        )
        return {"power_factor": float(value)}

    return {}


def render_result():
    diagnosis = diagnose(A, CONFIG)
    brief = generate_gentle_brief(A, diagnosis)

    st.markdown('<div class="result-kicker">YOUR PERSONAL ROSHNI GUIDE</div>', unsafe_allow_html=True)
    if not A.get("is_ke_consumer", True):
        st.warning("Non-KE warning: results use K-Electric planning assumptions.")

    st.markdown(
        f'<div class="roshni-card result-card"><span class="roshni-badge">{diagnosis.confidence}</span>'
        f'<h2>{diagnosis.headline}</h2><p class="roshni-muted">{diagnosis.summary}</p>'
        f'<p><b>Guide path:</b> {diagnosis.tariff_path}</p></div>',
        unsafe_allow_html=True,
    )

    c1, c2, c3, c4 = st.columns(4)
    floor = f"PKR {diagnosis.estimated_fixed_floor_pkr:,.0f}" if diagnosis.estimated_fixed_floor_pkr is not None else "N/A"
    c1.metric("Billing Regime", diagnosis.billing_regime)
    c2.metric("Recommended Solar", f"{diagnosis.recommended_solar_kwp:.1f} kWp")
    c3.metric("Est. Battery", f"{diagnosis.recommended_battery_kwh:.1f} kWh")
    c4.metric("Est. Fixed Floor", floor)

    if A["category"] != "Home / Apartment":
        st.metric("PF Penalty Risk", f"{diagnosis.pf_penalty_risk_pct:.2f}%")

    if diagnosis.warnings:
        st.markdown("#### A few things to check")
        for warning in diagnosis.warnings:
            st.warning(warning)

    st.markdown("#### Your gentle expert checklist")
    for tip in diagnosis.tips:
        st.markdown(f"- {tip}")

    with st.expander("How your estimate was calculated"):
        for note in diagnosis.calculation_notes:
            st.write(f"- {note}")
        if diagnosis.net_billing_balance_pkr is not None:
            st.write(f"- Indicative import/export balance: PKR {diagnosis.net_billing_balance_pkr:,.0f}")
        st.caption(
            f"Config {diagnosis.config_version} · cutoff {CONFIG['policy_cutoff_date']} · "
            "Verify rates against your latest NEPRA notification and utility bill."
        )

    st.markdown("#### A simple summary")
    st.markdown(f'<div class="roshni-card summary-card">{brief.replace(chr(10), "<br>")}</div>', unsafe_allow_html=True)

    col_back, col_fresh = st.columns(2)
    with col_back:
        if st.button("← Review answers", use_container_width=True):
            st.session_state.question_index = 0
            st.rerun()
    with col_fresh:
        if st.button("Start fresh", type="primary", use_container_width=True):
            start_fresh()
            st.session_state.question_index = 0
            for key in list(st.session_state.keys()):
                if str(key).startswith("answer_"):
                    del st.session_state[key]
            st.rerun()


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

index = min(int(st.session_state.question_index), len(questions))
if index >= len(questions):
    render_result()
else:
    question_id = questions[index]
    title, subtitle, number = QUESTION_META[question_id]
    progress = (index + 1) / len(questions)

    st.markdown(
        f'<div class="progress-meta"><span>YOUR QUICK CHECK-IN</span><span>{index + 1} OF {len(questions)}</span></div>'
        f'<div class="progress-track"><div class="progress-fill" style="width:{progress * 100:.1f}%"></div></div>',
        unsafe_allow_html=True,
    )
    st.markdown(
        f'<div class="question-panel"><div class="question-number">QUESTION {number}</div><h1>{title}</h1><p>{subtitle}</p></div>',
        unsafe_allow_html=True,
    )

    with st.container():
        st.markdown('<div class="answer-panel">', unsafe_allow_html=True)
        changes = render_question(question_id)
        st.markdown("</div>", unsafe_allow_html=True)

    previous_col, continue_col = st.columns([1, 1.5])
    with previous_col:
        if index > 0 and st.button("← Back", use_container_width=True):
            st.session_state.question_index = index - 1
            st.rerun()
    with continue_col:
        if st.button("Continue →", type="primary", use_container_width=True):
            update_answers(**changes)
            refreshed = visible_questions()
            st.session_state.question_index = min(index + 1, len(refreshed))
            st.rerun()

render_footer()
