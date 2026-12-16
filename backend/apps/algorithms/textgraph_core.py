"""Pure scoring functions of the paper-2 model (text + personalized PageRank). No Django, no network.

Mirrors the experiment code (thesis/scripts/v2/scef2lib.py, thesis/stage9/run_rel.py):
- RRF depth 1000, k = 60, ranks from 1: 1 / (60 + r); ties broken by node index.
- PPR r <- (1 - a) (P r + dangling mass * u) + a u, a = 0.15, 20 iterations, P column-normalized by degree,
  undirected edges.
- restart u = lam_n * uniform(top-10 text) + (1 - lam_n) * sum w_s e_s / sum w_s, lam_n = c / (n + c), c = 3.
- text channel T = (RRF(BM25) + RRF(bge cosine)) / 2 over all candidates (BM25 alone when no embedding model).
- score = T + b * RRF(PPR over reachable candidates), b = 1.7764.
- seed reliability w_s = p_s from the stage-9 logistic model "lr-all" (gamma 1, the paper's "Ours"); "lr-loo"
  when embeddings are unavailable (f_text and f_ss need them).
"""

import math
import re

import numpy as np

ALPHA, ITERATIONS, RRF_K, DEPTH = 0.15, 20, 60, 1000
C_LAMBDA, B_GRAPH = 3.0, 1.7764
# Reliability: stage-9 logistic models (thesis/stage9/lr.json), trained on MasterSet seeds.
LR_ALL = {
    "b0": 9.319256575144534,
    "f_text": -0.3016744612414497,
    "f_loo": 0.8152071507812836,
    "f_ss": -4.729653782731531,
    "logn": -0.4263958440973911,
}
LR_LOO = {"b0": 5.73924780182871, "f_loo": 0.6272281154757007, "logn": -0.31741635493510495}

STOP = set(
    "a about above after again against all also am an and any are as at be because been before being below between "
    "both but by can could did do does doing down during each few for from further had has have having he her here "
    "hers him his how i if in into is it its itself just me more most my no nor not now of off on once only or other "
    "our ours out over own same she should so some such than that the their them then there these they this those "
    "through to too under until up very was we were what when where which while who whom why will with you your "
    "using based paper propose proposed show results approach method methods study new".split()
)


def tokenize(text: str) -> list[str]:
    return [t for t in re.findall(r"[a-z0-9]+", (text or "").lower()) if len(t) > 1 and t not in STOP]


def bm25(query: str, docs: list[str], k1: float = 1.5, b: float = 0.75) -> np.ndarray:
    """Lucene-variant BM25 of one query against docs (title + abstract). Docs with no shared term score 0."""
    toks = [tokenize(d) for d in docs]
    n = len(toks)
    out = np.zeros(n)
    if not n:
        return out
    avgdl = max(1e-9, sum(len(t) for t in toks) / n)
    df: dict[str, int] = {}
    for t in toks:
        for w in set(t):
            df[w] = df.get(w, 0) + 1
    q = set(tokenize(query))
    for i, t in enumerate(toks):
        if not t:
            continue
        tf: dict[str, int] = {}
        for w in t:
            if w in q:
                tf[w] = tf.get(w, 0) + 1
        dl = len(t)
        s = 0.0
        for w, f in tf.items():
            idf = math.log(1 + (n - df[w] + 0.5) / (df[w] + 0.5))
            s += idf * f * (k1 + 1) / (f + k1 * (1 - b + b * dl / avgdl))
        out[i] = s
    return out


def rank_order(score: np.ndarray, mask: np.ndarray, depth: int = DEPTH, positive_only: bool = False) -> np.ndarray:
    """Indices of masked entries by (-score, index); optionally only score > 0."""
    ok = mask & np.isfinite(score)
    if positive_only:
        ok &= score > 0
    idx = np.flatnonzero(ok)
    order = idx[np.lexsort((idx, -score[idx]))]
    return order[:depth]


def rrf(score: np.ndarray, mask: np.ndarray, positive_only: bool = False) -> np.ndarray:
    v = np.zeros(len(score))
    order = rank_order(score, mask, positive_only=positive_only)
    v[order] = 1.0 / (RRF_K + 1 + np.arange(len(order)))
    return v


