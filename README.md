# 🧭 FinPilot: Personal Finance Decision Support Agent

> AI Agent Hackathon 2026 — Problem Statement 2  
> Intelligent, privacy-focused decision support agent that explains your financial data, tracks obligations, analyzes goals, and detects anomalies with deterministic accuracy.

---

## 🏗️ Tech Stack

- **Language:** Python 3.11+
- **UI & Dashboard:** Streamlit + Plotly
- **Data Engine:** pandas, numpy (All calculations are deterministic; LLM never does math)
- **Database:** SQLite
- **LLM Integration:** Google GenAI SDK (Gemini) / Anthropic (via provider wrapper)
- **Testing:** pytest

---

## 📁 Project Structure

```text
finpilot/
├── app.py                      # Streamlit entry point & dashboard
├── requirements.txt            # Project dependencies
├── .env.example                # Template for environment configuration
├── .gitignore                  # Git ignore rules (secrets, venv, db)
├── README.md                   # Setup and usage guide
├── FinPilot_Project_Spec.md    # Source of truth specification
├── data/                       # Sample datasets & test data
├── src/
│   ├── schema.py               # Standard transaction schema & validation
│   ├── db.py                   # SQLite persistence helpers
│   ├── engine/                 # Deterministic calculation modules & contracts
│   │   └── __init__.py         # Typed function stubs and data shapes
│   ├── ingest.py               # File parsing & normalization (Phase 1)
│   ├── categorize.py           # Hybrid categorization (Phase 2)
│   ├── llm.py                  # LLM provider wrapper (Phase 3)
│   ├── tools.py                # Agent tool registry (Phase 3)
│   ├── agent.py                # Tool-calling loop & guardrails (Phase 3)
│   ├── insights.py             # Personalized insight generator (Phase 4)
│   └── report.py               # Monthly financial summary generator (Phase 5)
├── pages/                      # Streamlit multi-page views
└── tests/                      # Pytest suite
```

---

## 🚀 Getting Started

### 1. Clone the repository
```bash
git clone <repo-url>
cd FinPilot
```

### 2. Create and activate a virtual environment
**Windows (PowerShell):**
```powershell
python -m venv venv
.\venv\Scripts\Activate.ps1
```

**macOS / Linux:**
```bash
python3 -m venv venv
source venv/bin/activate
```

### 3. Install dependencies
```bash
pip install -r requirements.txt
```

### 4. Configure environment variables
Copy the template `.env.example` to `.env` and configure your API keys:
```bash
# Windows
copy .env.example .env

# macOS / Linux
cp .env.example .env
```

Edit `.env` with your settings:
```ini
LLM_PROVIDER=google-genai
LLM_API_KEY=your_actual_gemini_api_key
LLM_MODEL=gemini-2.5-flash
DEMO_USERNAME=admin
DEMO_PASSWORD=finpilot123
DB_PATH=finpilot.db
```

### 5. Run the Streamlit Application
```bash
streamlit run app.py
```

Open your browser at `http://localhost:8501`.

---

## 🧪 Testing

Run the test suite with pytest:
```bash
pytest
```

---

## 🔒 Security & Guardrails
- **No Financial Advice:** FinPilot explains historical facts and projections from your data. It does not provide investment or financial advice.
- **Deterministic Math:** All numbers, percentages, and totals are computed strictly in Python/pandas.
- **Zero API Key Leakage:** Keys are stored in `.env` or Streamlit secrets and never committed to version control.
