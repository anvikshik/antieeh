# AntiEEH — Anti-Exploitation Evaluation Harness

An independent, leak-free evaluation harness for trading and portfolio agents. Instead of reporting a single P&L or Sharpe number, `antieeh` tests agents across 3 synthetic markets (**Null**, **Gen A**, **Gen B**) and produces a 4-metric diagnostic card (**Null-Test Sharpe**, **In-Gen Alpha**, **Transfer Gap**, and **Mandate Compliance Rate**) with failure-mode tags.

## Quick Start

```powershell
# 1. Install in editable mode
pip install -e ".[dev]" --no-build-isolation

# 2. Run the test suite
python -m pytest tests -v

# 3. Run a CLI evaluation
python -m antieeh.api.cli --agent momentum --seeds 5 --days 30
```

## Ways to Use AntiEEH

- **Web UI (Browser):**
  ```powershell
  python -m antieeh.api.web
  # Open http://127.0.0.1:8080
  ```
- **Evaluate an LLM (Gemini, OpenAI, Groq, Ollama):**
  Copy `.env.example` to `.env`, set `GEMINI_API_KEY` or `OPENAI_API_KEY`, and run:
  ```powershell
  python -m antieeh.api.cli --llm gemini-2.5-flash --seeds 3 --days 20 --assets 10
  ```
- **Evaluate an External Webhook / Bot URL:**
  ```powershell
  python -m antieeh.api.cli --url http://localhost:8000/act --seeds 5 --days 30
  ```
- **Use a Custom Suite Config:**
  ```powershell
  python -m antieeh.api.cli --config configs/default_suite.json --agent equal_weight
  ```
- **Audit an Exported CSV Trade Log:**
  ```python
  from antieeh.execution.csv_auditor import audit_csv
  result = audit_csv("trades.csv")
  ```
- **Optional PostgreSQL Storage:**
  Install with `pip install -e ".[postgres]"` and set `ANTIEEH_DATABASE_URL` in `.env`.

## Project Structure

```text
AEEH/
├── .github/workflows/ci.yml
├── pyproject.toml
├── README.md
├── .env.example
├── .gitignore
├── configs/                # Suite specs & mandate configs
├── docs/                   # Architecture & design docs
├── src/antieeh/
│   ├── core/               # Schemas & data contracts
│   ├── generators/         # Null, Gen A (Factor+GARCH), Gen B (Agent+Regime), Randomizer
│   ├── execution/          # Deterministic execution, nonlinear friction, mandate checker, CSV auditor
│   ├── sandbox/            # ObservationSanitizer, HttpAgentPolicy, LLMAgentPolicy, baselines
│   ├── scoring/            # 4-metric AntiExploitationScorer & DiagnosticReport
│   ├── storage/            # SQLite (LedgerRepository) & PostgreSQL (PostgresRepository)
│   └── api/                # SuiteRunner, CLI, and Web UI
└── tests/
    ├── unit/
    └── integration/
```
