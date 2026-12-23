"""Draw the system architecture figure: offline data pipeline, the two training directions,
shared evaluation and indexing, and the online recommendation service.

usage: uv run python scripts/draw_architecture.py [--out PATH] [--contrastive-only]
--out defaults to reports/model/kien_truc_he_thong.
--contrastive-only leaves out direction 1 (used by the Deep Learning report).
Writes <out>.png (220 dpi) and <out>.svg.
"""

from __future__ import annotations

import argparse
from pathlib import Path

import matplotlib.pyplot as plt
from matplotlib.patches import FancyArrowPatch, FancyBboxPatch

plt.rcParams["font.family"] = "Segoe UI"
plt.rcParams["svg.fonttype"] = "none"

INK = "#1F2937"
MUTED = "#6B7280"
LINE = "#4B5563"
BOX_FILL = "#F3F4F6"
BOX_EDGE = "#9CA3AF"
PANEL = "#FAFAFA"
A_FILL, A_EDGE, A_TINT = "#FFF7ED", "#C2410C", "#FFFBF5"  # direction 1, distillation
B_FILL, B_EDGE, B_TINT = "#EFF6FF", "#1D4ED8", "#F7FAFF"  # direction 2, supervised
SERVE_FILL, SERVE_EDGE = "#ECFDF5", "#047857"


def box(ax, x, y, w, h, title, sub="", fill=BOX_FILL, edge=BOX_EDGE, lw=1.2, size=9.5):
    ax.add_patch(
        FancyBboxPatch(
            (x, y),
            w,
            h,
            boxstyle="round,pad=0,rounding_size=1.2",
            fc=fill,
            ec=edge,
            lw=lw,
            zorder=2,
        )
    )
    cx, cy = x + w / 2, y + h / 2
    if sub:
        n = sub.count("\n") + 1
        ax.text(
            cx,
            cy + 1.1 * n,
            title,
            ha="center",
            va="center",
            fontsize=size,
            fontweight="bold",
            color=INK,
            zorder=3,
        )
        ax.text(
            cx,
            cy - 1.15,
            sub,
            ha="center",
            va="center",
            fontsize=size - 1.6,
            color=MUTED,
            linespacing=1.35,
            zorder=3,
        )
    else:
        ax.text(
            cx,
            cy,
            title,
            ha="center",
            va="center",
            fontsize=size,
            fontweight="bold",
            color=INK,
            zorder=3,
        )


def arrow(ax, p, q, dashed=False, color=LINE, head=True):
    ax.add_patch(
        FancyArrowPatch(
            p,
            q,
            arrowstyle="-|>,head_length=5,head_width=2.6" if head else "-",
            color=color,
            lw=1.3,
            linestyle=(0, (4, 3)) if dashed else "-",
            shrinkA=0,
            shrinkB=0,
            zorder=1,
            mutation_scale=1,
        )
    )


def line(ax, xs, ys, color=LINE):
    ax.plot(xs, ys, color=color, lw=1.3, zorder=1, solid_capstyle="butt")


def panel(ax, x, y, w, h, label, fill=PANEL, edge="#D1D5DB", color=MUTED, size=10.5):
    ax.add_patch(
        FancyBboxPatch(
            (x, y),
            w,
            h,
            boxstyle="round,pad=0,rounding_size=1.6",
            fc=fill,
            ec=edge,
            lw=1.0,
            zorder=0,
        )
    )
    ax.text(
        x + 2,
        y + h - 2.2,
        label,
        ha="left",
        va="center",
        fontsize=size,
        fontweight="bold",
        color=color,
        zorder=3,
    )


