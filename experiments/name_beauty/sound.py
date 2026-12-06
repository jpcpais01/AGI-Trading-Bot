"""Sound-only models: every word is first turned into its pronunciation (ARPAbet phonemes with stress, via the CMU
pronouncing dictionary and g2p_en's neural guesser for unknown words), and the model only ever sees those sounds.

Features: phoneme 1-3 grams (with and without stress marks, word edges included) plus phonological shape
(share of vowels, stops, fricatives, nasals, liquids, glides, sibilants, voicing, vowel height and backness,
syllables, stress position, clusters, open syllables). Logistic regression, chosen over a small neural net by
10-fold cross-validated AUC.
"""
import json, re
from pathlib import Path
import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import roc_auc_score
from sklearn.model_selection import StratifiedKFold, cross_val_predict
from sklearn.neural_network import MLPClassifier
from sklearn.pipeline import make_pipeline, make_union
from sklearn.preprocessing import FunctionTransformer, StandardScaler

D = Path(__file__).parent / "data"; CACHE = D / "broad" / "g2p_cache.json"
_g2p, _cache = None, None


def phones(word):
    global _g2p, _cache
    if _cache is None:
        _cache = json.load(open(CACHE)) if CACHE.exists() else {}
    if word not in _cache:
        if _g2p is None:
            from g2p_en import G2p
            _g2p = G2p()
        _cache[word] = [p for p in _g2p(word) if re.fullmatch(r"[A-Z]+[012]?", p)]
    return _cache[word]


def save_cache():
    if _cache is not None:
        json.dump(_cache, open(CACHE, "w"))


VOW = {"AA", "AE", "AH", "AO", "AW", "AY", "EH", "ER", "EY", "IH", "IY", "OW", "OY", "UH", "UW"}
CLS = {"stop_vl": {"P", "T", "K"}, "stop_vd": {"B", "D", "G"}, "fric_vl": {"F", "TH", "S", "SH", "HH"},
       "fric_vd": {"V", "DH", "Z", "ZH"}, "affric": {"CH", "JH"}, "nasal": {"M", "N", "NG"}, "liquid": {"L", "R"},
       "glide": {"W", "Y"}, "sibil": {"S", "Z", "SH", "ZH", "CH", "JH"}, "hi_front": {"IY", "IH"},
       "mid_front": {"EY", "EH"}, "low": {"AE", "AA"}, "back_round": {"UW", "UH", "OW", "AO"},
       "central": {"AH", "ER"}, "diph": {"AY", "AW", "OY"}}


def base(p):
    return p.rstrip("012")


def shape(ph):
    b = [base(p) for p in ph] or ["AH"]
    n = len(b); v = [i for i, p in enumerate(b) if p in VOW]
    stress = [i for i, p in enumerate(ph) if p.endswith("1")]
    cl, run = 0, 0
    for p in b:
        run = 0 if p in VOW else run + 1; cl = max(cl, run)
    opn = sum(1 for i in v if i + 1 >= n or b[i + 1] in VOW or (i + 2 < n and b[i + 2] in VOW)) / max(len(v), 1)
    f = [n, len(v), len(v) / n, cl, opn, b[-1] in VOW, b[0] in VOW,
         (v.index(stress[0]) if stress and stress[0] in v else 0), (stress[0] == v[-1]) if stress and v else 0,
         sum(p.endswith("0") for p in ph) / max(len(v), 1)]
    f += [sum(p in s for p in b) / n for s in CLS.values()]
    f += [sum(p in (CLS["stop_vd"] | CLS["fric_vd"] | CLS["nasal"] | CLS["liquid"] | CLS["glide"] | VOW)
              for p in b) / n]
    return f


def ngrams(ph):
    toks = ["<"] + ph + [">"]; plain = ["<"] + [base(p) for p in ph] + [">"]
    out = []
    for seq, tag in ((toks, "s"), (plain, "p")):
        for k in (1, 2, 3):
            out += [tag + "_".join(seq[i:i + k]) for i in range(len(seq) - k + 1)]
    return out


def featurize_words(words):
    return [phones(w) for w in words]


def model(kind="logistic"):
    ng = TfidfVectorizer(analyzer=ngrams, sublinear_tf=True, min_df=2)
    sh = make_pipeline(FunctionTransformer(lambda X: np.array([shape(p) for p in X], dtype=float)), StandardScaler())
    feats = make_union(ng, sh)
    if kind == "logistic":
        return make_pipeline(feats, LogisticRegression(C=2, max_iter=5000))
    if kind == "shape":
        return make_pipeline(sh, LogisticRegression(C=1, max_iter=5000))
    return make_pipeline(feats, MLPClassifier(hidden_layer_sizes=(64,), alpha=1e-2, max_iter=800,
                                              early_stopping=True, random_state=0))


def fit_scale(pos, neg, verbose=True):
    pos, neg = list(dict.fromkeys(pos)), list(dict.fromkeys(neg))
    both = set(pos) & set(neg)
    pos, neg = [w for w in pos if w not in both], [w for w in neg if w not in both]
    words = pos + neg; y = np.array([1] * len(pos) + [0] * len(neg))
    X = featurize_words(words); save_cache()
    Xo = np.empty(len(X), dtype=object); Xo[:] = X
    cv = StratifiedKFold(10, shuffle=True, random_state=0)
    res = {}
    for kind in ("logistic", "shape", "mlp"):
        p = cross_val_predict(model(kind), Xo, y, cv=cv, method="predict_proba")[:, 1]
        res[kind] = roc_auc_score(y, p)
    best = max(("logistic", "mlp"), key=res.get)
    m = model(best).fit(Xo, y)
    if verbose:
        print(f"   {len(pos)} vs {len(neg)} words | CV AUC: sounds+logistic {res['logistic']:.3f}, "
              f"sounds+neural net {res['mlp']:.3f}, sound shape only {res['shape']:.3f} -> {best}")
    return m, res, best


def score_said(m, said):
    ws = said.split()
    ph = featurize_words(ws)
    Xo = np.empty(len(ph), dtype=object); Xo[:] = ph
    p = np.clip(m.predict_proba(Xo)[:, 1], 1e-4, 1 - 1e-4)
    w = np.array([max(len(x), 1) for x in ph], dtype=float)
    return float((np.log(p / (1 - p)) * w).sum() / w.sum())
