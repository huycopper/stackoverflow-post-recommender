"""Score direction 1 (Hung's distilled student, repo NLightBKA/SER) on this repo's test set.

Both directions then answer the same exam: the 6,816 test duplicates, searched against all
310,722 questions, graded by the original the community linked. Hung's models read their own
input (his src/common/text.py: title. body [comments], HTML tags stripped, cut at 256 words, then
256 tokens, prefix "query: "), so each direction is run the way it was trained.

Variants of Hung's models:
  c        attempt_02 on title + body
  cm       attempt_01 on title + body + every comment, as in his pipeline
  cm_fair  attempt_01 with the comments this repo keeps for C+Cm (none written after the question
           was closed), so it sees exactly the comments direction 2 sees

Leakage check: Hung split posts at random (seed 42, last 10% of his shuffle order = test). A test
query of this repo that sits in his train part may have been trained on together with its
original. The report scores every system on the queries that sit in his test part as well.

usage: uv run python scripts/model_compare_hung.py [--config config/model.toml]
Writes rankings to data/model/rankings_hung/ and tables to reports/model/compare_hung_*.
"""

from __future__ import annotations

import argparse
import html
import json
import re
import sys
import tomllib
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from so_recommender.models.contrastive import text as tx  # noqa: E402
from so_recommender.models.contrastive.config import load_config  # noqa: E402
from so_recommender.models.contrastive.metrics import paired_bootstrap, score_rankings  # noqa: E402
from so_recommender.models.contrastive.retrieval import dense_rank, encode  # noqa: E402

# --- Hung's text, copied from NLightBKA/SER src/common/text.py -----------------------------------
_TAG_RE = re.compile(r"<[^>]+>")


def clean_text(s: str) -> str:
    if not s:
        return ""
    text = _TAG_RE.sub(" ", str(s))
    text = html.unescape(text)
    return " ".join(text.split())


def student_text(title: str, body: str, comments: list[str], max_words: int) -> str:
    text = f"{clean_text(title)}. {clean_text(body)}".strip()
    joined = " ".join(clean_text(c) for c in comments if c)
    if joined:
        text = f"{text} {joined}".strip()
    return " ".join(text.split()[:max_words])


def _as_list(value) -> list[str]:
    if value is None or (isinstance(value, float) and np.isnan(value)):
        return []
    return [str(v) for v in list(value) if v is not None]


