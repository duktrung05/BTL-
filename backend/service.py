"""Application boundary shared by the local HTTP API and integration tests."""

import json
import logging
import pickle
import base64
import binascii
import re
from datetime import datetime, timezone
from pathlib import Path
from threading import RLock
from time import perf_counter

from ml.retrieval import NoKnownTerms, SearchIndex, predict_category
from ml.simple_ml import SparseTextVectorizer
from ml.semantic import DenseIndex, MiniLM, corpus_signature
from ml.query import prepare_query
from ml.query_intent import QueryIntent, analyze_query
from ml.rag import CITATION, DISCLAIMER, RAGGenerator, build_evidence
from ml.ingestion import UploadedDenseIndex, UploadedStore


BACKEND = Path(__file__).resolve().parent
ARTIFACTS = BACKEND / "artifacts"
DENSE_METHODS = ("semantic", "hybrid")
METHODS = ("knn", "keyword", *DENSE_METHODS)
DEMO_GEOMETRY = "chunks"
RRF_CONSTANT = 60
RRF_DEPTH = 20
UPLOADS = BACKEND / "data" / "uploads" / "documents.jsonl"
QUERY_FILLERS = {"tôi", "mình", "em", "bị", "ở", "là", "có", "cho", "về", "và", "như", "thế", "nào", "gì", "của", "cần", "cách", "bao", "lâu", "thì", "khỏi", "không", "sao", "được", "khi"}


def semantic_relevance(query, result, document):
    """Keep clinical phrases visible when a general embedding misses their meaning."""
    words = [word for word in re.findall(r"\w+", query.casefold()) if word not in QUERY_FILLERS]
    if not words:
        return result["similarity"]
    title = re.findall(r"\w+", document["title"].casefold())
    passage = re.findall(r"\w+", result.get("match", {}).get("text", "").casefold())
    title_terms, passage_terms = set(title), set(passage)
    distinct = set(words)
    title_coverage = len(distinct & title_terms) / len(distinct)
    passage_coverage = len(distinct & passage_terms) / len(distinct)
    pairs = list(zip(words, words[1:]))
    title_pairs = set(zip(title, title[1:]))
    phrase_coverage = sum(pair in title_pairs for pair in pairs) / len(pairs) if pairs else 0
    return result["similarity"] + 0.35 * title_coverage + 0.15 * passage_coverage + 0.3 * phrase_coverage


class SearchModeUnavailable(RuntimeError):
    """The optional dense search components are unavailable."""


def fuse(keyword, semantic, k):
    hits = {}
    for mode, ranked in (("keyword", keyword), ("semantic", semantic)):
        for rank, row in enumerate(ranked, 1):
            item = hits.setdefault(row["id"], {**row, "ranks": {}, "rrf_score": 0.0})
            item["ranks"][mode] = rank
            item["rrf_score"] += 1 / (RRF_CONSTANT + rank)
            if "match" in row:
                item["match"] = row["match"]
    ranked = sorted(hits.values(), key=lambda row: (-row["rrf_score"], row["id"]))[:k]
    for row in ranked:
        row["rrf_score"] = round(row["rrf_score"], 8)
    return ranked


