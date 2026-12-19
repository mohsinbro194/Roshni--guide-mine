# Karachi Roshni Guide

A modular, free-first Streamlit application that helps electricity consumers understand their usage, selected tariff assumptions, solar arrangement questions and outage planning in plain language.

## What it does

- Responsive one-question-at-a-time wizard with animated transitions, progress indicator, Back, Continue, Review Answers and Start Fresh controls.
- Deterministic tariff diagnostics run locally in Python.
- Domestic ToU fixed-floor estimate using the configured 50% sanctioned-load MDI floor.
- Protected-slab awareness prompts around 200 units, including a six-month-history reminder.
- Commercial / industrial 25% MDI floor and indicative power-factor penalty exposure.
- Outage and backup-planning checklist.
- Optional AI-written English or Roman Urdu summary using an OpenAI-compatible API.
- Zero-cost deterministic summary when no API key is configured or the API is unavailable.
- Text-file summary download.

## Important accuracy note

The values in `data/ke_tariffs_2026.json` are the configuration assumptions supplied for this project. They are not independently certified tariff advice. The application is an educational estimator, not a K-Electric product or official bill calculator. Actual bills can include tariff components, taxes, adjustments, eligibility tests and rules not represented here. Confirm current tariff schedules and solar agreement terms with the relevant utility.

The fixed-floor estimates apply the configured duty and GST as a simple indicative multiplier. The PF result is expressed as percentage exposure against the applicable pre-tax energy-charge base because this project configuration does not include energy rates or a complete bill. It is not a PKR penalty estimate.

## Free setup

Python and Streamlit are free. The app works without any AI API key. For optional AI summaries, you can use an OpenAI-compatible provider; provider free-tier availability and limits can change. Do not put API keys in source code or commit `.env`.

### 1. Create and activate a virtual environment

**Windows PowerShell**
```powershell
python -m venv .venv
.venv\\Scripts\\Activate.ps1
```

**macOS / Linux**
```bash
python3 -m venv .venv
source .venv/bin/activate
```

### 2. Install dependencies
```bash
pip install -r requirements.txt
```

### 3. Configure optional AI

The app does not require AI. For local fallback-only mode, skip this step.

Copy `.env.example` to `.env` and add your provider settings:

```env
OPENAI_API_KEY=your_key_here
OPENAI_BASE_URL=https://api.openai.com/v1
AI_MODEL=gpt-4o-mini
```

For an OpenAI-compatible Groq endpoint, use the base URL and a currently available model from your Groq account:

```env
OPENAI_API_KEY=your_groq_key_here
OPENAI_BASE_URL=https://api.groq.com/openai/v1
AI_MODEL=llama-3.1-8b-instant
```

Provider model names and free-tier limits may change. The AI coach receives only an allowlist of quiz fields and the locally generated diagnosis. Do not add names, account numbers, addresses, phone numbers or bill images to the AI request.

### 4. Run
```bash
streamlit run app.py
```

Open the local URL printed by Streamlit, usually `http://localhost:8501`.

## Project structure

```text
karachi_roshni_guide/
├── app.py
├── requirements.txt
├── .env.example
├── .gitignore
├── README.md
├── data/
│   └── ke_tariffs_2026.json
├── core/
│   ├── __init__.py
│   ├── quiz_engine.py
│   ├── ke_diagnostics.py
│   └── ai_coach.py
└── ui/
    ├── __init__.py
    └── theme.py
```

## Configuration

Edit `data/ke_tariffs_2026.json` only after checking the applicable official tariff notification. The `version` and `as_of_date` fields help keep assumptions traceable. The app loads the JSON locally each run.

## Suggested checks before publishing

1. Run through each category and both utility selections.
2. Test with and without optional MDI / PF values.
3. Check the domestic 180, 200 and 220 unit scenarios and the six-month-history prompt.
4. Confirm solar approval-date handling before and after the configured cutoff.
5. Test with no API key and with an invalid API key; both should produce the local fallback.
6. Have a qualified electricity-tariff professional review the formulas and wording before public deployment.
