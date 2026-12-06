"""A small sound-only model of word beauty, trained on a blind agent's word lists, used to score company names.

The lists (data/words_beautiful.txt, data/words_ugly.txt) came from a fresh agent that was told nothing about
stocks, companies or this project (no project files in its context): "the 1,000 most beautiful-sounding and the
1,000 ugliest-sounding words in the world, judged by sound alone". The model sees only letters (character
n-grams with word edges, plus simple sound features: vowels, liquids, nasals, plosives, clusters, syllables), never
meanings, and it is picked by 10-fold cross-validated AUC on the words themselves.
"""
import re
from pathlib import Path
import numpy as np, pandas as pd
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import roc_auc_score
from sklearn.model_selection import StratifiedKFold, cross_val_predict
from sklearn.neural_network import MLPClassifier
from sklearn.pipeline import make_pipeline, make_union
from sklearn.preprocessing import FunctionTransformer, StandardScaler

H = Path(__file__).parent
D = H / "data"
LETTER = dict(a="ay", b="bee", c="see", d="dee", e="ee", f="ef", g="jee", h="aitch", i="eye", j="jay", k="kay",
              l="el", m="em", n="en", o="oh", p="pee", q="cue", r="ar", s="ess", t="tee", u="you", v="vee",
              w="doubleyou", x="ex", y="why", z="zee")
DIGIT = dict(zip("0123456789", "zero one two three four five six seven eight nine".split()))


def load(path):
    w = [x.strip().lower() for x in open(path) if x.strip()]
    return list(dict.fromkeys(x for x in w if re.fullmatch(r"[a-z]+", x)))


def words():
    b, u = load(D / "words_beautiful.txt"), load(D / "words_ugly.txt")
    both = set(b) & set(u)
    b, u = [x for x in b if x not in both], [x for x in u if x not in both]
    X = np.array(b + u); y = np.array([1] * len(b) + [0] * len(u))
    return X, y


V, LIQ, NAS, PLO, FRI, SIB = set("aeiouy"), set("lr"), set("mn"), set("pbtdkgcq"), set("fvhx"), set("sz")


def sound_feats(ws):
    rows = []
    for w in ws:
        n = len(w); vg = re.findall(r"[aeiouy]+", w); cl = re.findall(r"[^aeiouy]+", w)
        rows.append([
            n, len(vg), sum(c in V for c in w) / n, sum(c in LIQ for c in w) / n, sum(c in NAS for c in w) / n,
            sum(c in PLO for c in w) / n, sum(c in FRI for c in w) / n, sum(c in SIB for c in w) / n,
            max((len(c) for c in cl), default=0), w[-1] in V, w[0] in V, w[-1] in PLO,
            len(re.findall(r"(.)\1", w)), sum(c in "kgxzq" for c in w) / n, len(re.findall(r"[aeiouy][^aeiouy]?(?=[aeiouy]|$)", w)) / max(len(vg), 1),
        ])
    return np.array(rows, dtype=float)


def models():
    ngr = lambda: TfidfVectorizer(analyzer="char_wb", ngram_range=(1, 4), sublinear_tf=True, min_df=2)
    snd = lambda: make_pipeline(FunctionTransformer(sound_feats), StandardScaler())
    return {
        "letters (char 1-4 grams) + logistic": make_pipeline(ngr(), LogisticRegression(C=4, max_iter=4000)),
        "sound features + logistic": make_pipeline(snd(), LogisticRegression(C=1, max_iter=4000)),
        "letters + sound + logistic": make_pipeline(make_union(ngr(), snd()), LogisticRegression(C=4, max_iter=4000)),
        "letters + sound + small neural net": make_pipeline(make_union(ngr(), snd()), MLPClassifier(
            hidden_layer_sizes=(32,), alpha=1e-2, max_iter=600, early_stopping=True, random_state=0)),
    }


def pick_model(X, y, verbose=True):
    cv = StratifiedKFold(10, shuffle=True, random_state=0)
    res = {}
    for name, m in models().items():
        p = cross_val_predict(m, X, y, cv=cv, method="predict_proba")[:, 1]
        res[name] = roc_auc_score(y, p)
        if verbose:
            print(f"  10-fold CV AUC {res[name]:.3f}  accuracy {((p > .5) == y).mean():.3f}  {name}")
    best = max(res, key=res.get)
    m = models()[best].fit(X, y)
    return best, res, m


def spoken(name):
    """How a name is said, as words: acronyms become letter names (IBM -> eye bee em), & -> and."""
    name = name.replace("&", " and ").replace("'", "").replace("-", " ").replace(".", "")
    out = []
    for tok in name.split():
        if any(ch.isdigit() for ch in tok):
            out += [DIGIT[c] if c.isdigit() else LETTER[c.lower()] for c in tok]
        elif tok.isupper() and len(tok) <= 4:
            out += [LETTER[c.lower()] for c in tok]
        else:
            out.append(tok.lower())
    return out


def name_score(model, name):
    ws = spoken(name)
    p = np.clip(model.predict_proba(np.array(ws))[:, 1], 1e-4, 1 - 1e-4)
    s = np.log(p / (1 - p))                                   # log-odds "beautiful vs ugly", per word
    w = np.array([len(x) for x in ws], dtype=float)
    return float((s * w).sum() / w.sum())                     # letter-weighted mean over the words said


if __name__ == "__main__":
    X, y = words()
    print(f"words: {int(y.sum())} beautiful, {int((1 - y).sum())} ugly")
    best, res, m = pick_model(X, y)
    print("picked:", best)
    names = pd.read_csv(H / "names.csv")
    names["spoken"] = names["common"].map(lambda s: " ".join(spoken(s)))
    names["score"] = names["common"].map(lambda s: name_score(m, s))
    names["score_listed"] = names["listed"].map(lambda s: name_score(m, s))
    names.to_csv(D / "name_scores.csv", index=False)
    print(names.sort_values("score", ascending=False)[["ticker", "common", "spoken", "score"]].to_string(index=False))
