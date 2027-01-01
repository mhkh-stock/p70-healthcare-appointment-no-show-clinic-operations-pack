"""Rebuild everything deterministically, then verify (P70 SAMPLE).

Order: data -> metrics -> charts -> workbook -> report -> checks ->
record check count -> rebuild workbook/report -> checks. First pass
tolerates only the check-count checks (the count is recorded from
that pass); final pass must be fully green. README's check count
must be updated to the recorded total if it changes.
"""
import json
from pathlib import Path

import build_report
import build_workbook
import charts
import checks
import generate_data
import metrics

ROOT = Path(__file__).resolve().parent.parent
COUNT_CHECKS = ("summary verification_checks", "readme check count")


def main():
    print("data:", generate_data.generate(), flush=True)
    summary = metrics.build()
    print(f"metrics: {summary['clean_appointments']} clean, "
          f"no-show {summary['headline']['no_show_rate_pct']:.2f}%",
          flush=True)
    print("charts:", charts.build(), flush=True)
    print("workbook:", build_workbook.build().name, flush=True)
    print("report:", build_report.build().name, flush=True)
    passed, total, failures = checks.run_checks()
    print(f"checks: {passed}/{total}")
    real = [f for f in failures if not f.startswith(COUNT_CHECKS)]
    for f in failures:
        print("FAIL:", f)
    if real:
        raise SystemExit(1)
    sp = ROOT / "outputs/clinic_operations_summary_SAMPLE.json"
    summary = json.loads(sp.read_text())
    summary["verification_checks"] = total
    sp.write_text(json.dumps(summary, indent=2) + "\n")
    build_workbook.build()
    build_report.build()
    passed, total, failures = checks.run_checks()
    print(f"final checks: {passed}/{total}")
    for f in failures:
        print("FAIL:", f)
    if failures:
        raise SystemExit(1)
    h = summary["headline"]
    print(f"PASS {passed}/{total} checks | no-show "
          f"{h['no_show_rate_pct']:.2f}% | revenue lost PKR "
          f"{h['revenue_lost_pkr']:,} | overbook "
          f"+{summary['overbooking']['recommended_overbook_slots']}")


if __name__ == "__main__":
    main()
