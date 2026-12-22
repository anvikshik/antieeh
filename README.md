# antieeh — Anti-Exploitation Evaluation Harness

An independent, leak-free evaluation harness for trading and portfolio agents. Instead of reporting a single P&L or Sharpe number, antieeh produces a 4-metric diagnostic card (**Null-Test Sharpe**, **In-Gen Alpha**, **Transfer Gap**, and **Mandate Compliance Rate**) with failure-mode tags.

## Quick Start

```powershell
# 1. Install in editable mode
pip install -e . --no-build-isolation

# 2. Run the test suite
python -m pytest tests -v

# 3. Run a CLI evaluation
python -m antieeh.api.cli --agent momentum --seeds 5 --days 30
```

## Project Structure

```text
antieeh/
├── pyproject.toml
├── README.md
├── .gitignore
├── configs/                # Suite specs & mandate configs
├── docs/                   # Architecture & design docs
├── src/antieeh/
│   ├── core/               # Schemas & data contracts
│   ├── generators/         # Null, Gen A (Factor+GARCH), Gen B (Agent+Regime), Randomizer
│   ├── execution/          # Deterministic execution, nonlinear friction, mandate checker
│   ├── sandbox/            # Zero-leakage ObservationSanitizer & baseline policies
│   ├── scoring/            # 4-metric AntiExploitationScorer & DiagnosticReport
│   ├── storage/            # SQLite append-only LedgerRepository
│   └── api/                # SuiteRunner & CLI entrypoint
└── tests/
    ├── unit/
    └── integration/
```
