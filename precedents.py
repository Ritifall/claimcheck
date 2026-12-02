"""Find past ASCI decisions most similar to a new claim (simple TF-IDF, no extra libraries)."""
import csv, math, re
from collections import Counter

STOP = set("a an the of and or for to in on with is are be by our your you we it this that as at from".split())


def tokens(text):
    return [w for w in re.findall(r"[a-z0-9%]+", text.lower()) if w not in STOP]


class PrecedentIndex:
    def __init__(self, rows):
        self.rows = rows
        self.docs = [Counter(tokens(r["claim_text"])) for r in rows]
        df = Counter(w for d in self.docs for w in d)
        n = max(len(rows), 1)
        self.idf = {w: math.log((n + 1) / (c + 1)) + 1 for w, c in df.items()}
        self.vecs = [self._vec(d) for d in self.docs]

    def _vec(self, counts):
        v = {w: c * self.idf.get(w, 1.0) for w, c in counts.items()}
        norm = math.sqrt(sum(x * x for x in v.values())) or 1.0
        return {w: x / norm for w, x in v.items()}

    def search(self, text, k=3, min_score=0.15):
        q = self._vec(Counter(tokens(text)))
        scored = [(sum(q.get(w, 0) * x for w, x in v.items()), r) for v, r in zip(self.vecs, self.rows)]
        scored.sort(key=lambda s: -s[0])
        return [dict(r, similarity=round(s, 2)) for s, r in scored[:k] if s >= min_score]


def load(path):
    with open(path, encoding="utf-8") as f:
        return list(csv.DictReader(f))
