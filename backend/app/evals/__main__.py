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
from app.evals.baseline import load_baseline, save_baseline
from app.evals.dataset import DatasetError, load_samples
from app.evals.metrics import compute_metrics
from app.evals.report import render_report
from app.evals.runner import run_samples

REPO_ROOT = Path(__file__).resolve().parents[3]


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m app.evals", description=__doc__)
    parser.add_argument("--samples-dir", type=Path, default=REPO_ROOT / "samples")
    parser.add_argument("--output-dir", type=Path, default=REPO_ROOT / "evals" / "reports")
    parser.add_argument("--baseline", type=Path, default=REPO_ROOT / "evals" / "baseline.json")
    parser.add_argument(
        "--save-baseline", action="store_true", help="make this run the new baseline"
    )
    args = parser.parse_args(argv)

    try:
        samples = load_samples(args.samples_dir)
        baseline = load_baseline(args.baseline)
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
    metrics = compute_metrics(results)
    report = render_report(
        results, metrics, model=settings.llm_model, generated_at=now, baseline=baseline
    )
    args.output_dir.mkdir(parents=True, exist_ok=True)
    path = args.output_dir / f"eval-{now:%Y%m%d-%H%M%S}.md"
    path.write_text(report, encoding="utf-8")
    print(f"Report written to {path}")
    if args.save_baseline:
        if not metrics.documents:
            print("error: no sample was evaluated; baseline not saved", file=sys.stderr)
            return 1
        save_baseline(args.baseline, metrics, model=settings.llm_model, date=now)
        print(f"Baseline written to {args.baseline}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