class Graph:
    """Undirected graph on nodes 0..N-1, column-stochastic transition by degree."""

    def __init__(self, n: int, edges: set[tuple[int, int]]):
        self.n = n
        src, dst = [], []
        for a, b in edges:
            if a != b:
                src += [a, b]
                dst += [b, a]
        self.src, self.dst = np.array(src, dtype=np.int64), np.array(dst, dtype=np.int64)
        self.deg = np.bincount(self.src, minlength=n).astype(float)
        self.dangling = self.deg == 0
        self.w = 1.0 / np.maximum(self.deg[self.src], 1) if len(self.src) else np.zeros(0)
        self.edges = len(src) // 2

    def ppr(self, restart: np.ndarray) -> np.ndarray:
        e = restart.astype(float)
        r = e.copy()
        for _ in range(ITERATIONS):
            pr = np.zeros(self.n)
            if len(self.src):
                np.add.at(pr, self.dst, self.w * r[self.src])
            r = (1 - ALPHA) * (pr + r[self.dangling].sum() * e) + ALPHA * e
        return r


def lam(n: int) -> float:
    return C_LAMBDA / (n + C_LAMBDA)


def reliability(f_loo: float, n: int, f_text: float | None = None, f_ss: float | None = None) -> float:
    """lr-all when f_text and f_ss are given, else lr-loo."""
    if f_text is not None and f_ss is not None:
        c = LR_ALL
        z = c["b0"] + c["f_text"] * f_text + c["f_loo"] * f_loo + c["f_ss"] * f_ss + c["logn"] * math.log(n)
    else:
        z = LR_LOO["b0"] + LR_LOO["f_loo"] * f_loo + LR_LOO["logn"] * math.log(n)
    return 1 / (1 + math.exp(-z))


def text_channel(bm: np.ndarray, dense: np.ndarray | None, mask: np.ndarray) -> np.ndarray:
    """T over the masked nodes: mean of the two RRF lists, or RRF(BM25) alone without a dense score."""
    if dense is None:
        return rrf(bm, mask)
    return (rrf(bm, mask) + rrf(dense, mask)) / 2


def text_rank_feature(t_all: np.ndarray, mask: np.ndarray, s: int) -> float:
    """f_text = -ln(rank of seed s in T over all candidates incl. seeds; 2000 when beyond depth 1000)."""
    order = rank_order(t_all, mask)
    hit = np.flatnonzero(order == s)
    return -math.log(int(hit[0]) + 1 if len(hit) else 2000)


def seed_similarity_feature(vecs: np.ndarray, s_pos: int) -> float:
    """f_ss = mean cosine of seed s to the other seeds (unit vectors)."""
    others = [i for i in range(len(vecs)) if i != s_pos]
    return float(np.mean(vecs[others] @ vecs[s_pos]))


def score(
    t: np.ndarray | None,
    g: Graph,
    candidates: np.ndarray,
    seeds: list[int],
    weights: list[float] | None = None,
) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Returns (final score, text term, PPR vector). `t` is the text channel over `candidates` (see text_channel),
    or None when there is no project text. `candidates` already excludes seeds and the user's library."""
    if t is None:
        t = np.zeros(g.n)
        top10 = np.zeros(0, dtype=np.int64)
    else:
        top10 = rank_order(t, candidates, depth=10)
    n = len(seeds)
    u = np.zeros(g.n)
    lam_n = lam(n) if len(top10) else 0.0
    if len(top10):
        u[top10] += lam_n / len(top10)
    if n:
        w = np.maximum(np.array(weights if weights is not None else [1.0] * n, dtype=float), 1e-12)
        np.add.at(u, np.array(seeds), (1 - lam_n) * w / w.sum())
    if u.sum() == 0:
        return t, t, np.zeros(g.n)
    r = g.ppr(u / u.sum())
    return t + B_GRAPH * rrf(r, candidates, positive_only=True), t, r


def loo_feature(g: Graph, seeds: list[int], s_pos: int, single: dict[int, np.ndarray], candidates: np.ndarray) -> float:
    """f_loo = -ln(rank of seed s in PPR restarted uniformly from the other seeds); PPR is linear in u."""
    s = seeds[s_pos]
    others = [x for i, x in enumerate(seeds) if i != s_pos]
    v = sum(single[x] for x in others) / len(others)
    if v[s] <= 0:
        return -math.log(50000)
    mask = candidates.copy()
    mask[s] = True
    rank = 1 + int((v[mask] > v[s]).sum())
    return -math.log(rank)
