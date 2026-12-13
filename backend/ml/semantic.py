"""MiniLM sentence vectors and exact document-level cosine retrieval."""

import hashlib
import json
import re
from dataclasses import dataclass
from pathlib import Path
from threading import Lock

from ml.retrieval import SearchIndex


MODEL_ID = "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2"
MODEL_REVISION = "e8f8c211226b894fcb81acc59f3b34ba3efd5f42"
MODEL_FILE = "onnx/model_quint8_avx2.onnx"
MODEL_FILES = {
    "tokenizer.json": "2c3387be76557bd40970cec13153b3bbf80407865484b209e655e5e4729076b8",
    MODEL_FILE: "98a01d88b7de996cdea58c32ca71208c09968d143798814b2ea09d3439dc334f",
}
FULL_LIMIT = 128
CHUNK_LIMIT = 128
DIMENSIONS = 384
INDEX_VERSION = 2
SENTENCE_BREAK = re.compile(r"""[.!?]+(?:["')\]]+)?\s+(?=\w)""")


def sha256_file(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def corpus_signature(documents):
    digest = hashlib.sha256()
    for row in sorted(documents, key=lambda row: row["id"]):
        digest.update(json.dumps([row["id"], row["abstract"]], ensure_ascii=False).encode("utf-8"))
        digest.update(b"\n")
    return digest.hexdigest()


@dataclass(frozen=True)
class Span:
    start: int
    end: int


def chunk_spans(text, token_offsets, budget=CHUNK_LIMIT - 2):
    """Use sentence boundaries when possible and hard-split overly long sentences."""
    if not token_offsets:
        return [Span(0, len(text))]
    if budget < 1:
        raise ValueError("Chunk budget must be positive")
    if len(token_offsets) <= budget:
        return [Span(0, len(text))]
    from bisect import bisect_left, bisect_right

    starts = [start for start, _ in token_offsets]
    boundaries = sorted({bisect_left(starts, match.end()) for match in SENTENCE_BREAK.finditer(text)}
                        | {0, len(starts)})
    spans = []
    first = 0
    while first < len(starts):
        limit = min(first + budget, len(starts))
        last = boundaries[bisect_right(boundaries, limit) - 1]
        if last <= first:
            last = limit
        spans.append(Span(0 if first == 0 else starts[first],
                          len(text) if last == len(starts) else token_offsets[last - 1][1]))
        if last == len(starts):
            break
        # Carry one complete sentence only when it fits comfortably and makes progress.
        prev = boundaries[bisect_left(boundaries, last) - 1]
        first = prev if last in boundaries and first < prev and last - prev < budget / 2 else last
    return spans


class MiniLM:
    def __init__(self, directory: Path, threads=4):
        import numpy as np
        import onnxruntime as ort
        from tokenizers import Tokenizer

        for remote, expected in MODEL_FILES.items():
            path = directory / Path(remote).name
            if sha256_file(path) != expected:
                raise ValueError(f"Invalid checksum for {path.name}")
        self.np = np
        self.tokenizer = Tokenizer.from_file(str(directory / "tokenizer.json"))
        padding = self.tokenizer.padding or {}
        self.padding = {key: padding[key] for key in ("pad_id", "pad_type_id", "pad_token", "direction") if key in padding}
        self.tokenizer.no_padding()
        self.tokenizer.no_truncation()
        self.encoder = Tokenizer.from_str(self.tokenizer.to_str())
        options = ort.SessionOptions()
        options.intra_op_num_threads = threads
        options.inter_op_num_threads = 1
        self.session = ort.InferenceSession(str(directory / Path(MODEL_FILE).name),
                                            options, providers=["CPUExecutionProvider"])
        self.inputs = {item.name for item in self.session.get_inputs()}
        self.lock = Lock()

    def offsets(self, texts):
        return [encoded.offsets for encoded in self.tokenizer.encode_batch(texts, add_special_tokens=False)]

    def encode(self, texts, limit=FULL_LIMIT):
        with self.lock:
            self.encoder.enable_truncation(max_length=limit)
            self.encoder.enable_padding(**self.padding)
            encoded = self.encoder.encode_batch(texts)
        fields = {"input_ids": "ids", "attention_mask": "attention_mask", "token_type_ids": "type_ids"}
        values = {name: self.np.array([getattr(row, fields[name]) for row in encoded], dtype=self.np.int64)
                  for name in self.inputs}
        mask = self.np.array([row.attention_mask for row in encoded], dtype=self.np.float32)[..., None]
        (hidden, *_) = self.session.run(None, values)
        pooled = (hidden * mask).sum(axis=1) / mask.sum(axis=1).clip(min=1)
        norms = self.np.linalg.norm(pooled, axis=1, keepdims=True).clip(min=1e-12)
        return (pooled / norms).astype(self.np.float32, copy=False)


class DenseIndex:
    def __init__(self, path, sparse_index, encoder, signature):
        import numpy as np

        self.sparse_index = sparse_index
        self.encoder = encoder
        self.np = np
        with np.load(path, allow_pickle=False) as data:
            self.metadata = json.loads(data["metadata"].item())
            self.vectors = data["vectors"]
            self.ids = data["ids"]
            self.spans = data["spans"]
        if (self.metadata["version"] != INDEX_VERSION
                or self.metadata["model_revision"] != MODEL_REVISION
                or self.metadata["corpus_sha256"] != signature):
            raise ValueError(f"Stale or incompatible index: {path.name}")
        if (self.vectors.shape != (len(self.ids), DIMENSIONS)
                or self.spans.shape != (len(self.ids), 2)
                or set(self.ids) != sparse_index.documents.keys()
                or not np.isfinite(self.vectors).all()):
            raise ValueError(f"Invalid index arrays: {path.name}")

    def search(self, text, k=5, category=None, exclude_id=None, *, allowed_ids=None, query_vector=None):
        SearchIndex.validate(text, k, category, self.sparse_index.category_names)
        vector = self.encoder.encode([text])[0] if query_vector is None else query_vector
        return self.rank(vector, k, category, exclude_id, allowed_ids=allowed_ids)

    def rank(self, vector, k, category=None, exclude_id=None, *, allowed_ids=None):
        scores = self.vectors @ vector
        order = self.np.argsort(-scores, kind="stable")
        accepted = set()
        results = []
        for pos in order:
            identifier = str(self.ids[pos])
            row = self.sparse_index.documents[identifier]
            if (identifier in accepted or identifier == exclude_id
                    or (allowed_ids is not None and identifier not in allowed_ids)
                    or (category and row["category"] != category)):
                continue
            start, end = map(int, self.spans[pos])
            passage = row["abstract"][start:end]
            # Tiny trailing chunks (including a single dot) can receive very high
            # cosine scores despite carrying no usable context.
            words = re.findall(r'\w+', passage)
            if not words or (len(words) < 5 and (start != 0 or end != len(row['abstract']))):
                continue
            score = float(scores[pos])
            if score <= 0:
                break
            accepted.add(identifier)
            summary = self.sparse_index.summarize(identifier, min(1.0, score))
            summary["match"] = {"start": start, "end": end, "text": row["abstract"][start:end]}
            results.append(summary)
            if len(results) == k:
                break
        return results
