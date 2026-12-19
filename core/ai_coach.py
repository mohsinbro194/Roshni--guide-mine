"""Optional AI-written summaries with a deterministic zero-cost fallback."""
from __future__ import annotations

import os
import re
from typing import Any

from core.ke_diagnostics import Diagnosis


def _safe_answers(answers: dict[str, Any]) -> dict[str, Any]:
    """Allowlist only non-identifying quiz fields; never send names, addresses or bill images."""
    allowed = {
        "is_ke_consumer", "category", "language", "domestic_tou",
        "protected_rolling_history", "solar_status", "solar_approval_date",
        "planning_solar", "monthly_units", "sanctioned_load_kw",
        "outage_hours", "mdi_kw", "power_factor",
    }
    safe = {key: answers.get(key) for key in allowed if key in answers}
    # Avoid accidentally passing free text or unexpected object types.
    return {
        key: value for key, value in safe.items()
        if value is None or isinstance(value, (str, int, float, bool))
    }


def _fallback_brief(answers: dict[str, Any], diagnosis: Diagnosis) -> str:
    """Produce a useful local summary without an API key or network request."""
    language = answers.get("language", "English")
    tips = diagnosis.tips[:4]
    warnings = diagnosis.warnings[:3]
    if language == "Roman Urdu":
        lines = [
            "Aap ke jawab ke mutabiq yeh ek andazati guide hai, final bill calculation nahin.",
            diagnosis.headline,
            diagnosis.summary,
            "Aap ke liye aglay qadam:",
        ]
        lines.extend([f"- {tip}" for tip in tips])
        if warnings:
            lines.append("Zaroori ehtiyaat:")
            lines.extend([f"- {warning}" for warning in warnings])
        lines.append("Apne latest bill aur utility ki official tariff information se zaroor tasdeeq karein.")
        return "\n".join(lines)

    lines = [
        "Here is your gentle, practical summary.",
        diagnosis.headline,
        diagnosis.summary,
        "A few useful next steps:",
    ]
    lines.extend([f"- {tip}" for tip in tips])
    if warnings:
        lines.append("A few things to keep in mind:")
        lines.extend([f"- {warning}" for warning in warnings])
    lines.append("Please verify the details against your latest bill and your utility's official tariff information.")
    return "\n".join(lines)


def generate_gentle_brief(answers: dict[str, Any], diagnosis: Diagnosis) -> str:
    """Use an OpenAI-compatible chat endpoint if configured; otherwise work offline."""
    api_key = os.getenv("OPENAI_API_KEY", "").strip()
    if not api_key:
        return _fallback_brief(answers, diagnosis)

    try:
        from openai import OpenAI

        base_url = os.getenv("OPENAI_BASE_URL", "https://api.openai.com/v1").strip()
        model = os.getenv("AI_MODEL", "gpt-4o-mini").strip()
        client = OpenAI(api_key=api_key, base_url=base_url)
        language = answers.get("language", "English")
        safe_answers = _safe_answers(answers)
        # The diagnosis is deterministic local output. AI may explain it, never recalculate it.
        payload = {
            "answers": safe_answers,
            "diagnosis": diagnosis.to_dict(),
        }
        response = client.chat.completions.create(
            model=model,
            temperature=0.35,
            messages=[
                {
                    "role": "system",
                    "content": (
                        "You are Karachi Roshni Guide, a calm, gentle electricity-bill "
                        "educator. Use plain language, short paragraphs and practical "
                        "checklist items. Do not invent tariff rates, calculate money, "
                        "change any diagnosis value, or claim this is an official bill. "
                        "Explain only the supplied deterministic diagnosis. "
                        f"Write in {language}. If Roman Urdu, use conversational Roman Urdu."
                    ),
                },
                {
                    "role": "user",
                    "content": (
                        "Create a concise, reassuring explanation and practical checklist "
                        "from this non-identifying quiz data. Do not ask for personal details.\n"
                        f"{payload}"
                    ),
                },
            ],
        )
        content = response.choices[0].message.content
        if not content or not content.strip():
            return _fallback_brief(answers, diagnosis)
        return content.strip()
    except Exception:
        # The app remains fully usable when the optional API is unavailable.
        return _fallback_brief(answers, diagnosis)
