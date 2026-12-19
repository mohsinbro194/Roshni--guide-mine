from __future__ import annotations

import json
from dataclasses import dataclass, field
from datetime import date
from pathlib import Path
from typing import Any, Dict, List, Optional

CONFIG_PATH = Path(__file__).resolve().parent / "tariff_config.json"


@dataclass
class DiagnosticResult:
    config_version: str
    tariff_path: str
    billing_regime: str
    confidence: str
    headline: str
    summary: str
    recommended_solar_kwp: float
    recommended_battery_kwh: float
    estimated_fixed_floor_pkr: Optional[float]
    pf_penalty_risk_pct: float
    focus_scale: str
    warnings: List[str] = field(default_factory=list)
    tips: List[str] = field(default_factory=list)
    calculation_notes: List[str] = field(default_factory=list)
    net_billing_balance_pkr: Optional[float] = None


def load_tariff_config(path: Path = CONFIG_PATH) -> Dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))


def _parse_iso_date(value: Any) -> Optional[date]:
    if not isinstance(value, str) or not value.strip():
        return None
    try:
        return date.fromisoformat(value.strip())
    except ValueError:
        return None


def diagnose(answers: Dict[str, Any], config: Dict[str, Any]) -> DiagnosticResult:
    cutoff = _parse_iso_date(config.get("policy_cutoff_date", "2026-02-09")) or date(2026, 2, 9)
    approval_date = _parse_iso_date(answers.get("solar_approval_date"))
    category = answers.get("category", "Home / Apartment")
    solar_status = answers.get("solar_status", "No solar system")
    planning_solar = bool(answers.get("planning_solar", False))
    expanding = str(answers.get("expanding_existing_solar", "No")).lower() == "yes"
    phase = answers.get("connection_phase", "Single-phase")
    is_three_phase = "three-phase" in str(phase).lower()

    monthly_units = max(0.0, float(answers.get("monthly_units", 0.0)))
    sanctioned_load = max(0.0, float(answers.get("sanctioned_load_kw", 0.0)))
    outage_hours = max(0.0, float(answers.get("outage_hours", 0.0)))
    daytime_share_pct = min(90.0, max(10.0, float(answers.get("daytime_share_pct", 50.0))))

    solar_cfg = config["solar_sizing"]
    batt_cfg = config["battery_sizing"]
    rates = config["rates_pkr_per_kwh"]
    fixed_map = config["fixed_floor_pkr_per_kw"]
    pf_cfg = config["power_factor"]

    days = float(solar_cfg["days_per_month"])
    psh = float(solar_cfg["peak_sun_hours"])
    pr = float(solar_cfg["performance_ratio"])
    daily_kwh = monthly_units / days
    daily_day_kwh = daily_kwh * (daytime_share_pct / 100.0)
    daily_night_kwh = daily_kwh - daily_day_kwh

    recommended_solar_kwp = round(daily_day_kwh / max(0.1, psh * pr), 2)
    ref_outage = float(batt_cfg["reference_outage_hours"])
    dod = float(batt_cfg["lifepo4_dod"])
    inv_eff = float(batt_cfg["inverter_efficiency"])
    recommended_battery_kwh = round(
        (daily_night_kwh * (outage_hours / max(1.0, ref_outage))) / max(0.1, dod * inv_eff),
        2,
    )

    # 1. Regime classification (2026 NEPRA cutoff)
    has_existing_solar = solar_status in ("Net Metering", "Net Billing")
    if (
        solar_status == "Net Metering"
        and not expanding
        and approval_date is not None
        and approval_date < cutoff
    ):
        billing_regime = "LEGACY_NET_METERING"
        tariff_path = f"{category} · Legacy Net Metering (pre-{cutoff.isoformat()})"
    else:
        billing_regime = "NET_BILLING_2026"
        term_yrs = int(config.get("net_billing_agreement_years", 5))
        tariff_path = f"{category} · Net Billing 2026 ({term_yrs}-yr term)"

    warnings: List[str] = []
    tips: List[str] = []
    notes: List[str] = [
        f"Daily usage: {monthly_units:.0f} / {days:.0f} = {daily_kwh:.2f} kWh/day "
        f"(Day: {daily_day_kwh:.2f} kWh, Night: {daily_night_kwh:.2f} kWh).",
        f"Solar sizing: {daily_day_kwh:.2f} / ({psh:.1f} PSH x {pr:.2f} PR) = {recommended_solar_kwp:.2f} kWp.",
        f"Battery sizing: ({daily_night_kwh:.2f} x {outage_hours:.0f}/{ref_outage:.0f}) / "
        f"({dod:.2f} DoD x {inv_eff:.2f} eff) = {recommended_battery_kwh:.2f} kWh.",
    ]

    # Phase & capacity eligibility warnings
    if (has_existing_solar or planning_solar) and not is_three_phase:
        warnings.append(
            "Three-phase connection required: single-phase connections generally do not qualify "
            "for net metering or net billing grid export."
        )

    min_kw = float(config.get("min_system_kw", 1.0))
    max_kw = float(config.get("max_system_kw", 1000.0))
    concurrence_kw = float(config.get("nepra_concurrence_threshold_kw", 25.0))

    if recommended_solar_kwp > max_kw:
        warnings.append(
            f"Estimated array ({recommended_solar_kwp:.1f} kWp) exceeds the {max_kw:.0f} kW prosumer cap."
        )
    if sanctioned_load > 0 and recommended_solar_kwp > sanctioned_load:
        warnings.append(
            f"Oversizing warning: estimated {recommended_solar_kwp:.1f} kWp is above your "
            f"{sanctioned_load:.1f} kW sanctioned load. Shift load to daytime or add hybrid battery storage."
        )
    if recommended_solar_kwp > concurrence_kw:
        tips.append(
            f"Above {concurrence_kw:.0f} kW: plan for NEPRA concurrence. At or below {concurrence_kw:.0f} kW, "
            "check DISCO-level processing."
        )
    elif planning_solar or has_existing_solar:
        tips.append(
            f"At or below {concurrence_kw:.0f} kW: verify DISCO-level approval steps before buying hardware."
        )

    # 2. Separate import vs. export math
    retail_key = {
        "Home / Apartment": "retail_import_domestic",
        "Shop / Office (Commercial)": "retail_import_commercial",
        "Factory / Warehouse (Industrial)": "retail_import_industrial",
    }.get(category, "retail_import_domestic")
    retail_rate = float(rates[retail_key])

    import_units = answers.get("import_units")
    export_units = answers.get("export_units")
    net_billing_balance_pkr: Optional[float] = None

    if import_units is not None and export_units is not None:
        imp = max(0.0, float(import_units))
        exp = max(0.0, float(export_units))
        if billing_regime == "LEGACY_NET_METERING":
            credit_rate = float(rates["legacy_net_metering_credit"])
            net_units = imp - exp
            net_billing_balance_pkr = round(net_units * retail_rate if net_units >= 0 else net_units * credit_rate, 0)
            notes.append(
                f"Legacy Net Metering check: {imp:.0f} import vs {exp:.0f} export "
                f"(ref credit {credit_rate:.2f} PKR/kWh)."
            )
        else:
            buyback_rate = float(rates["net_billing_export_buyback"])
            import_cost = imp * retail_rate
            export_credit = exp * buyback_rate
            net_billing_balance_pkr = round(import_cost - export_credit, 0)
            notes.append(
                f"Net Billing 2026 (no 1:1 offset): import {imp:.0f} x {retail_rate:.2f} = PKR {import_cost:,.0f} "
                f"minus export {exp:.0f} x {buyback_rate:.2f} = PKR {export_credit:,.0f}."
            )

    # Domestic ToU & protected history reminders
    tou_state = answers.get("domestic_tou", "unknown")
    if category == "Home / Apartment":
        if tou_state == "unknown":
            warnings.append("ToU status is unsure—check your bill before assuming flat slab rates.")
        if answers.get("protected_rolling_history"):
            tips.append("Protected-slab eligibility depends on 6-month rolling usage, not just one low month.")

    # 3. Commercial / Industrial demand & PF
    pf_penalty_risk_pct = 0.0
    demand_kw = sanctioned_load
    if category != "Home / Apartment":
        mdi = answers.get("mdi_kw")
        floor_demand_kw = 0.5 * sanctioned_load
        if mdi is not None:
            mdi_val = max(0.0, float(mdi))
            demand_kw = max(mdi_val, floor_demand_kw)
            notes.append(
                f"Billed demand basis: max(MDI {mdi_val:.1f} kW, 50% sanctioned {floor_demand_kw:.1f} kW) = {demand_kw:.1f} kW."
            )
        pf = answers.get("power_factor")
        threshold = float(pf_cfg["threshold"])
        if pf is not None and float(pf) < threshold:
            deficit_steps = (threshold - float(pf)) / 0.01
            pf_penalty_risk_pct = round(deficit_steps * float(pf_cfg["penalty_slope_pct_per_0_01"]), 2)
            warnings.append(
                f"Power factor ({float(pf):.2f}) is below {threshold:.2f}—inspect capacitor banks to avoid penalties."
            )

    fixed_rate = float(fixed_map.get(category, 200.0))
    estimated_fixed_floor_pkr = round(demand_kw * fixed_rate, 0) if demand_kw > 0 else None

    if billing_regime == "NET_BILLING_2026" and daytime_share_pct < 40:
        warnings.append(
            "Low daytime usage under Net Billing 2026 means excess midday export earns much less than retail power."
        )

    tips.append("Run heavy loads (AC, pump, laundry) during daylight hours to maximize self-consumption.")

    confidence = "Indicative" if (tou_state == "unknown" or import_units is None) else "Moderate"
    focus_scale = "High" if warnings else "Balanced"
    headline = (
        f"Size around {recommended_solar_kwp:.1f} kWp solar for daytime self-use"
        if billing_regime == "NET_BILLING_2026"
        else "Keep legacy net-metering credits intact unless expanding"
    )
    summary = (
        f"Under {tariff_path}, self-consuming daytime power protects you far more than exporting surplus."
    )

    return DiagnosticResult(
        config_version=str(config.get("config_version", "2026.2")),
        tariff_path=tariff_path,
        billing_regime=billing_regime,
        confidence=confidence,
        headline=headline,
        summary=summary,
        recommended_solar_kwp=recommended_solar_kwp,
        recommended_battery_kwh=recommended_battery_kwh,
        estimated_fixed_floor_pkr=estimated_fixed_floor_pkr,
        pf_penalty_risk_pct=pf_penalty_risk_pct,
        focus_scale=focus_scale,
        warnings=warnings,
        tips=tips,
        calculation_notes=notes,
        net_billing_balance_pkr=net_billing_balance_pkr,
    )
