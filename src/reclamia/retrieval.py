"""Recherche dans les politiques de l'entreprise (RAG léger : TF-IDF sur des passages découpés par section).

Chaque passage porte un identifiant citable « DOC#section » (ex. POL-LIVRAISON#retard) et les métadonnées du
document (titre, version, date). Le moteur de décision cite ces identifiants ; le rédacteur les utilise comme contexte.
"""
from __future__ import annotations

import re
from functools import lru_cache

from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

from .config import settings
from .utils import normalize


def _parse(path) -> list[dict]:
    raw = path.read_text(encoding="utf-8")
    meta = {}
    m = re.match(r"---\n(.*?)\n---\n", raw, flags=re.S)
    if m:
        for line in m.group(1).splitlines():
            k, _, v = line.partition(":")
            meta[k.strip()] = v.strip()
        raw = raw[m.end():]
    chunks = []
    for part in re.split(r"\n(?=## )", raw):
        if not part.startswith("## "):
            continue
        section, _, body = part[3:].partition("\n")
        chunks.append({"id": f"{meta['id']}#{section.strip()}", "doc": meta["id"], "titre": meta.get("titre", ""),
                       "version": meta.get("version", ""), "date": meta.get("date", ""), "texte": body.strip()})
    return chunks


class PolicyIndex:
    def __init__(self, folder=None):
        folder = folder or settings.data_dir / "policies"
        self.chunks = [c for p in sorted(folder.glob("*.md")) for c in _parse(p)]
        self.by_id = {c["id"]: c for c in self.chunks}
        self.vectorizer = TfidfVectorizer(ngram_range=(1, 2), sublinear_tf=True)
        self.matrix = self.vectorizer.fit_transform([normalize(c["titre"] + " " + c["id"] + " " + c["texte"])
                                                     for c in self.chunks])

    def search(self, query: str, k: int = 3) -> list[dict]:
        scores = cosine_similarity(self.vectorizer.transform([normalize(query)]), self.matrix)[0]
        best = scores.argsort()[::-1][:k]
        return [{**self.chunks[i], "score": round(float(scores[i]), 3)} for i in best if scores[i] > 0]

    def get(self, ref: str) -> dict | None:
        return self.by_id.get(ref)


@lru_cache(maxsize=1)
def get_index() -> PolicyIndex:
    return PolicyIndex()
