"""Plain-language English and Roman Urdu summary generator for Karachi Roshni Guide."""
from __future__ import annotations

from typing import Any, Dict


def _fmt_pkr(value: float | None) -> str:
    if value is None:
        return "not estimated"
    return f"PKR {value:,.0f}"


def generate_gentle_brief(answers: Dict[str, Any], diagnosis: Any) -> str:
    """Build a short, plain-language brief explaining the 2026 regime and next steps."""
    language = str(answers.get("language", "English")).strip().lower()
    is_roman_urdu = language == "roman urdu"

    category = answers.get("category", "Home / Apartment")
    regime = getattr(diagnosis, "billing_regime", "NET_BILLING_2026")
    solar_kwp = float(getattr(diagnosis, "recommended_solar_kwp", 0.0))
    batt_kwh = float(getattr(diagnosis, "recommended_battery_kwh", 0.0))
    fixed_floor = getattr(diagnosis, "estimated_fixed_floor_pkr", None)
    balance_pkr = getattr(diagnosis, "net_billing_balance_pkr", None)
    pf_risk = float(getattr(diagnosis, "pf_penalty_risk_pct", 0.0))
    warnings = list(getattr(diagnosis, "warnings", []))

    if is_roman_urdu:
        lines = [
            f"Assalam-o-Alaikum! Yeh aap ki {category} connection ke liye aasan Roshni Guide summary hai.",
            "",
        ]
        if regime == "LEGACY_NET_METERING":
            lines += [
                "Aap ka setup **Legacy Net Metering** (9 Feb 2026 se pehle ki approval) mein aata hai.",
                "Matlab: purani agreement ki muddat khatam hone tak aapko export units par behtar credit mil sakta hai—lekin agar aap system expand karenge ya naye panels lagayenge, to naye Net Billing rules lag sakte hain.",
            ]
        else:
            lines += [
                "Aap ka setup **NEPRA 2026 Net Billing** ke tehat aata hai (5-saala agreement).",
                "Aasan lafzon mein: ab 1-to-1 unit offset nahi hota. Din mein jo bijli aap khud istemal karte hain woh poora mehenga bill bachati hai, jabke extra export ki hui bijli ko kam buyback rate par credit kiya jata hai.",
            ]

        lines += [
            "",
            f"• **Andazan Solar Size:** {solar_kwp:.1f} kWp (din ke istemal ke mutabiq).",
            f"• **Andazan Battery Backup:** {batt_kwh:.1f} kWh (raat aur load-shedding ke liye).",
            f"• **Fixed Charges ka Andaza:** {_fmt_pkr(fixed_floor)}.",
        ]

        if balance_pkr is not None:
            lines.append(f"• **Import/Export Balance (Andaza):** PKR {balance_pkr:,.0f}.")
        if category != "Home / Apartment" and pf_risk > 0:
            lines.append(f"• **Power Factor Penalty Risk:** {pf_risk:.2f}% (capacitor bank check karwayein).")

        if warnings:
            lines += ["", f"**Dhyan dene wali baat:** {warnings[0]}"]

        lines += [
            "",
            "**Aglay qadam:** Heavy loads (AC, motor, washing) din ke waqt chalayein, aur faisle se pehle apna latest bill aur NEPRA/DISCO notification zaroor verify karein.",
        ]
        return "\n".join(lines)

    # Default: English
    lines = [
        f"Here is your simple Roshni Guide summary for your {category} connection.",
        "",
    ]
    if regime == "LEGACY_NET_METERING":
        lines += [
            "Your setup falls under **Legacy Net Metering** (pre-9 February 2026 approval, without expansion).",
            "In plain words: your existing agreement retains better export credits until it expires. Adding panels or expanding capacity may move your connection onto the 2026 Net Billing rules.",
        ]
    else:
        lines += [
            "Your setup falls under **NEPRA 2026 Net Billing** (5-year agreement term).",
            "In plain words: units are no longer offset 1-for-1. Power you use directly during the day saves the full retail rate, while surplus power exported to the grid earns a much lower buyback rate.",
        ]

    lines += [
        "",
        f"• **Recommended Solar Size:** {solar_kwp:.1f} kWp (sized around daytime self-use).",
        f"• **Estimated Battery Backup:** {batt_kwh:.1f} kWh (for night usage and outages).",
        f"• **Estimated Fixed Floor:** {_fmt_pkr(fixed_floor)}.",
    ]

    if balance_pkr is not None:
        lines.append(f"• **Indicative Import/Export Balance:** PKR {balance_pkr:,.0f}.")
    if category != "Home / Apartment" and pf_risk > 0:
        lines.append(f"• **Power Factor Penalty Risk:** {pf_risk:.2f}% (inspect capacitor banks).")

    if warnings:
        lines += ["", f"**Key thing to watch:** {warnings[0]}"]

    lines += [
        "",
        "**Simple next step:** Shift heavy daytime loads (AC, pumps, laundry) into sunlight hours, and always verify final rates against your latest utility bill and active NEPRA notification.",
    ]
    return "\n".join(lines)