class SearchService:
    def __init__(self, bundle=None, index=None, dense_index=None, rag_generator=None, upload_store=None):
        production_artifacts = bundle is None and index is None
        if bundle is None:
            with (ARTIFACTS / "naive_bayes_model.pkl").open("rb") as handle:
                bundle = pickle.load(handle)
        self.keyword_updated_at = None
        self.snapshot_created_at = None
        if index is None:
            keyword_path = ARTIFACTS / "search_index.pkl"
            with keyword_path.open("rb") as handle:
                index = pickle.load(handle)
            self.keyword_updated_at = datetime.fromtimestamp(keyword_path.stat().st_mtime, timezone.utc).isoformat()
            try:
                manifest_path = BACKEND / "data" / "processed" / "dataset_manifest.json"
                manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
                self.snapshot_created_at = manifest["created_at_utc"]
            except (OSError, KeyError, ValueError) as exc:
                logging.warning("Could not read the dataset manifest: %s", exc)
            if dense_index is None:
                path = ARTIFACTS / f"semantic_{DEMO_GEOMETRY}.npz"
                if path.exists():
                    try:
                        encoder = MiniLM(ARTIFACTS / "medfind_minilm")
                        signature = corpus_signature(index.documents.values())
                        dense_index = DenseIndex(path, index, encoder, signature)
                    except (OSError, ImportError, ValueError, KeyError, RuntimeError) as exc:
                        logging.warning("Dense search is unavailable: %s", exc)
        self.language = "vi"
        source = next(iter(index.documents.values()), {})
        if source.get("language", "vi") != "vi":
            raise ValueError("Chỉ mục cũ không phải tiếng Việt. Hãy chạy lại run_pipeline.py.")
        if bundle.get("metadata", {}).get("language", self.language) != self.language:
            raise ValueError("Model và chỉ mục khác ngôn ngữ. Hãy chạy lại run_pipeline.py.")
        self.bundle = bundle
        self.index = index
        self.dense_index = dense_index
        self.rag_generator = rag_generator or RAGGenerator()
        self.upload_store = upload_store or UploadedStore(UPLOADS if production_artifacts else None)
        self.upload_lock = RLock()
        self.upload_index = None
        self.upload_dense_index = None
        self._documents = dict(self.index.documents)
        self._refresh_upload_index()

    def _refresh_upload_index(self):
        documents = self.upload_store.documents()
        upload_index = None
        if documents:
            vectorizer = SparseTextVectorizer(
                mode="tfidf", min_df=1, max_features=40_000,
                ngram_range=(1, 2), split_hyphens=False,
            )
            vectorizer.fit(row["abstract"] for row in documents)
            upload_index = SearchIndex(vectorizer, documents)
        upload_dense_index = (
            UploadedDenseIndex(upload_index, self.dense_index.encoder)
            if upload_index is not None and self.dense_index is not None else None
        )
        self.upload_index = upload_index
        self.upload_dense_index = upload_dense_index
        self._documents = {**self.index.documents, **({} if upload_index is None else upload_index.documents)}

    @staticmethod
    def _merge_ranked(groups, k, score="similarity"):
        merged = {}
        for rows in groups:
            for row in rows:
                previous = merged.get(row["id"])
                if previous is None or row.get(score, 0) > previous.get(score, 0):
                    merged[row["id"]] = row
        return sorted(merged.values(), key=lambda row: (-row.get(score, 0), row["id"]))[:k]

    def _keyword_candidates(self, intent, category, exclude_id):
        groups = []
        for index in (self.index, self.upload_index):
            if index is None:
                continue
            for variant in intent.variants():
                try:
                    groups.append(index.search(variant, k=RRF_DEPTH, category=category, exclude_id=exclude_id))
                except NoKnownTerms:
                    pass
        if not groups:
            raise NoKnownTerms("Không nhận ra từ phù hợp trong kho gốc hoặc tài liệu đã upload.")
        candidates = self._merge_ranked(groups, RRF_DEPTH * len(groups))
        if intent.focus() or intent.excluded:
            for row in candidates:
                document = self._documents[row["id"]]
                bonus = intent.bonus(document, document["abstract"])
                row["relevance_score"] = round(row["similarity"] + bonus, 6)
            candidates.sort(key=lambda row: (-row["relevance_score"], row["id"]))
        return candidates

    def _semantic_search(self, intent, keyword, k, category, exclude_id):
        text = intent.text
        # Existing test doubles expose search only; production indexes share an encoder.
        if not hasattr(self.dense_index, "encoder"):
            return self.dense_index.search(text, k=k, category=category, exclude_id=exclude_id)
        focus = intent.focus()
        dense_query = f"{text} {focus}" if intent.topics and focus not in text.casefold() else text
        vector = self.dense_index.encoder.encode([dense_query])[0]
        base = self.dense_index.rank(vector, RRF_DEPTH, category, exclude_id)
        uploaded = self.upload_dense_index.search(text, k=RRF_DEPTH, category=category,
                                                  exclude_id=exclude_id, query_vector=vector) if self.upload_dense_index else []
        for sparse, dense in ((self.index, self.dense_index), (self.upload_index, self.upload_dense_index)):
            if sparse is None or dense is None:
                continue
            identifiers = {row["id"] for row in keyword if row["id"] in sparse.documents}
            if not identifiers:
                continue
            if dense is self.dense_index:
                base.extend(dense.rank(vector, len(identifiers), category, exclude_id, allowed_ids=identifiers))
            else:
                uploaded.extend(dense.search(text, k=RRF_DEPTH, category=category,
                                             exclude_id=exclude_id, allowed_ids=identifiers, query_vector=vector))
        candidates = self._merge_ranked((base, uploaded), RRF_DEPTH * 4)
        for row in candidates:
            document = self._documents[row["id"]]
            bonus = intent.bonus(document, row["match"]["text"])
            relevance = semantic_relevance(text, row, document)
            if intent.topics and intent.purposes:
                relevance = max(relevance, semantic_relevance(focus, row, document))
            row["relevance_score"] = round(relevance + bonus, 6)
        return sorted(candidates, key=lambda row: (-row["relevance_score"], row["id"]))[:k]

    def metadata(self):
        source = next(iter(self.index.documents.values()), {})
        return {
            "documents": len(self._documents),
            "base_documents": len(self.index.documents),
            "uploaded_documents": len(self._documents) - len(self.index.documents),
            "uploads": self.upload_store.list(),
            "upload": {
                "ready": True,
                "formats": ["txt", "md", "csv", "json", "jsonl", "pdf"],
                "max_file_bytes": 5_000_000,
            },
            "categories": [{"id": key, "name": value} for key, value in sorted(self.index.category_names.items())],
            "language": self.language,
            "query_languages": ["vi"],
            "source": source.get("source"),
            "source_url": source.get("url"),
            "license": source.get("license"),
            "snapshot_created_at": self.snapshot_created_at,
            "index_updated_at": {
                "keyword": self.keyword_updated_at,
                "semantic": self.dense_index.metadata.get("built_at_utc") if self.dense_index is not None else None,
            },
            "search_modes": [mode for mode in METHODS if mode not in DENSE_METHODS or self.dense_index is not None],
            "classification_metrics": self.bundle["metadata"].get("test_metrics", {}),
            "rag": {
                "ready": True,
                "default_generator": "ollama" if self.rag_generator.ollama_configured else "extractive",
                "generators": ["extractive", *(("ollama",) if self.rag_generator.ollama_configured else ())],
                "ollama_configured": self.rag_generator.ollama_configured,
            },
        }

    def search(self, query, k=5, category=None, exclude_id=None, language="auto", mode="knn"):
        if mode not in METHODS:
            raise ValueError("Chế độ tìm kiếm không hợp lệ.")
        if mode in DENSE_METHODS and self.dense_index is None:
            raise SearchModeUnavailable("Chưa có chỉ mục ngữ nghĩa. Có thể dùng chế độ Từ khóa.")
        started = perf_counter()
        search_query = prepare_query(query, language)
        intent = analyze_query(search_query) if mode != "knn" and exclude_id is None else QueryIntent(search_query)
        try:
            prediction = predict_category(self.bundle, intent.text)
        except ValueError:
            prediction = None
        if mode == "knn":
            if category == "predicted":
                if prediction is None:
                    raise ValueError("Naive Bayes chưa xác định được chuyên mục. Hãy chọn Tất cả chuyên mục.")
                category = prediction["category"]
            results = self.index.search(search_query, k=k, category=category, exclude_id=exclude_id, explain=True)
        else:
            SearchIndex.validate(search_query, k, category, self.index.category_names)
            try:
                keyword = self._keyword_candidates(intent, category, exclude_id)
            except NoKnownTerms:
                if mode == "keyword":
                    raise
                keyword = []
            if mode == "keyword":
                results = keyword[:k]
            elif mode == "semantic":
                results = self._semantic_search(intent, keyword, k, category, exclude_id)
            else:
                semantic = self._semantic_search(intent, keyword, RRF_DEPTH, category, exclude_id)
                results = fuse(keyword[:RRF_DEPTH], semantic, k)
        return {
            "query": query, "prediction": prediction, "results": results,
            "search_query": search_query, "mode": mode,
            "query_analysis": intent.as_dict(),
            "count": len(results), "category_filter": category,
            "elapsed_ms": round((perf_counter() - started) * 1000, 2),
        }

    def document(self, doc_id):
        if doc_id not in self._documents:
            raise KeyError("Không tìm thấy tài liệu.")
        row = self._documents[doc_id]
        return {**row, "category_vi": self.index.category_names[row["category"]]}

    def answer(self, query, k=5, category=None, language="auto", mode=None, generator="auto"):
        if type(k) is not int or not 1 <= k <= 8:
            raise ValueError("RAG sử dụng từ 1 đến 8 nguồn.")
        retrieval_mode = mode or ("hybrid" if self.dense_index is not None else "keyword")
        started = perf_counter()
        try:
            retrieval = self.search(query, k=k, category=category, language=language, mode=retrieval_mode)
        except NoKnownTerms:
            text = prepare_query(query, language)
            retrieval = {"query": query, "search_query": text, "mode": retrieval_mode,
                         "prediction": None, "results": [], "count": 0, "category_filter": category,
                         "query_analysis": analyze_query(text).as_dict(), "elapsed_ms": round((perf_counter() - started) * 1000, 2)}
        evidence = build_evidence(retrieval["results"], self._documents, self.index.category_names)
        generated = self.rag_generator.generate(retrieval["search_query"], evidence, requested=generator)
        cited = {int(n) for n in CITATION.findall(generated.text)}
        passages = {p["number"]: p["excerpt"] for p in generated.passages if p["number"] in cited}
        for item in evidence:
            if item["number"] in passages:
                item["passage"] = passages[item["number"]]
        return {
            "query": query,
            "search_query": retrieval["search_query"],
            "answer": generated.text,
            "abstained": generated.used == "none",
            "cited_numbers": sorted(cited),
            "citations": evidence if cited else [],
            "retrieval": retrieval,
            "generator": {
                "requested": generator,
                "used": generated.used,
                "model": generated.model,
                "fallback_reason": generated.fallback_reason,
            },
            "disclaimer": DISCLAIMER,
            "elapsed_ms": round((perf_counter() - started) * 1000, 2),
        }

    def similar(self, doc_id, k=5, mode="knn"):
        row = self.document(doc_id)
        return self.search(row["abstract"], k=k, exclude_id=doc_id, language=self.language, mode=mode)

    def import_upload(self, filename, encoded_content, category=None):
        if not isinstance(encoded_content, str):
            raise ValueError("Thiếu nội dung tệp dạng base64.")
        try:
            content = base64.b64decode(encoded_content, validate=True)
        except (binascii.Error, ValueError) as exc:
            raise ValueError("Nội dung base64 không hợp lệ.") from exc
        with self.upload_lock:
            result = self.upload_store.add(
                filename, content, category, self.index.category_names,
                lambda text: predict_category(self.bundle, text),
            )
            try:
                self._refresh_upload_index()
            except Exception:
                self.upload_store.delete(result["upload_id"])
                raise
        return {
            **result,
            "uploaded_documents": len(self._documents) - len(self.index.documents),
            "documents": len(self._documents),
        }

    def list_uploads(self):
        return {
            "uploads": self.upload_store.list(),
            "uploaded_documents": len(self._documents) - len(self.index.documents),
        }

    def delete_upload(self, upload_id):
        if not isinstance(upload_id, str) or not upload_id.startswith("UPL_"):
            raise ValueError("Mã upload không hợp lệ.")
        with self.upload_lock:
            deleted = self.upload_store.delete(upload_id)
            self._refresh_upload_index()
        return {
            "upload_id": upload_id,
            "deleted_chunks": deleted,
            "uploaded_documents": len(self._documents) - len(self.index.documents),
            "documents": len(self._documents),
        }
