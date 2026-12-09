import json
import pickle
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

from ml.build_search import load
from ml.metrics import classification_metrics
from ml.corpus import require_vietnamese_model


def main():
    backend = Path(__file__).resolve().parents[1]
    with (backend / "artifacts" / "naive_bayes_model.pkl").open("rb") as stream:
        bundle = pickle.load(stream)
    require_vietnamese_model(bundle)
    train, validation, test = (load(name) for name in ("train", "validation", "test"))
    counts = Counter(row["category"] for row in train + validation)
    majority = min(counts, key=lambda name: (-counts[name], name))
    labels = [row["category"] for row in test]
    vectors = bundle["vectorizer"].transform(row["abstract"] for row in test)
    predictions = bundle["classifier"].predict(vectors)
    baseline = classification_metrics(labels, [majority] * len(test), sorted(counts))
    errors = {}
    for row, predicted in zip(test, predictions, strict=True):
        true_label = row["category"]
        if true_label != predicted:
            errors.setdefault(true_label, {"id": row["id"], "label": true_label, "prediction": predicted,
                                          "title": row["title"]})
    output = backend / "reports" / "nb_update_diagnostics.json"
    output.write_text(json.dumps({"created_at_utc": datetime.now(timezone.utc).isoformat(),
                                  "majority_class": majority, "majority_baseline": baseline,
                                  "one_error_per_class": list(errors.values())}, indent=2) + "\n",
                      encoding="utf-8")


if __name__ == "__main__":
    main()
