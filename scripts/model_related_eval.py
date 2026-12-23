"""Second exam: 'related' questions instead of duplicates.

A question that is not closed as a duplicate, whose author linked other Stack Overflow questions in
its body ("I read X but it did not help"), is a query; the linked questions that are in the
corpus are its relevant posts. Pairs that are duplicate links in either direction are dropped. The
cleaned text replaces those links with [link], so no model sees the linked title.

Links are read from the raw API bodies (data/raw is read only). Every system ranks the full
corpus with its C text (a new question has no comments) and, for the C+Cm models, C+Cm text.

usage: uv run python scripts/model_related_eval.py [--config config/model.toml]
Writes reports/model/related_links_test.csv, related_links_bootstrap.csv, related_links_stats.json.
"""

from __future__ import annotations

import argparse
import glob
import gzip
import json
import re
import sys
import tomllib
from pathlib import Path

import numpy as np
import pandas as pd
import pyarrow.dataset as ds

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from model_compare_hung import hung_region  # noqa: E402

from so_recommender.models.contrastive.config import load_config  # noqa: E402
from so_recommender.models.contrastive.metrics import paired_bootstrap, query_metrics  # noqa: E402
from so_recommender.models.contrastive.retrieval import bm25_rank, dense_rank  # noqa: E402

LINK = re.compile(r"stackoverflow\.com/(?:questions|q)/(\d+)")
RAW_ENDPOINTS = ("questions", "questions_by_id", "questions_linked")


def body_links(raw_dir: Path) -> pd.DataFrame:
    """query_id, target_id for every question link found in a raw question body."""
    pairs = set()
    for endpoint in RAW_ENDPOINTS:
        for path in sorted(glob.glob(str(raw_dir / endpoint / "*.jsonl.gz"))):
            with gzip.open(path, "rt", encoding="utf-8") as fh:
                for line in fh:
                    resp = json.loads(line).get("response")
                    if not isinstance(resp, dict):
                        continue
                    for item in resp.get("items", []):
                        qid = item.get("question_id")
                        for target in LINK.findall(item.get("body") or ""):
                            if int(target) != qid:
                                pairs.add((qid, int(target)))
    return pd.DataFrame(sorted(pairs), columns=["query_id", "target_id"])


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--config", default="config/model.toml")
    args = parser.parse_args(argv)
    sys.stdout.reconfigure(encoding="utf-8")
    cfg = load_config(args.config)
    raw = tomllib.loads(Path(args.config).read_text(encoding="utf-8"))
    hung, web = raw["hung"], raw["web_index"]
    seed = web["direction2_seed"]
    raw_dir = Path(raw["related"]["raw_dir"])

    q = (
        ds.dataset(cfg.clean_dir / "questions.parquet")
        .to_table(columns=["question_id", "is_closed_duplicate", "creation_date"])
        .to_pandas()
    )
    dp = pd.read_parquet(
        cfg.clean_dir / "duplicate_pairs.parquet", columns=["duplicate_id", "original_id"]
    )
    dup = set(zip(dp.duplicate_id, dp.original_id, strict=True))
    dup |= {(b, a) for a, b in dup}

    links = body_links(raw_dir)
    n_links = len(links)
    links = links[
        links.query_id.isin(set(q.question_id[~q.is_closed_duplicate]))
        & links.target_id.isin(set(q.question_id))
    ]
    links = links[[(a, b) not in dup for a, b in zip(links.query_id, links.target_id, strict=True)]]
    relevant = links.groupby("query_id").target_id.agg(set)
    qids = relevant.index.tolist()

    labels = pd.read_parquet(cfg.out_dir / "labels.parquet", columns=["split", "closed_date"])
    cutoff = labels.loc[labels.split == "test", "closed_date"].min()
    created = q.set_index("question_id").creation_date
    docs = pd.read_parquet(hung["documents"], columns=["question_id"])
    region = hung_region(
        Path(hung["shuffle_order"]), docs.question_id.to_numpy(), hung["holdout_frac"]
    )
    groups = {
        "all": np.ones(len(qids), bool),
        "asked_after_test_start": created.loc[qids].to_numpy() >= cutoff,
        "query_in_hung_test": region.loc[qids].to_numpy() == "test",
    }

    texts = pd.read_parquet(cfg.out_dir / "texts.parquet", columns=["question_id", "text_c"])
    emb = cfg.out_dir / "embeddings"
    systems = {
        ("BM25", "c"): None,
        ("e5 gốc", "c"): (texts, emb / "e5_zero__model-base__text-c.npy"),
        ("Hướng 1 (Hung)", "c"): (docs, emb / "hung__model-attempt_02_c__text-c.npy"),
        ("Hướng 1 (Hung)", "cm"): (docs, emb / "hung__model-attempt_01_cm__text-cm.npy"),
        (f"Hướng 2 (s{seed})", "c"): (texts, emb / f"e5_ft_s{seed}__model-c__text-c.npy"),
        (f"Hướng 2 (s{seed})", "cm"): (texts, emb / f"e5_ft_s{seed}__model-cm__text-cm.npy"),
    }
    ks = [1, 10, 100]
    per = {}
    for key, spec in systems.items():
        if spec is None:
            rank = bm25_rank(texts.question_id.tolist(), texts.text_c.tolist(), qids, depth=100)
        else:
            frame, path = spec
            rank = dense_rank(frame.question_id.tolist(), np.load(path), qids, cfg.eval["depth"])
        by = rank.set_index("query_id").ranked_ids
        per[key] = pd.DataFrame([query_metrics(list(by[x]), relevant[x], ks) for x in qids])
        print("ranked", key, flush=True)

    metrics = ["mrr@10", "recall@1", "recall@10", "recall@100"]
    rows = []
    for (system, variant), frame in per.items():
        for group, mask in groups.items():
            row = {"system": system, "variant": variant, "queries": group, "n": int(mask.sum())}
            row.update({m: float(frame[m].to_numpy()[mask].mean()) for m in metrics})
            rows.append(row)
    table = pd.DataFrame(rows)

    h1, h2 = ("Hướng 1 (Hung)", "c"), (f"Hướng 2 (s{seed})", "c")
    pairs = [
        (("e5 gốc", "c"), h1),
        (("e5 gốc", "c"), h2),
        (h1, h2),
        (h1, ("Hướng 1 (Hung)", "cm")),
        (h2, (f"Hướng 2 (s{seed})", "cm")),
    ]
    comp = []
    for a, b in pairs:
        for group, mask in groups.items():
            for m in ("mrr@10", "recall@10"):
                res = paired_bootstrap(
                    per[a][m].to_numpy()[mask],
                    per[b][m].to_numpy()[mask],
                    cfg.eval["bootstrap_samples"],
                    cfg.eval["bootstrap_seed"],
                )
                comp.append(
                    {"a": " ".join(a), "b": " ".join(b), "queries": group, "metric": m, **res}
                )

    stats = {
        "body_links_found": n_links,
        "queries": len(qids),
        "pairs": int(len(links)),
        "test_start": str(cutoff),
        **{f"queries_{g}": int(m.sum()) for g, m in groups.items()},
    }
    rep = cfg.reports_dir
    table.to_csv(rep / "related_links_test.csv", index=False)
    pd.DataFrame(comp).to_csv(rep / "related_links_bootstrap.csv", index=False)
    (rep / "related_links_stats.json").write_text(json.dumps(stats, indent=2), encoding="utf-8")
    print(json.dumps(stats, indent=2))
    with pd.option_context("display.width", 200):
        print(table.round(4).to_string(index=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
