"""Deterministic, local tariff diagnostics. No financial calculations are sent to AI."""
from __future__ import annotations

import json
from dataclasses import dataclass, field
from datetime import date
from pathlib import Path
from typing import Any

CONFIG_PATH = Path(__file__).resolve().parent.parent / "data" / "ke_tariffs_2026.json"


@dataclass
class Diagnosis:
    headline: str
    severity: str
    confidence: str
    summary: str
    estimated_fixed_floor_pkr: float | None = None
    pf_penalty_risk_pct: float = 0.0
    focus_scale: str = "Moderate"
    tips: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    calculation_notes: list[str] = field(default_factory=list)
    tariff_path: str = "General guidance"
    config_version: str = "unknown"

    def to_dict(self) -> dict[str, Any]:
        return {
            "headline": self.headline,
            "severity": self.severity,
            "confidence": self.confidence,
            "summary": self.summary,
            "estimated_fixed_floor_pkr": self.estimated_fixed_floor_pkr,
            "pf_penalty_risk_pct": self.pf_penalty_risk_pct,
            "focus_scale": self.focus_scale,
            "tips": self.tips,
            "warnings": self.warnings,
            "calculation_notes": self.calculation_notes,
            "tariff_path": self.tariff_path,
            "config_version": self.config_version,
        }


def load_tariff_config(path: str | Path = CONFIG_PATH) -> dict[str, Any]:
    """Load the versioned tariff assumptions from JSON."""
    with Path(path).open("r", encoding="utf-8") as handle:
        return json.load(handle)


def _as_date(value: Any) -> date | None:
    if not value:
        return None
    if isinstance(value, date):
        return value
    try:
        return date.fromisoformat(str(value))
    except (TypeError, ValueError):
        return None


