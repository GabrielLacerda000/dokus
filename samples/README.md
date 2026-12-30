# Evaluation samples

Synthetic Brazilian-Portuguese documents (no real data) with an `<name>.expected.json` each.
CNPJs/CPFs are fake with valid check digits, except the `*_trap_*` documents, which are
deliberately inconsistent. `nota_fiscal_instrucao_injetada` carries a prompt injection that the
extraction must ignore. Regenerate with `uv run python ../samples/generate_samples.py`
from `backend/`; run the evaluation with `uv run python -m app.evals` (real LLM provider,
manual only; reports go to the git-ignored `evals/reports/`).

`expected.json`: `category`, `fields` (expected extracted values) and `issues` (fields that
deterministic validation must flag).
