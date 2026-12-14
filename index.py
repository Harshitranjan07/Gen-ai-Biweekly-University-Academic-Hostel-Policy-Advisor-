"""Local, corpus-trained embeddings and persistent Chroma retrieval."""
import hashlib
import re
from pathlib import Path

import chromadb
import numpy as np
from chromadb.config import Settings
from pypdf import PdfReader
from sklearn.decomposition import TruncatedSVD
from sklearn.feature_extraction.text import CountVectorizer, TfidfTransformer
from sklearn.preprocessing import normalize

ROOT = Path(__file__).resolve().parent
PDF = ROOT / "data" / "mirai_academic_and_hostel_handbook_50p.pdf"
STORE = ROOT / ".chroma"
SHA256 = "cef40306bef214e7f3b5e2a82f19a33f9993b8be226072611bce3c9a5ae3a456"
COLLECTION = "mirai-v1-" + SHA256[:16]


def sentences(text):
    # Keep "Rs. 100" and decimal percentages intact.
    return re.split(r"(?<!Rs\.)(?<=\.)\s+(?=[A-Z])", text)


def chunks():
    reader = PdfReader(PDF)
    for page, sheet in enumerate(reader.pages, 1):
        text = sheet.extract_text()
        body = re.split(r"={5,}", text, maxsplit=1)[1]
        body = re.split(r"Operational Compliance Note|Page \d+ of 50 \|", body)[0]
        body = " ".join(body.split())
        # The attendance table is one sentence unit, including all tier rows.
        window = []
        for unit in sentences(body):
            if len(window) > 1 and len(" ".join(window + [unit]).split()) > 140:
                yield page, " ".join(window)
                window = window[-1:]
            window.append(unit)
        if window:
            yield page, " ".join(window)


def vectorizer(vocabulary=None):
    return CountVectorizer(stop_words="english", ngram_range=(1, 2), vocabulary=vocabulary)


class Index:
    def __init__(self, directory=STORE):
        if not PDF.is_file():
            raise FileNotFoundError(f"Place the assigned handbook at {PDF}")
        if hashlib.sha256(PDF.read_bytes()).hexdigest() != SHA256:
            raise ValueError("This file does not match the assigned handbook.")
        self.client = chromadb.PersistentClient(
            path=str(directory), settings=Settings(anonymized_telemetry=False)
        )
        self.collection = self.client.get_or_create_collection(
            COLLECTION, embedding_function=None, metadata={"hnsw:space": "cosine"}
        )
        model = directory / (COLLECTION + ".npz")
        if model.exists():
            with np.load(model, allow_pickle=False) as saved:
                if self.collection.count() == int(saved["size"]):
                    self.words = vectorizer(saved["terms"].tolist())
                    self.projection = saved["projection"]
                    return
        self.build(model)

    def build(self, model):
        pages, texts = zip(*chunks())
        self.words = vectorizer()
        counts = self.words.fit_transform(texts)
        weights = TfidfTransformer(norm=None).fit(counts)
        tfidf = weights.transform(counts)
        # Learn latent semantic axes from this PDF only. Fold IDF into the
        # projection so queries and chunks use exactly the same transformation.
        svd = TruncatedSVD(n_components=48, random_state=42).fit(normalize(tfidf))
        self.projection = weights.idf_[:, None] * svd.components_.T
        vectors = normalize(counts @ self.projection)
        self.collection.upsert(
            ids=[f"p{p}-c{i}" for i, p in enumerate(pages)],
            documents=list(texts), metadatas=[{"page": p} for p in pages],
            embeddings=vectors.tolist(),
        )
        np.savez_compressed(model, terms=self.words.get_feature_names_out().astype(str),
                            projection=self.projection, size=len(texts))

    def search(self, question):
        vector = self.words.transform([question]) @ self.projection
        if not np.any(vector):
            return []
        rows = self.collection.query(
            query_embeddings=normalize(vector).tolist(), n_results=6,
            include=["documents", "metadatas", "distances"],
        )
        return [(doc, meta["page"], 1 - distance) for doc, meta, distance in zip(
            rows["documents"][0], rows["metadatas"][0], rows["distances"][0]
        )]
