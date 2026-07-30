from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np


ROOT = Path(__file__).resolve().parents[2]


def aggregate_domains(
    evaluations: list[dict],
) -> dict[str, dict]:
    domains = sorted(
        {
            domain
            for evaluation in evaluations
            for domain in evaluation.keys()
        }
    )
    aggregated = {}
    for domain in domains:
        values = [
            evaluation[domain]
            for evaluation in evaluations
            if domain in evaluation
        ]
        aggregated[domain] = {
            "macro_f1_mean": float(
                np.mean([value["macro_f1"] for value in values])
            ),
            "macro_f1_std": float(
                np.std([value["macro_f1"] for value in values])
            ),
            "accuracy_mean": float(
                np.mean([value["accuracy"] for value in values])
            ),
            "ece_mean": float(
                np.mean([value["ece_10_bins"] for value in values])
            ),
            "recall_per_class_mean": {
                label: float(
                    np.mean(
                        [
                            value["recall_per_class"][label]
                            for value in values
                        ]
                    )
                )
                for label in values[0]["recall_per_class"]
            },
        }
    return aggregated


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--target", required=True, choices=("eye", "s3", "laptop"))
    parser.add_argument("--candidate", required=True)
    parser.add_argument(
        "--runs-root",
        type=Path,
        default=ROOT / "results" / "training_multicamera_v1",
    )
    args = parser.parse_args()
    candidate_dir = args.runs_root / args.target / args.candidate
    reports = []
    for fold in range(5):
        path = candidate_dir / f"fold_{fold}" / "run.json"
        if not path.is_file():
            raise FileNotFoundError(f"Falta el fold {fold}: {path}")
        payload = json.loads(path.read_text(encoding="utf-8"))
        if payload.get("status") != "candidate_complete":
            raise RuntimeError(f"El fold {fold} no esta completo.")
        reports.append(payload)

    float_domains = aggregate_domains(
        [report["evaluation"] for report in reports]
    )
    summary = {
        "target": args.target,
        "candidate": args.candidate,
        "fold_count": len(reports),
        "domains": float_domains,
        "float_domains": float_domains,
        "publication": "review_required",
    }
    int8_paths = [
        candidate_dir / f"fold_{fold}" / "int8_evaluation.json"
        for fold in range(5)
    ]
    if all(path.is_file() for path in int8_paths):
        int8_reports = [
            json.loads(path.read_text(encoding="utf-8"))
            for path in int8_paths
        ]
        summary["int8_domains"] = aggregate_domains(
            [report["evaluation"] for report in int8_reports]
        )
        summary["int8_fidelity"] = {
            domain: {
                "macro_f1_drop_mean": float(
                    np.mean(
                        [
                            report["comparison_to_float"][domain][
                                "macro_f1_drop"
                            ]
                            for report in int8_reports
                            if domain in report["comparison_to_float"]
                        ]
                    )
                )
            }
            for domain in summary["int8_domains"]
        }
    output = candidate_dir / "cross_validation_summary.json"
    output.write_text(json.dumps(summary, indent=2), encoding="utf-8")
    print(json.dumps(summary, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
