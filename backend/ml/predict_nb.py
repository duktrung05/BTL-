"""Predict a Vietnamese health passage category with the saved NB bundle."""

import argparse
import json
import pickle
from pathlib import Path

from ml.retrieval import predict_category
from ml.corpus import require_vietnamese_model


BACKEND_DIR = Path(__file__).resolve().parents[1]
DEFAULT_MODEL = BACKEND_DIR / "artifacts" / "naive_bayes_model.pkl"


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("text", nargs="?", help="Vietnamese medical passage or query")
    parser.add_argument("--file", type=Path, help="Read text from a UTF-8 file")
    parser.add_argument("--model", type=Path, default=DEFAULT_MODEL)
    args = parser.parse_args()
    if bool(args.text) == bool(args.file):
        parser.error("provide exactly one of text or --file")
    text = args.file.read_text(encoding="utf-8") if args.file else args.text
    with args.model.open("rb") as handle:
        bundle = pickle.load(handle)
    try:
        require_vietnamese_model(bundle)
        prediction = predict_category(bundle, text)
    except ValueError as exc:
        parser.error(str(exc))
    category = prediction["category"]
    probabilities = prediction["probabilities"]
    print(
        json.dumps(
            {
                "category": category,
                "probabilities": dict(sorted(probabilities.items(), key=lambda item: item[1], reverse=True)),
                "model": bundle["metadata"]["best_configuration"],
            },
            indent=2,
        )
    )


if __name__ == "__main__":
    main()