# --- Hung's split --------------------------------------------------------------------------------
def hung_region(order_path: Path, question_ids: np.ndarray, holdout_frac: float) -> pd.Series:
    """question_id -> 'train' or 'test' in Hung's split. His order indexes rows of the documents
    file, so question_ids must be in that file's row order."""
    info = json.loads(order_path.read_text(encoding="utf-8"))
    order = info["order"]
    n = info["n"]
    if n != len(question_ids):
        raise ValueError(f"shuffle order has n={n}, documents have {len(question_ids)} rows")
    n_train = n - int(n * holdout_frac)
    region = np.empty(n, dtype=object)
    region[np.asarray(order[:n_train])] = "train"
    region[np.asarray(order[n_train:])] = "test"
    return pd.Series(region, index=question_ids)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--config", default="config/model.toml")
    args = parser.parse_args(argv)
    sys.stdout.reconfigure(encoding="utf-8")  # system names are Vietnamese
    cfg = load_config(args.config)
    hung = tomllib.loads(Path(args.config).read_text(encoding="utf-8"))["hung"]
    models_dir = Path(hung["models_dir"])
    emb_dir = cfg.out_dir / "embeddings"
    rank_dir = cfg.out_dir / "rankings_hung"
    emb_dir.mkdir(parents=True, exist_ok=True)
    rank_dir.mkdir(parents=True, exist_ok=True)

    docs = pd.read_parquet(hung["documents"], columns=["question_id", "title", "body", "comments"])
    ids = docs["question_id"].to_numpy()
    region = hung_region(Path(hung["shuffle_order"]), ids, hung["holdout_frac"])

    all_labels = pd.read_parquet(cfg.out_dir / "labels.parquet")
    labels = all_labels[all_labels["split"] == "test"].reset_index(drop=True)
    query_ids = labels["duplicate_id"].astype(int).tolist()

    # Comments this repo keeps for C+Cm, oldest first.
    comments = tx.load_comments(cfg.clean_dir, tx.all_closing_dates(cfg.clean_dir))
    kept = comments[~comments["written_after_closure"]].groupby("question_id")["text"].agg(list)

    w = hung["max_words"]
    texts = {
        "c": [student_text(t, b, [], w) for t, b in zip(docs["title"], docs["body"], strict=True)],
        "cm": [
            student_text(t, b, _as_list(c), w)
            for t, b, c in zip(docs["title"], docs["body"], docs["comments"], strict=True)
        ],
        "cm_fair": [
            student_text(t, b, kept.get(q, []), w)
            for q, t, b in zip(ids, docs["title"], docs["body"], strict=True)
        ],
    }
    model_of = {"c": "attempt_02_c", "cm": "attempt_01_cm", "cm_fair": "attempt_01_cm"}

    from sentence_transformers import SentenceTransformer

    loaded: dict[str, SentenceTransformer] = {}
    for variant, model_name in model_of.items():
        out = rank_dir / f"hung__{variant}__test.parquet"
        if out.exists():
            continue
        cache = emb_dir / f"hung__model-{model_name}__text-{variant}.npy"
        if cache.exists():
            emb = np.load(cache)
        else:
            if model_name not in loaded:
                loaded.clear()
                model = SentenceTransformer(str(models_dir / model_name))
                model.max_seq_length = hung["max_seq_length"]
                if model.device.type == "cuda":
                    model.half()
                loaded[model_name] = model
            emb = encode(loaded[model_name], texts[variant], hung["prefix"], 128)
            np.save(cache, emb)
        dense_rank(ids, emb, query_ids, cfg.eval["depth"]).to_parquet(out, index=False)
        print(f"ranked {variant}", flush=True)

    # --- scoring ---------------------------------------------------------------------------------
    ks = cfg.eval["ks"]
    systems = {
        ("Hướng 1 (Hung)", "c"): [rank_dir / "hung__c__test.parquet"],
        ("Hướng 1 (Hung)", "cm"): [rank_dir / "hung__cm__test.parquet"],
        ("Hướng 1 (Hung)", "cm_fair"): [rank_dir / "hung__cm_fair__test.parquet"],
        ("Hướng 2", "c"): [cfg.rankings_dir / f"e5_ft_s{s}__c__test.parquet" for s in (13, 42, 87)],
        ("Hướng 2", "cm"): [
            cfg.rankings_dir / f"e5_ft_s{s}__cm__test.parquet" for s in (13, 42, 87)
        ],
        ("e5 gốc", "c"): [cfg.rankings_dir / "e5_zero__c__test.parquet"],
        ("e5 gốc", "cm"): [cfg.rankings_dir / "e5_zero__cm__test.parquet"],
        ("BM25", "c"): [cfg.rankings_dir / "bm25__c__test.parquet"],
    }
    per_query = {}
    for key, paths in systems.items():
        runs = [score_rankings(pd.read_parquet(p), labels, ks).set_index("query_id") for p in paths]
        per_query[key] = sum(runs) / len(runs)  # seed mean per query

    q_region = labels["duplicate_id"].map(region)
    orig_in_train = labels["relevant"].map(lambda rel: any(region.get(r) == "train" for r in rel))
    groups = {
        "all": np.ones(len(labels), dtype=bool),
        "query_in_hung_test": (q_region == "test").to_numpy(),
        "query_and_original_in_hung_train": ((q_region == "train") & orig_in_train).to_numpy(),
    }

    metrics = ["mrr@10", "recall@1", "recall@10", "recall@100"]
    rows = []
    for (system, variant), frame in per_query.items():
        frame = frame.loc[labels["duplicate_id"]]
        for group, mask in groups.items():
            row = {"system": system, "variant": variant, "queries": group, "n": int(mask.sum())}
            row.update({m: float(frame[m].to_numpy()[mask].mean()) for m in metrics})
            rows.append(row)
    table = pd.DataFrame(rows)

    comparisons = []
    pairs = [
        (("Hướng 1 (Hung)", "c"), ("Hướng 2", "c")),
        (("Hướng 1 (Hung)", "cm"), ("Hướng 2", "cm")),
        (("Hướng 1 (Hung)", "cm_fair"), ("Hướng 2", "cm")),
    ]
    for a_key, b_key in pairs:
        a = per_query[a_key].loc[labels["duplicate_id"]]
        b = per_query[b_key].loc[labels["duplicate_id"]]
        for group, mask in groups.items():
            for m in ("mrr@10", "recall@10"):
                res = paired_bootstrap(
                    a[m].to_numpy()[mask],
                    b[m].to_numpy()[mask],
                    cfg.eval["bootstrap_samples"],
                    cfg.eval["bootstrap_seed"],
                )
                comparisons.append(
                    {
                        "a": f"{a_key[0]} {a_key[1]}",
                        "b": f"{b_key[0]} {b_key[1]}",
                        "queries": group,
                        "metric": m,
                        **res,
                    }
                )
    comp = pd.DataFrame(comparisons)

    stats = {
        "test_queries": int(len(labels)),
        "documents": int(len(ids)),
        "queries_by_hung_region": q_region.value_counts().to_dict(),
        "queries_in_hung_train_with_original_in_hung_train": int(
            groups["query_and_original_in_hung_train"].sum()
        ),
        "hung_cm_differs_from_cm_fair": int(
            sum(a != b for a, b in zip(texts["cm"], texts["cm_fair"], strict=True))
        ),
    }
    rep = cfg.reports_dir
    table.to_csv(rep / "compare_hung_test.csv", index=False)
    comp.to_csv(rep / "compare_hung_bootstrap.csv", index=False)
    (rep / "compare_hung_stats.json").write_text(json.dumps(stats, indent=2), encoding="utf-8")
    print(json.dumps(stats, indent=2))
    with pd.option_context("display.width", 200, "display.max_columns", 20):
        print(table.round(4).to_string(index=False))
        print(comp.round(4).to_string(index=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
