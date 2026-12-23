"""Where do comments help? Side analysis of the zero-shot e5 results (docs/11_model.md).

python scripts/model_side_analysis.py

Needs the e5_zero rankings for c, cmq, cmd and the cached embeddings of c and cm
(made by `dense --variants cmq cmd`). Prints the tables quoted in the doc.
"""

# ruff: noqa
import collections

import numpy as np, pandas as pd
from so_recommender.models.contrastive.metrics import score_rankings

D = "data/model"
lab = pd.read_parquet(f"{D}/labels.parquet")
lab = lab[lab.split == "test"].reset_index(drop=True)
tx = pd.read_parquet(
    f"{D}/texts.parquet", columns=["question_id", "text_c", "text_cm", "n_comments"]
)
ids = tx.question_id.to_numpy()
pos = {q: i for i, q in enumerate(ids)}
ec = np.load(f"{D}/embeddings/e5_zero__model-base__text-c.npy").astype(np.float32)
em = np.load(f"{D}/embeddings/e5_zero__model-base__text-cm.npy").astype(np.float32)
lc = tx.text_c.str.split().str.len().to_numpy()
lm = tx.text_cm.str.split().str.len().to_numpy()
ncom = tx.n_comments.to_numpy()
share = 1 - lc / np.maximum(lm, 1)
m = {
    v: score_rankings(
        pd.read_parquet(f"{D}/rankings/e5_zero__{v}__test.parquet"), lab, [10]
    ).set_index("query_id")["mrr@10"]
    for v in ["c", "cmq", "cmd"]
}
df = pd.DataFrame(m)
df["qlen"] = [lc[pos[q]] for q in df.index]
df["qcom"] = [ncom[pos[q]] for q in df.index]
w = df[df.qcom > 0].copy()
w["gain_q"] = w.cmq - w.c
print("== H1 query side: cmq gain by query length (words), queries with comments")
w["len_bin"] = pd.qcut(w.qlen, 4)
print(
    w.groupby("len_bin", observed=True)
    .agg(n=("gain_q", "size"), mrr_c=("c", "mean"), gain=("gain_q", "mean"))
    .round(4)
)
print(
    w.groupby(pd.cut(w.qcom, [0, 1, 2, 4, 100]), observed=True)
    .agg(n=("gain_q", "size"), gain=("gain_q", "mean"))
    .round(4)
)

print("\n== H2 doc side")
orig = sorted({o for r in lab.relevant for o in r})
op = [pos[o] for o in orig]
print(
    "comments per doc: test originals median %.0f mean %.1f | all docs median %.0f mean %.1f"
    % (np.median(ncom[op]), ncom[op].mean(), np.median(ncom), ncom.mean())
)
print("comment share of cm text: originals %.2f | all docs %.2f" % (share[op].mean(), share.mean()))
# similarity of query (C) to its original, C vs CM document text; and to its top-10 C distractors
rk = pd.read_parquet(f"{D}/rankings/e5_zero__c__test.parquet").set_index("query_id").ranked_ids
rows = []
for q, rel, ign in zip(lab.duplicate_id, lab.relevant, lab.ignore):
    qv = ec[pos[q]]
    o = pos[rel[0]]
    dis = [pos[d] for d in rk[q] if d not in set(rel) | set(ign)][:10]
    rows.append(
        (
            ncom[o],
            share[o],
            qv @ ec[o],
            qv @ em[o],
            (ec[dis] @ qv).mean(),
            (em[dis] @ qv).mean(),
            np.mean(ncom[dis]),
        )
    )
s = pd.DataFrame(
    rows, columns=["o_ncom", "o_share", "sim_o_c", "sim_o_cm", "sim_d_c", "sim_d_cm", "d_ncom"]
)
s["drop_o"] = s.sim_o_c - s.sim_o_cm
s["drop_d"] = s.sim_d_c - s.sim_d_cm
print(
    "mean sim drop when docs get comments: original %.4f | top-10 distractors %.4f"
    % (s.drop_o.mean(), s.drop_d.mean())
)
print("distractors' comments mean %.1f vs original %.1f" % (s.d_ncom.mean(), s.o_ncom.mean()))
print(
    s.groupby(pd.cut(s.o_ncom, [-1, 0, 2, 5, 10, 1000]), observed=True)
    .agg(n=("drop_o", "size"), share=("o_share", "mean"), drop_original=("drop_o", "mean"))
    .round(4)
)
print("corr(original comment share, drop) = %.3f" % np.corrcoef(s.o_share, s.drop_o)[0, 1])
# anisotropy: are docs more alike with comments?
rng = np.random.default_rng(0)
a = rng.integers(0, len(ids), 200000)
b = rng.integers(0, len(ids), 200000)
print(
    "mean cosine of random doc pairs: C %.4f | C+Cm %.4f"
    % ((ec[a] * ec[b]).sum(1).mean(), (em[a] * em[b]).sum(1).mean())
)

# --- which documents enter the top 10 when documents get comments
lab = lab.set_index("duplicate_id")
tx = pd.read_parquet(
    f"{D}/texts.parquet", columns=["question_id", "text_cm", "n_comments"]
).set_index("question_id")
cm = (
    pd.read_parquet(f"{D}/texts.parquet", columns=["question_id", "text_cm_info"])
    .set_index("question_id")
    .text_cm_info
)
r = {
    v: pd.read_parquet(f"{D}/rankings/e5_zero__{v}__test.parquet").set_index("query_id").ranked_ids
    for v in ["c", "cmd"]
}
ent, lef = [], []
cnt = {v: collections.Counter() for v in r}
for q in lab.index:
    ign = set(lab.at[q, "ignore"]) | set(lab.at[q, "relevant"])
    top = {v: [d for d in r[v][q] if d not in ign][:10] for v in r}
    for v in r:
        cnt[v].update(top[v])
    ent += [d for d in top["cmd"] if d not in top["c"]]
    lef += [d for d in top["c"] if d not in top["cmd"]]
nc = tx.n_comments
print(
    "docs entering top-10 under cmd: n=%d, mean comments %.2f, share with comments %.2f"
    % (len(ent), nc[ent].mean(), (nc[ent] > 0).mean())
)
print(
    "docs leaving top-10 under cmd:  n=%d, mean comments %.2f, share with comments %.2f"
    % (len(lef), nc[lef].mean(), (nc[lef] > 0).mean())
)
print("corpus: share with comments %.2f" % (nc > 0).mean())
for v in r:
    top = cnt[v].most_common(1000)
    n = sum(c for _, c in top[:50])
    print(
        f"{v}: 50 most frequent docs fill {n} top-10 slots ({n / (10 * len(lab)):.1%}); their mean comments {nc[[d for d, _ in top[:50]]].mean():.1f}"
    )
print("\nmost frequent under cmd (count c -> cmd):")
for d, c in cnt["cmd"].most_common(6):
    t = tx.at[d, "text_cm"]
    print(
        f" {cnt['c'][d]} -> {c} | {nc[d]} comments | {t.splitlines()[0][:70]} || comments: {t.split(chr(10) + chr(10))[-1][:150]!r}"
    )