def diagnose(answers: dict[str, Any], config: dict[str, Any] | None = None) -> Diagnosis:
    """Create a transparent indicative diagnosis from quiz answers."""
    cfg = config or load_tariff_config()
    category = answers.get("category", "Home / Apartment")
    units = max(0, int(answers.get("monthly_units") or 0))
    sanctioned = max(0.0, float(answers.get("sanctioned_load_kw") or 0))
    mdi_value = answers.get("mdi_kw")
    mdi = max(0.0, float(mdi_value)) if mdi_value not in (None, "") else None
    pf_value = answers.get("power_factor")
    pf = float(pf_value) if pf_value not in (None, "") else None
    outage = max(0, int(answers.get("outage_hours") or 0))
    duty = float(cfg["electricity_duty_rate"].get(category, 0.015))
    gst = float(cfg["gst_rate"])
    tax_multiplier = (1 + duty) * (1 + gst)

    tips: list[str] = []
    warnings: list[str] = []
    notes: list[str] = []
    fixed_floor: float | None = None
    pf_risk = 0.0
    tariff_path = "General guidance"
    severity = "info"
    focus = "Moderate"

    is_ke = bool(answers.get("is_ke_consumer", True))
    if not is_ke:
        warning = (
            "Non-KE warning: this guide is configured with the supplied K-Electric "
            "assumptions. Results for other utilities such as LESCO, IESCO, MEPCO, "
            "FESCO, GEPCO, HESCO and SEPCO may be inaccurate."
        )
        warnings.append(warning)
        tips.append(warning)
        severity = "alert"
        confidence = "Low (Non-KE Warning)"
    else:
        confidence = "Indicative"

    if category == "Home / Apartment":
        is_tou = bool(answers.get("domestic_tou"))
        if is_tou:
            floor_kw = max(mdi or 0.0, sanctioned * float(cfg["domestic_tou_mdi_floor_ratio"]))
            fixed_floor = floor_kw * float(cfg["domestic_tou_fixed_pkr_per_kw"])
            tariff_path = "Domestic A-1 ToU"
            notes.append(
                f"Indicative fixed floor = max(recorded MDI, 50% of sanctioned load) "
                f"× PKR {cfg['domestic_tou_fixed_pkr_per_kw']:,.0f}/kW."
            )
            notes.append(
                f"Indicative duty and GST multiplier: {tax_multiplier:.4f} "
                f"(duty {duty:.1%}, GST {gst:.0%})."
            )
            fixed_floor *= tax_multiplier
            tips.append(
                "For a ToU connection, compare the MDI shown on your bill with "
                "half of your sanctioned load. The estimate applies the configured "
                "duty and GST assumptions."
            )
        else:
            tariff_path = "Domestic A-1 non-ToU / general"
            tips.append(
                "Check the tariff category printed on your bill. This calculator "
                "does not estimate a non-ToU fixed charge because no such rate is "
                "included in the supplied configuration."
            )

        threshold = int(cfg["protected_unit_threshold"])
        rolling = bool(answers.get("protected_rolling_history"))
        if units >= threshold - 20:
            if units >= threshold:
                warnings.append(
                    f"Your entered usage is {units} units, at or above the "
                    f"{threshold}-unit protected-slab reference. Crossing a slab "
                    "boundary can materially change the bill."
                )
            else:
                warnings.append(
                    f"Your entered usage is {units} units, close to the "
                    f"{threshold}-unit reference. Keep a buffer if you are trying "
                    "to remain below it."
                )
            if rolling:
                warnings.append(
                    "You indicated that your recent six-month history may matter. "
                    "Protected status can depend on the applicable rolling history "
                    "and eligibility rules, not just this month's units."
                )
            else:
                tips.append(
                    "If you are checking protected status, review the previous "
                    "six bills as well as this month's units; do not rely on one "
                    "month alone."
                )
        else:
            tips.append(
                "If protected status is important to your bill, keep your six-month "
                "usage history and check the eligibility wording on the bill."
            )

        solar_status = answers.get("solar_status", "No solar system")
        approval_date = _as_date(answers.get("solar_approval_date"))
        cutoff = date.fromisoformat(cfg["net_billing_cutoff_date"])
        planning = bool(answers.get("planning_solar"))
        if planning:
            tariff_path += " + Net Billing planning"
            warnings.append(
                f"For planning purposes, this guide classifies a new solar setup "
                f"on/after {cutoff.isoformat()} under the configured Net Billing "
                "cutoff. Confirm the applicable rules and approval terms with KE "
                "before committing funds."
            )
        elif solar_status in ("Net Metering", "Net Billing"):
            if solar_status == "Net Metering" and approval_date and approval_date < cutoff:
                tariff_path += " + Legacy Net Metering (date entered)"
                tips.append(
                    "Your entered approval date is before the configured cutoff. "
                    "Keep your original approval and agreement documents; the "
                    "calculator does not determine legal grandfathering."
                )
            elif approval_date and approval_date >= cutoff:
                tariff_path += " + Net Billing (date entered)"
                warnings.append(
                    "Your entered approval date is on/after the configured cutoff. "
                    "Confirm the settlement method in your current agreement."
                )
            else:
                tariff_path += " + Solar arrangement needs date check"
                warnings.append(
                    "The solar arrangement could not be classified confidently "
                    "without a verifiable approval date and agreement."
                )

    else:
        is_commercial = category == "Shop / Office (Commercial)"
        tariff_path = "A-2 Commercial" if is_commercial else "B-1 / B-2 Industrial"
        mdi_for_floor = mdi if mdi is not None else 0.0
        floor_kw = max(mdi_for_floor, sanctioned * float(cfg["ci_mdi_floor_ratio"]))
        fixed_floor = floor_kw * float(cfg["ci_mdi_rate_pkr_per_kw"]) * tax_multiplier
        notes.append(
            f"Indicative billable MDI = max(recorded MDI, 25% of sanctioned load). "
            f"Floor charge = billable MDI × PKR "
            f"{cfg['ci_mdi_rate_pkr_per_kw']:,.0f}/kW × duty/GST multiplier "
            f"{tax_multiplier:.4f}."
        )
        if mdi is None:
            warnings.append(
                "No recorded MDI was entered. The displayed floor assumes recorded "
                "MDI is zero and uses only 25% of sanctioned load; your bill may be higher."
            )
        else:
            tips.append(
                "Compare the MDI on your bill with 25% of sanctioned load. The "
                "higher value is used for this indicative floor calculation."
            )

        if pf is not None:
            threshold_pf = float(cfg["pf_threshold"])
            if pf < threshold_pf:
                shortfall_points = (threshold_pf - pf) * 100
                base_risk = shortfall_points * float(cfg["pf_penalty_rate_per_pct_below"])
                pf_risk = base_risk * tax_multiplier * 100
                warnings.append(
                    f"Entered power factor {pf:.2f} is below the configured "
                    f"{threshold_pf:.2f} reference. Indicative penalty exposure is "
                    f"{pf_risk:.2f}% of the applicable pre-tax energy-charge base "
                    "after the configured duty/GST scaling. This is not a PKR bill estimate."
                )
                tips.append(
                    "Ask a qualified electrical professional to review load patterns, "
                    "capacitor-bank condition and power-factor readings before changing "
                    "compensation equipment."
                )
            else:
                tips.append(
                    f"Your entered power factor ({pf:.2f}) meets the configured "
                    f"{threshold_pf:.2f} reference. Continue checking it under normal load."
                )
        else:
            tips.append(
                "If your bill shows a power-factor value or penalty, enter the measured "
                "value from the bill for a more useful risk indication."
            )

        tips.append(
            "For commercial and industrial sites, log outage duration and critical "
            "loads. Size backup around essential loads and safe transfer arrangements, "
            "not the whole connected load by default."
        )

    if outage >= 6:
        focus = "High"
        tips.append(
            "With frequent or long outages, prioritize a critical-load list, safe "
            "changeover, battery/inverter runtime and generator maintenance plan."
        )
        if severity != "alert":
            severity = "warning"
    elif outage >= 2:
        focus = "Moderate"
        tips.append(
            "A short outage log can reveal which circuits genuinely need backup "
            "and how much runtime is useful."
        )
    else:
        focus = "Low"
        tips.append(
            "Keep basic surge protection, safe wiring and a simple outage record "
            "in your household or site plan."
        )

    if is_ke:
        headline = "A clearer view of your electricity bill"
        summary = (
            "This is an educational estimate based on the answers and the supplied "
            "2026 configuration. Your actual bill depends on the tariff schedule, "
            "meter readings, taxes, adjustments and current utility rules."
        )
    else:
        headline = "Please treat this as a rough guide only"
        summary = (
            "The calculation uses K-Electric assumptions even though you selected "
            "another utility. Use the result only as a conversation starter and "
            "verify every tariff item with your own distribution company."
        )

    return Diagnosis(
        headline=headline,
        severity=severity,
        confidence=confidence,
        summary=summary,
        estimated_fixed_floor_pkr=round(fixed_floor, 2) if fixed_floor is not None else None,
        pf_penalty_risk_pct=round(pf_risk, 2),
        focus_scale=focus,
        tips=tips,
        warnings=warnings,
        calculation_notes=notes,
        tariff_path=tariff_path,
        config_version=str(cfg.get("version", "unknown")),
    )


# Friendly alias for callers that prefer an explicit name.
generate_diagnosis = diagnose
