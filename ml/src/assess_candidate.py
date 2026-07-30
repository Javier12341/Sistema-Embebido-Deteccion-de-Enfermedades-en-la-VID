from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any


ROOT = Path(__file__).resolve().parents[2]
LEAF_LABELS = ("bacteriana", "mildiu", "oidio", "saludables")
PRIMARY_DOMAIN = {
    "eye": "esp32_s3_eye",
    "s3": "iphone_13",
    "laptop": "combined",
}


def check(
    name: str,
    passed: bool | None,
    actual: float | int | str | None,
    expected: str,
) -> dict[str, Any]:
    if passed is None:
        status = "pending"
    else:
        status = "pass" if passed else "fail"
    return {
        "name": name,
        "status": status,
        "actual": actual,
        "expected": expected,
    }


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Evalua un candidato sin publicarlo ni modificar el registro."
    )
    parser.add_argument("--target", required=True, choices=("eye", "s3", "laptop"))
    parser.add_argument("--candidate", required=True)
    parser.add_argument(
        "--runs-root",
        type=Path,
        default=ROOT / "results" / "training_multicamera_v1",
    )
    parser.add_argument(
        "--artifact",
        type=Path,
        help="Artefacto final que se pretende publicar.",
    )
    parser.add_argument(
        "--baseline-target-macro-f1",
        type=float,
        help="Macro F1 de una linea base medida sobre el mismo conjunto objetivo.",
    )
    parser.add_argument(
        "--int8-macro-f1",
        type=float,
        help="Macro F1 del artefacto int8 sobre el mismo conjunto del modelo float.",
    )
    args = parser.parse_args()

    config = json.loads(
        (ROOT / "ml" / "config" / "candidates.json").read_text(encoding="utf-8")
    )
    acceptance = config["acceptance"]
    candidate_dir = args.runs_root / args.target / args.candidate
    summary_path = candidate_dir / "cross_validation_summary.json"
    if not summary_path.is_file():
        raise FileNotFoundError(
            f"Falta el resumen de cinco folds: {summary_path}"
        )
    summary = json.loads(summary_path.read_text(encoding="utf-8"))
    if int(summary.get("fold_count", 0)) != int(config["folds"]):
        raise RuntimeError("La validacion cruzada no contiene los cinco folds.")

    domain_name = PRIMARY_DOMAIN[args.target]
    target_config = config["targets"][args.target]
    metrics_source = "float"
    domains = summary["domains"]
    if target_config["format"] == "int8" and "int8_domains" in summary:
        domains = summary["int8_domains"]
        metrics_source = "int8"
    if domain_name not in domains:
        raise RuntimeError(f"Falta el dominio objetivo {domain_name}.")
    primary = domains[domain_name]
    recalls = primary["recall_per_class_mean"]
    checks: list[dict[str, Any]] = []

    minimum_leaf = float(acceptance["minimum_recall_each_leaf_class"])
    for label in LEAF_LABELS:
        actual = float(recalls.get(label, 0.0))
        checks.append(
            check(
                f"recall_{label}",
                actual >= minimum_leaf,
                actual,
                f">= {minimum_leaf:.2f}",
            )
        )

    minimum_no_leaf = float(acceptance["minimum_no_leaf_recall"])
    no_leaf = float(recalls.get("no_hoja", 0.0))
    checks.append(
        check(
            "recall_no_hoja",
            no_leaf >= minimum_no_leaf,
            no_leaf,
            f">= {minimum_no_leaf:.2f}",
        )
    )

    current_macro_f1 = float(primary["macro_f1_mean"])
    minimum_gain = float(acceptance["minimum_macro_f1_gain"])
    if args.baseline_target_macro_f1 is None:
        checks.append(
            check(
                "macro_f1_gain_target",
                None,
                None,
                "requiere --baseline-target-macro-f1 sobre el mismo conjunto",
            )
        )
    else:
        gain = current_macro_f1 - args.baseline_target_macro_f1
        checks.append(
            check(
                "macro_f1_gain_target",
                gain >= minimum_gain,
                gain,
                f">= {minimum_gain:.2f}",
            )
        )

    legacy = domains.get("legacy")
    legacy_baseline = 0.9544
    maximum_legacy_drop = float(acceptance["maximum_legacy_drop"])
    if legacy is None:
        checks.append(
            check(
                "legacy_retention",
                None,
                None,
                "requiere evaluacion del dominio legacy",
            )
        )
    else:
        legacy_macro_f1 = float(legacy["macro_f1_mean"])
        legacy_drop = legacy_baseline - legacy_macro_f1
        checks.append(
            check(
                "legacy_retention",
                legacy_drop <= maximum_legacy_drop,
                legacy_drop,
                f"caida <= {maximum_legacy_drop:.2f}",
            )
        )

    maximum_bytes = int(target_config["max_model_bytes"])
    if args.artifact is None:
        checks.append(
            check(
                "artifact_size",
                None,
                None,
                f"requiere --artifact y debe ser <= {maximum_bytes} bytes",
            )
        )
    elif not args.artifact.is_file():
        checks.append(
            check(
                "artifact_size",
                False,
                str(args.artifact),
                "el archivo debe existir",
            )
        )
    else:
        size = args.artifact.stat().st_size
        checks.append(
            check(
                "artifact_size",
                size <= maximum_bytes,
                size,
                f"<= {maximum_bytes} bytes",
            )
        )

    if target_config["format"] == "int8":
        maximum_int8_drop = float(acceptance["maximum_int8_f1_drop"])
        float_domains = summary.get("float_domains", summary["domains"])
        float_primary = float_domains.get(domain_name)
        int8_macro_f1 = args.int8_macro_f1
        if int8_macro_f1 is None and metrics_source == "int8":
            int8_macro_f1 = current_macro_f1
        if int8_macro_f1 is None or float_primary is None:
            checks.append(
                check(
                    "int8_fidelity",
                    None,
                    None,
                    "requiere --int8-macro-f1 sobre el mismo conjunto",
                )
            )
        else:
            drop = float(float_primary["macro_f1_mean"]) - int8_macro_f1
            checks.append(
                check(
                    "int8_fidelity",
                    drop <= maximum_int8_drop,
                    drop,
                    f"caida <= {maximum_int8_drop:.2f}",
                )
            )

    failed = [item for item in checks if item["status"] == "fail"]
    pending = [item for item in checks if item["status"] == "pending"]
    decision = "eligible_for_manual_review"
    if failed:
        decision = "rejected"
    elif pending:
        decision = "incomplete"

    report = {
        "target": args.target,
        "candidate": args.candidate,
        "primary_domain": domain_name,
        "metrics_source": metrics_source,
        "primary_macro_f1": current_macro_f1,
        "decision": decision,
        "checks": checks,
        "registry_modified": False,
    }
    output = candidate_dir / "acceptance_report.json"
    output.write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(json.dumps(report, indent=2))
    return 0 if decision == "eligible_for_manual_review" else 2


if __name__ == "__main__":
    raise SystemExit(main())
