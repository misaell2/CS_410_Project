"""SentenceTransformers embeddings with a corpus/model-keyed on-disk cache."""
import hashlib
import json
import logging
import tempfile
from pathlib import Path
import numpy as np
from .bm25 import ranked


class SemanticSearch:
    def __init__(self, records: list[dict], model_name: str, cache_dir: str | Path,
                 revision: str | None = None, batch_size: int = 32, encoder=None):
        self.records = records
        self.model_name = model_name
        self.revision = revision
        self.batch_size = batch_size
        self._encoder = encoder
        signature = {"version": 1, "model": model_name, "revision": revision,
                     "documents": [(r["accession"], r["search_text"]) for r in records]}
        key = hashlib.sha256(json.dumps(signature, sort_keys=True).encode()).hexdigest()
        self.cache_path = Path(cache_dir) / f"{key}.npy"
        self.embeddings = None

    @property
    def encoder(self):
        if self._encoder is None:
            try:
                from sentence_transformers import SentenceTransformer
            except ImportError as error:
                raise RuntimeError('Install semantic dependencies: pip install -e ".[semantic]"') from error
            self._encoder = SentenceTransformer(self.model_name, revision=self.revision)
        return self._encoder

    def build_index(self) -> None:
        """Load or compute normalized document embeddings once per corpus/model."""
        if self.embeddings is not None or not self.records:
            return
        if self.cache_path.exists():
            logging.info("Loading embeddings from %s", self.cache_path)
            self.embeddings = np.load(self.cache_path, allow_pickle=False)
            if self.embeddings.ndim != 2 or self.embeddings.shape[0] != len(self.records):
                raise ValueError("Invalid embedding cache; delete the affected .npy file and retry")
        else:
            self.embeddings = self.encoder.encode(
                [r["search_text"] for r in self.records], batch_size=self.batch_size,
                normalize_embeddings=True, convert_to_numpy=True, show_progress_bar=False)
            self.cache_path.parent.mkdir(parents=True, exist_ok=True)
            with tempfile.NamedTemporaryFile(dir=self.cache_path.parent, suffix=".npy", delete=False) as tmp:
                np.save(tmp, self.embeddings, allow_pickle=False)
                temporary = Path(tmp.name)
            temporary.replace(self.cache_path)
            logging.info("Cached %d embeddings", len(self.records))

    def search(self, query: str, top_k: int = 10) -> list[dict]:
        if not query.strip():
            raise ValueError("query must not be blank")
        if top_k < 1:
            raise ValueError("top_k must be positive")
        if not self.records:
            return []
        self.build_index()
        vector = self.encoder.encode([query], normalize_embeddings=True, convert_to_numpy=True,
                                     show_progress_bar=False)[0]
        return ranked(self.records, self.embeddings @ vector, top_k)
