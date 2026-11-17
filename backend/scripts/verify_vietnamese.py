"""Live smoke check of Vietnamese queries through the running HTTP application."""

import json
from datetime import datetime, timezone
from pathlib import Path
from urllib.error import HTTPError
from urllib.parse import urlencode
from urllib.request import urlopen


QUERIES = [
    "điều trị tăng huyết áp",
    "điều trị loét dạ dày",
    "ung thư vú và hóa trị",
    "động kinh và co giật",
    "viêm gan và bệnh gan",
    "tôi bị đau bụng",
    "toi bi dau bung",
    "tôi bị đau đầu",
]
EXPECTED_SEARCH = {
    "tôi bị đau bụng": "abdominal pain",
    "toi bi dau bung": "abdominal pain",
    "tôi bị đau đầu": "headache",
}


def main():
    report = {"created_at_utc": datetime.now(timezone.utc).isoformat(), "provider": "Medical glossary + MyMemory vi-en", "checks": []}
    for query in QUERIES:
        url = "http://127.0.0.1:8000/api/search?" + urlencode({"q": query, "lang": "auto", "k": 5})
        try:
            with urlopen(url, timeout=15) as response:
                data = json.load(response)
            assert data["translation"]["translated"]
            assert data["query"] == query
            assert len(data["results"]) == 5
            if query in EXPECTED_SEARCH:
                assert data["search_query"] == EXPECTED_SEARCH[query], data["search_query"]
            report["checks"].append({
                "query": query, "english": data["search_query"], "prediction": data["prediction"]["category"],
                "engine": data["translation"]["engine"],
                "results": data["count"], "top1": data["results"][0]["id"], "status": "PASS",
            })
        except HTTPError as error:
            report["checks"].append({"query": query, "status": "FAIL", "http_status": error.code, "error": json.load(error)})
        except AssertionError as error:
            report["checks"].append({"query": query, "status": "FAIL", "error": str(error) or "Unexpected query/results"})
    report["status"] = "PASS" if all(row["status"] == "PASS" for row in report["checks"]) else "FAIL"
    target = Path(__file__).resolve().parents[1] / "reports/vietnamese_queries.json"
    target.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(json.dumps(report, indent=2, ensure_ascii=False))
    if report["status"] != "PASS":
        raise SystemExit(1)


if __name__ == "__main__":
    main()
