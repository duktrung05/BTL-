"""Read the offline reports only. A missing optional report should not block search."""
import csv
import json
import logging
from pathlib import Path

REPORTS = Path(__file__).resolve().parent / "reports"


def evaluation_reports(directory=REPORTS):
    data = {}
    for name, filename in (("nb", "nb_test_metrics"), ("knn", "knn_metrics"), ("comparison", "demo_comparison")):
        try:
            data[name] = json.loads((directory / f"{filename}.json").read_text(encoding="utf-8"))
        except (OSError, ValueError) as exc:
            logging.warning("Could not load %s: %s", filename, exc)
    if data.get("nb"):
        try:
            labels = data["nb"]["class_order"]
            with (directory / "confusion_matrix.csv").open(encoding="utf-8-sig", newline="") as file:
                rows = {row["actual/predicted"]: row for row in csv.DictReader(file)}
            matrix = [[int(rows[label][col]) for col in labels] for label in labels]
            if all(sum(row) == data["nb"]["per_class"][key]["support"] for key, row in zip(labels, matrix)):
                data["matrix"] = matrix
        except (OSError, ValueError, KeyError, TypeError, csv.Error) as exc:
            logging.warning("Could not load confusion matrix: %s", exc)
    return data
