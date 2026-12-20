"""Manual AI evaluation: ``uv run python -m app.evals``.

Calls the configured real LLM provider (LLM_PROVIDER / LLM_API_KEY / LLM_MODEL) and spends
its quota, so it is never part of pytest or CI.
"""

import argparse
import asyncio
import sys
from datetime import UTC, datetime
from pathlib import Path

from app.ai.providers.factory import build_llm_provider
from app.ai.providers.llm import LLMProviderError
from app.core.config import Settings
from app.evals.dataset import DatasetError, load_samples
from app.evals.metrics import compute_metrics
from app.evals.report import render_report
from app.evals.runner import run_samples

REPO_ROOT = Path(__file__).resolve().parents[3]


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m app.evals", description=__doc__)
    parser.add_argument("--samples-dir", type=Path, default=REPO_ROOT / "samples")
    parser.add_argument("--output-dir", type=Path, default=REPO_ROOT / "evals" / "reports")
    args = parser.parse_args(argv)

    try:
        samples = load_samples(args.samples_dir)
        settings = Settings()
        provider = build_llm_provider(settings)
    except (DatasetError, LLMProviderError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    if not samples:
        print(f"error: no samples found in {args.samples_dir}", file=sys.stderr)
        return 1

    results = asyncio.run(run_samples(provider, samples))
    now = datetime.now(UTC)
    report = render_report(
        results, compute_metrics(results), model=settings.llm_model, generated_at=now
    )
    args.output_dir.mkdir(parents=True, exist_ok=True)
    path = args.output_dir / f"eval-{now:%Y%m%d-%H%M%S}.md"
    path.write_text(report, encoding="utf-8")
    print(f"Report written to {path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
