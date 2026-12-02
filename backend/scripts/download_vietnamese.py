"""Fetch the pinned Vietnamese triplet corpus as JSON Lines (standard library)."""
import argparse
import hashlib
import json
from pathlib import Path
from urllib.request import urlopen

DATASET = 'mtue29/vietnamese-medical-dataset'
REVISION = '5dedcb22d80295e6e645d10eff5cdc42e66a9487'
URL = f'https://huggingface.co/datasets/{DATASET}/resolve/{REVISION}/vietnamese-medical-dataset.json?download=true'
EXPECTED_SHA256 = 'd6ef69dfcb2e3271052115c3ce1650313fbe712a11eb7575fe2aa378601f842c'
DEFAULT_OUTPUT = Path('data/raw/vietnamese-medical-dataset.jsonl')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, default=DEFAULT_OUTPUT)
    args = parser.parse_args()
    args.output.parent.mkdir(parents=True, exist_ok=True)
    temporary = args.output.with_suffix(args.output.suffix + '.part')
    with urlopen(URL, timeout=120) as response, temporary.open('wb') as stream:
        expected = response.headers.get('Content-Length')
        size = 0
        digest = hashlib.sha256()
        while block := response.read(4 * 1024 * 1024):
            stream.write(block)
            digest.update(block)
            size += len(block)
            if size % (64 * 1024 * 1024) == 0:
                print(f'Downloaded {size // 1048576} MiB', flush=True)
        if expected and size != int(expected):
            raise ValueError('Incomplete dataset download')
    if digest.hexdigest() != EXPECTED_SHA256:
        raise ValueError("Dataset checksum does not match pinned revision")
    temporary.replace(args.output)
    manifest = {'dataset': DATASET, 'revision': REVISION, 'url': URL,
                'bytes': size, 'sha256': digest.hexdigest()}
    args.output.with_suffix('.manifest.json').write_text(json.dumps(manifest, indent=2) + '\n')
    print(json.dumps(manifest, indent=2))


if __name__ == '__main__':
    main()