def draw(out: Path, contrastive_only: bool = False) -> None:
    fig = plt.figure(figsize=(16, 10.4))
    ax = fig.add_axes([0, 0, 1, 1])
    ax.set_xlim(0, 160)
    ax.set_ylim(0, 104)
    ax.axis("off")

    ax.text(
        4,
        100,
        "Stack Overflow duplicate-question recommender: system architecture",
        fontsize=15,
        fontweight="bold",
        color=INK,
        va="center",
    )
    ax.text(
        4,
        96.4,
        "Python tag · 310,722 questions · "
        + (
            "contrastive bi-encoder trained on community duplicate links"
            if contrastive_only
            else "two training directions share one retrieval pipeline"
        ),
        fontsize=10,
        color=MUTED,
        va="center",
    )

    # ---- Offline ---------------------------------------------------------------------------
    panel(ax, 2, 35, 156, 57.5, "OFFLINE · DATA AND MODEL DEVELOPMENT")

    # Data pipeline, a vertical stack on the left.
    bw, bh, bx = 28, 8.6, 5
    data = [
        ("Stack Exchange API v2.3", "official API, quota-aware"),
        ("Raw JSONL archive", "append-only"),
        ("PySpark ETL", "5 cleaning stages"),
        ("Clean corpus", "310,722 questions + comments"),
    ]
    ys = [78.15, 67.15, 56.15, 45.15]  # corpus centre lines up with the direction 2 row
    for (t, s), y in zip(data, ys, strict=True):
        box(ax, bx, y, bw, bh, t, s)
    for y0, y1 in zip(ys[:-1], ys[1:], strict=True):
        arrow(ax, (bx + bw / 2, y0), (bx + bw / 2, y1 + bh))

    # Two training lanes.
    lx, lw_ = 40, 82
    w3, h3, gap = 23.5, 11.5, 3.75
    xs = [lx + 3, lx + 3 + w3 + gap, lx + 3 + 2 * (w3 + gap)]
    lanes = [
        (
            66,
            A_TINT,
            A_FILL,
            A_EDGE,
            "Direction 1 · Knowledge distillation (no duplicate labels)",
            [
                ("Candidate pairs", "dense · tag · random\nrandom 90/10 split"),
                ("Teacher scoring", "bge-base-en-v1.5\ntitle + body"),
                ("Student fine-tuning", "multilingual-e5-small\ncosine-similarity loss"),
            ],
        ),
        (
            40.5,
            B_TINT,
            B_FILL,
            B_EDGE,
            "Direction 2 · Supervised on community duplicate links",
            [
                ("Duplicate pairs", "closed-as-duplicate links\ntemporal 80/10/10 split"),
                ("Hard negatives", "BM25 top-k\ntraining split only"),
                ("Bi-encoder fine-tuning", "e5-small-v2\ncached MNR loss, 3 seeds"),
            ],
        ),
    ]
    if contrastive_only:
        # One lane, level with the middle of the data stack.
        _, tint, fill, edge, _, items = lanes[1]
        lanes = [(52, tint, fill, edge, "Training on community duplicate links", items)]
    centers = []
    for ly, tint, fill, edge, label, items in lanes:
        panel(ax, lx, ly, lw_, 21, label, fill=tint, edge=edge, color=edge, size=9.5)
        by = ly + 3.2
        for x, (t, s) in zip(xs, items, strict=True):
            box(ax, x, by, w3, h3, t, s, fill=fill, edge=edge)
        for x0, x1 in zip(xs[:-1], xs[1:], strict=True):
            arrow(ax, (x0 + w3, by + h3 / 2), (x1, by + h3 / 2))
        centers.append(by + h3 / 2)
    ya, yb = centers[0], centers[-1]

    # Corpus fans out to both lanes.
    cy = ys[-1] + bh / 2
    line(ax, [bx + bw, 37], [cy, cy])
    line(ax, [37, 37], [cy, ya])
    arrow(ax, (37, ya), (xs[0], ya))
    line(ax, [37, 37], [cy, yb])
    arrow(ax, (37, yb), (xs[0], yb))

    # Both trained encoders feed evaluation and indexing.
    rx, rw = 128, 27.5
    end = xs[-1] + w3
    line(ax, [end, 125], [ya, ya])
    line(ax, [end, 125], [yb, yb])
    line(ax, [125, 125], [min(yb, 51), max(ya, 70)])
    ev_y, ev_h = 61.5, 25
    ix_y, ix_h = 40.5, 13
    arrow(ax, (125, 70), (rx, 70))
    arrow(ax, (125, 51), (rx, 51))

    ax.add_patch(
        FancyBboxPatch(
            (rx, ev_y),
            rw,
            ev_h,
            boxstyle="round,pad=0,rounding_size=1.2",
            fc="white",
            ec=BOX_EDGE,
            lw=1.2,
            zorder=2,
        )
    )
    ax.text(
        rx + rw / 2,
        ev_y + ev_h - 3,
        "Evaluation" if contrastive_only else "Shared evaluation",
        ha="center",
        va="center",
        fontsize=9.5,
        fontweight="bold",
        color=INK,
        zorder=3,
    )
    ax.text(
        rx + rw / 2,
        ev_y + ev_h - 8,
        "6,816 test duplicates\nsearch over the full corpus\ngraded by the linked original",
        ha="center",
        va="center",
        fontsize=7.9,
        color=MUTED,
        linespacing=1.35,
        zorder=3,
    )
    rows = [
        ("MRR@10", "", INK),
        ("BM25", "0.052", MUTED),
        ("Direction 1", "0.110", A_EDGE),
        ("Direction 2", "0.184", B_EDGE),
    ]
    if contrastive_only:
        rows = [
            ("MRR@10", "", INK),
            ("BM25", "0.052", MUTED),
            ("e5 zero-shot", "0.087", MUTED),
            ("Fine-tuned C", "0.156", B_EDGE),
            ("Fine-tuned C+Cm", "0.184", B_EDGE),
        ]
    step = 7.5 / (len(rows) - 1)
    for i, (name, val, col) in enumerate(rows):
        yy = ev_y + 9.1 - i * step
        weight = "bold" if i in (0, len(rows) - 1) else "normal"
        ax.text(
            rx + 4,
            yy,
            name,
            ha="left",
            va="center",
            fontsize=8.3,
            color=col,
            fontweight=weight,
            zorder=3,
        )
        ax.text(
            rx + rw - 4,
            yy,
            val,
            ha="right",
            va="center",
            fontsize=8.3,
            color=col,
            fontweight=weight,
            zorder=3,
        )
    ax.plot([rx + 3, rx + rw - 3], [ev_y + 11.1, ev_y + 11.1], color="#E5E7EB", lw=1, zorder=3)

    box(
        ax,
        rx,
        ix_y,
        rw,
        ix_h,
        "Offline indexing",
        "encode all 310,722 posts\none "
        + ("vector matrix per model" if contrastive_only else "FAISS index per model"),
        fill=SERVE_FILL,
        edge=SERVE_EDGE,
    )

    # ---- Online ----------------------------------------------------------------------------
    panel(ax, 2, 2, 156, 24, "ONLINE · RECOMMENDATION SERVICE")
    ow, oh, oy = 21.5, 11, 6
    ox = [5 + i * (ow + 4.3) for i in range(6)]
    online = [
        ("User query", "title + body", BOX_FILL, BOX_EDGE),
        (
            "Model selector",
            "C or C+Cm" if contrastive_only else "Direction 1 or 2",
            BOX_FILL,
            BOX_EDGE,
        ),
        ("Query encoder", 'prefix "query: "', SERVE_FILL, SERVE_EDGE),
        (
            "Top-k search" if contrastive_only else "FAISS top-k",
            "cosine similarity",
            SERVE_FILL,
            SERVE_EDGE,
        ),
        ("Result assembler", "post store lookup", BOX_FILL, BOX_EDGE),
        ("Ranked list", "similar questions", BOX_FILL, BOX_EDGE),
    ]
    for x, (t, s, f, e) in zip(ox, online, strict=True):
        box(ax, x, oy, ow, oh, t, s, fill=f, edge=e)
    for x0, x1 in zip(ox[:-1], ox[1:], strict=True):
        arrow(ax, (x0 + ow, oy + oh / 2), (x1, oy + oh / 2))

    # Offline artefacts loaded by the service.
    links = [
        ((rx + 9, ix_y), (ox[2] + ow / 2 + 4, oy + oh), "fine-tuned encoder weights"),
        ((rx + 18, ix_y), (ox[3] + ow / 2 + 4, oy + oh), "vector index"),
    ]
    for p, q, label in links:
        arrow(ax, p, q, dashed=True, color=SERVE_EDGE)
        t = (ix_y - 30.5) / (ix_y - q[1])  # label sits in the gap between the two panels
        mx, my = p[0] + t * (q[0] - p[0]), 30.5
        ax.text(
            mx,
            my,
            label,
            fontsize=8,
            color=SERVE_EDGE,
            ha="center",
            va="center",
            zorder=3,
            bbox={"fc": "white", "ec": "none", "pad": 1.2},
        )

    out.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(out.with_suffix(".png"), dpi=220, facecolor="white")
    fig.savefig(out.with_suffix(".svg"), facecolor="white")
    plt.close(fig)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", default="reports/model/kien_truc_he_thong")
    parser.add_argument("--contrastive-only", action="store_true")
    args = parser.parse_args()
    draw(Path(args.out), args.contrastive_only)


if __name__ == "__main__":
    main()
