"""E12 (addendum 4): Test B against the check window, same pipeline. The difference in beta and in the favourite's
return per $1 (Test B minus check), 95% ranges by resampling events within each window.
Usage: python -I e12_diff.py FRESHDIR FRESHEVDIR CHECKDIR"""
import sys
from pathlib import Path
import numpy as np, pandas as pd
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE)); sys.path.insert(0, str(HERE.parent / "crowd_rule_plus"))
import e3_mle as E3  # noqa: E402

fresh, fresh_ev, chk = sys.argv[1], sys.argv[2], sys.argv[3]
src = (HERE / "e9_testb.py").read_text().split('if __name__ == "__main__":')[0]


def module(dl, ev):
    sys.argv = ["e9", dl, ev]
    g = {"__file__": str(HERE / "e9_testb.py"), "__name__": "e9"}
    exec(compile(src, "e9", "exec"), g)
    return g


def looks(E, kind=None):
    d = E["load"]()
    d = d[d.kind.notna()] if kind is None else d[d.kind == kind]
    x = E["first_in_buckets"](d, 0.02, 0.98)
    b = E["bet"](x, np.where(x.p_yes >= 0.5, "YES", "NO"))
    return b.assign(y=b.p_yes)


def crowd(E):
    d = E["load"]()
    dd = d[d.kind == "deadline"]
    pf = np.maximum(dd.p_yes, 1 - dd.p_yes)
    q = dd[(pf >= 0.80) & (pf < 0.99) & (dd.te >= 8) & (dd.te <= 30)].sort_values("day").groupby("market_id").head(1)
    return E["bet"](q, np.where(q.p_yes >= 0.5, "YES", "NO"))


def resample(b, rng):
    groups = list(b.groupby("event_id"))
    pick = rng.integers(0, len(groups), len(groups))
    return pd.concat([groups[i][1] for i in pick])


def diff(lab, bb, bc, n=300, seed=11):
    rng = np.random.default_rng(seed)
    d_beta, d_ret = [], []
    for _ in range(n):
        x, y = resample(bb, rng), resample(bc, rng)
        d_beta.append(E3.fit_beta(x) - E3.fit_beta(y))
        d_ret.append(x.pnl.mean() - y.pnl.mean())
    b0 = E3.fit_beta(bb) - E3.fit_beta(bc)
    r0 = bb.pnl.mean() - bc.pnl.mean()
    lb, ub = np.percentile(d_beta, [2.5, 97.5]); lr, ur = np.percentile(d_ret, [2.5, 97.5])
    print(f"  {lab:<34} Test B {len(bb)} looks beta {E3.fit_beta(bb):.3f} fav {bb.pnl.mean()*100:+.2f}c | check {len(bc)} looks beta {E3.fit_beta(bc):.3f}"
          f" fav {bc.pnl.mean()*100:+.2f}c | B minus check: beta {b0:+.3f} [{lb:+.3f},{ub:+.3f}], favourite {r0*100:+.2f}c [{lr*100:+.2f},{ur*100:+.2f}]")


if __name__ == "__main__":
    EB, EC = module(fresh, fresh_ev), module(chk, str(Path(chk) / "ev"))
    diff("all labelled non-sports", looks(EB), looks(EC))
    diff("Deadline", looks(EB, "deadline"), looks(EC, "deadline"))
    cb, cc = crowd(EB), crowd(EC)
    rng = np.random.default_rng(5)
    dr = [resample(cb, rng).pnl.mean() - resample(cc, rng).pnl.mean() for _ in range(1000)]
    l, u = np.percentile(dr, [2.5, 97.5])
    print(f"  crowd rule look-alike: Test B {len(cb)} bets {cb.pnl.mean()*100:+.2f}c | check {len(cc)} bets {cc.pnl.mean()*100:+.2f}c"
          f" | B minus check {(cb.pnl.mean()-cc.pnl.mean())*100:+.2f}c [{l*100:+.2f},{u*100:+.2f}]")
