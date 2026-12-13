"""Check explicit query topics and API responses across all three search modes.

This is a development regression suite, not an independent relevance benchmark.
Start the demo first, then run this script from any working directory.
"""

import argparse
import json
from pathlib import Path
from urllib.parse import urlencode
from urllib.request import urlopen
import unicodedata


BACKEND = Path(__file__).resolve().parents[1]


def fold(text):
    return ''.join(c for c in unicodedata.normalize('NFD', text.casefold()).replace('đ', 'd')
                   if not unicodedata.combining(c))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--url', default='http://127.0.0.1:8000')
    parser.add_argument('--output', type=Path, default=BACKEND / 'reports' / 'query_understanding_20261213.json')
    args = parser.parse_args()
    cases = json.loads((BACKEND / 'data/evaluation/query_understanding_cases.json').read_text(encoding='utf-8'))
    report = {'note': 'Development topic-extraction screening; not independently judged retrieval quality.',
              'cases': [], 'requests': 0, 'passed': 0, 'total': len(cases)}
    for case in cases:
        checks = {}
        missing = {}
        for mode in ('keyword', 'semantic', 'hybrid'):
            url = args.url.rstrip('/') + '/api/search?' + urlencode(dict(q=case['query'], mode=mode, k=5))
            with urlopen(url, timeout=30) as response:
                result = json.load(response)
            report['requests'] += 1
            analysis = result['query_analysis']
            focus = ' '.join(analysis.get('focus_keys', analysis['primary_keys']))
            missing[mode] = [topic for topic in case['expected_topics'] if fold(topic) not in fold(focus)]
            checks[mode] = result
        passed = not any(missing.values())
        report['passed'] += passed
        report['cases'].append({**case, 'checks': checks, 'missing_topics': missing, 'passed': passed})
        print(case['id'], 'PASS' if passed else 'MISS', case['query'], flush=True)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding='utf-8')
    print(f"Topics: {report['passed']}/{report['total']}; successful API requests: {report['requests']}")
    print(args.output)
    return 0 if report['passed'] == report['total'] else 1


if __name__ == '__main__':
    raise SystemExit(main())
