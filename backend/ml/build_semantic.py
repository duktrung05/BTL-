"""Build the whole-abstract and sentence-chunk MiniLM indexes."""

import argparse
import json
import shutil
from datetime import datetime, timezone
from pathlib import Path
from tempfile import NamedTemporaryFile
from time import perf_counter
from urllib.request import urlopen

from ml.build_search import load
from ml.semantic import (
    CHUNK_LIMIT, FULL_LIMIT, INDEX_VERSION, MODEL_FILES, MODEL_ID, MODEL_REVISION,
    MiniLM, Span, chunk_spans, corpus_signature, sha256_file,
)


ARTIFACTS = Path(__file__).resolve().parents[1] / "artifacts"
MODEL_DIRECTORY = ARTIFACTS / "medfind_minilm"


def download_model(directory):
    directory.mkdir(parents=True, exist_ok=True)
    for remote, checksum in MODEL_FILES.items():
        path = directory / Path(remote).name
        if path.is_file() and sha256_file(path) == checksum:
            continue
        with NamedTemporaryFile(dir=directory, suffix=".part", delete=False) as stream:
            temporary = Path(stream.name)
        try:
            with urlopen(f"https://huggingface.co/{MODEL_ID}/resolve/{MODEL_REVISION}/{remote}", timeout=90) as response:
                with temporary.open("wb") as output:
                    shutil.copyfileobj(response, output)
            if sha256_file(temporary) != checksum:
                raise ValueError(f"Invalid checksum for {remote}")
            temporary.replace(path)
        finally:
            temporary.unlink(missing_ok=True)


def save_index(encoder, geometry, output, documents, batch_size):
    np = encoder.np
    started = perf_counter()
    documents = sorted(documents, key=lambda row: row["id"])
    ids, spans, vectors = [], [], []
    truncated = 0
    for start in range(0, len(documents), batch_size):
        group = documents[start:start + batch_size]
        texts = [row["abstract"] for row in group]
        offsets = encoder.offsets(texts)
        pending = []
        for row, tokens in zip(group, offsets, strict=True):
            abstract = row["abstract"]
            truncated += len(tokens) + 2 > FULL_LIMIT
            locations = chunk_spans(abstract, tokens) if geometry == "chunks" else [
                Span(0, tokens[FULL_LIMIT - 3][1] if len(tokens) + 2 > FULL_LIMIT else len(abstract))
            ]
            for location in locations:
                ids.append(row["id"])
                spans.append((location.start, location.end))
                pending.append(abstract[location.start:location.end] if geometry == "chunks" else abstract)
        limit = CHUNK_LIMIT if geometry == "chunks" else FULL_LIMIT
        for offset in range(0, len(pending), batch_size):
            vectors.append(encoder.encode(pending[offset:offset + batch_size], limit))
        if start // batch_size % 16 == 0:
            print(f"{geometry}: {min(start + batch_size, len(documents))}/{len(documents)} documents", flush=True)
    metadata = {
        "version": INDEX_VERSION,
        "built_at_utc": datetime.now(timezone.utc).isoformat(),
        "model": MODEL_ID,
        "model_revision": MODEL_REVISION,
        "geometry": geometry,
        "token_limit": CHUNK_LIMIT if geometry == "chunks" else FULL_LIMIT,
        "corpus_sha256": corpus_signature(documents),
        "documents": len(documents),
        "vectors": len(ids),
        "full_abstracts_over_token_limit": int(truncated),
        "build_seconds": round(perf_counter() - started, 3),
    }
    with NamedTemporaryFile(dir=output.parent, suffix=".part", delete=False) as stream:
        temporary = Path(stream.name)
    try:
        with temporary.open("wb") as stream:
            np.savez(stream, vectors=np.concatenate(vectors), ids=np.asarray(ids),
                     spans=np.asarray(spans, dtype=np.int32), metadata=json.dumps(metadata))
        temporary.replace(output)
    finally:
        temporary.unlink(missing_ok=True)
    print(json.dumps({**metadata, "size_bytes": output.stat().st_size}), flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--download", action="store_true", help="Fetch the pinned tokenizer and AVX2 model")
    parser.add_argument("--geometry", choices=["full", "chunks", "both"], default="both")
    parser.add_argument("--batch-size", type=int, default=24)
    parser.add_argument("--threads", type=int, default=4)
    args = parser.parse_args()
    if args.batch_size < 1 or args.threads < 1:
        parser.error("batch size and threads must be positive")
    if args.download:
        download_model(MODEL_DIRECTORY)
    encoder = MiniLM(MODEL_DIRECTORY, threads=args.threads)
    documents = [row for split in ("train", "validation", "test") for row in load(split)]
    geometries = ("full", "chunks") if args.geometry == "both" else (args.geometry,)
    for geometry in geometries:
        save_index(encoder, geometry, ARTIFACTS / f"semantic_{geometry}.npz", documents, args.batch_size)


if __name__ == "__main__":
    main()
