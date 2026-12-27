"""Independent check of #4085 (share of pairs that may be one whale), by @cheack with Claude Code. After its result was known."""
import numpy as np, csv, gzip
from pace import Trains, TEST, like
T = Trains(TEST)
R = [r for r in csv.DictReader(gzip.open("trains.csv.gz", "rt"))]
key = {(r["recorder"], r["file"], f'{float(r["start"]):.1f}', f'{float(r["spacing"]):.3f}', f'{float(r["pace"]):.4f}'): float(r["end"]) for r in R}
d = T.d
start = d["start"]; end = d["end"]
by = {}
for k in range(len(T.y)): by.setdefault((d["recorder"][k], d["file"][k]), []).append(k)
turn, over = [], []
for g in by.values():
    g = sorted(g, key=lambda k: start[k])
    for a, i in enumerate(g):
        for j in g[a+1:]:
            (turn if end[i] < start[j] else over).append((i, j))
turn, over = np.array(turn).T, np.array(over).T
# consecutive only: the next train of the recording after this one ended
cons = []
for g in by.values():
    g = sorted(g, key=lambda k: start[k])
    for i in g:
        nx = [j for j in g if start[j] > end[i]]
        if nx: cons.append((i, nx[0]))
cons = np.array(cons).T
gap = lambda p: abs(T.sp[p[0]] - T.sp[p[1]])
P = {"near 0.5-3.1 h": T.pairs((0.5, 3.1)), "1-3 days": T.pairs((24, 72)), "5-30 days": T.pairs((120, 720)),
     "consecutive in a recording": cons, "any in turn": turn, "overlapping in a recording": over}
print(f"{len(T.y)} trains with a size")
cuts = (0.02, 0.04, 0.1, 0.15)
print("share of pairs within, ms:", cuts)
S = {}
for n, p in P.items():
    S[n] = np.array([(gap(p) <= c).mean() for c in cuts])
    print(f"  {n:28s} {len(p[0]):7d} pairs  " + "  ".join(f"{v:.1%}" for v in S[n]))
print("same start and file among overlapping:", int((abs(start[over[0]] - start[over[1]]) < 0.05).sum()))
wk = lambda p: T.week[p[0]]
m = T.week.max() + 1
rng = np.random.default_rng(0)
D = np.array([np.bincount(rng.integers(m, size=m), minlength=m) for _ in range(2000)], float)
def share(p, c):
    return np.bincount(wk(p), gap(p) <= c, m), np.bincount(wk(p), None, m)
def r_of(far, c):
    a = [share(P[k], c) for k in ("near 0.5-3.1 h", "consecutive in a recording", far)]
    v = [x[0].sum() / x[1].sum() for x in a]; b = [(D @ x[0]) / (D @ x[1]) for x in a]
    return (v[0]-v[2])/(v[1]-v[2]), np.percentile((b[0]-b[2])/(b[1]-b[2]), [2.5, 97.5])
near_far = (gap(P["near 0.5-3.1 h"]) >= 0.15).mean(); one_far = (gap(cons) >= 0.15).mean()
print(f"pairs 0.15 ms apart or more: near {near_far:.0%}, consecutive {one_far:.0%}")
for far in ("5-30 days", "1-3 days", "overlapping in a recording"):
    print(f"stand-in for other whales: {far}")
    for c in cuts:
        r, ci = r_of(far, c)
        print(f"  within {c} ms: returns {r:.0%} ({ci[0]:.0%} to {ci[1]:.0%}) of all near pairs; of the planned pairs {r*one_far/near_far:.0%}")
print("overlapping trains as the sample of one whale, 5-30 days as other whales")
for label, keep in (("all overlapping", np.ones(over.shape[1], bool)), ("without those that start together", abs(start[over[0]] - start[over[1]]) >= 0.05)):
    P["one"] = over[:, keep]
    one_far = (gap(P["one"]) >= 0.15).mean()
    for c in cuts:
        a = [share(P[k], c) for k in ("near 0.5-3.1 h", "one", "5-30 days")]
        v = [x[0].sum() / x[1].sum() for x in a]; b = [(D @ x[0]) / (D @ x[1]) for x in a]
        r = (v[0]-v[2])/(v[1]-v[2]); ci = np.percentile((b[0]-b[2])/(b[1]-b[2]), [2.5, 97.5])
        print(f"  {label}, within {c} ms ({v[1]:.1%} of one-whale pairs): returns {r:.0%} ({ci[0]:.0%} to {ci[1]:.0%}); of the planned pairs {r*one_far/near_far:.0%}")
