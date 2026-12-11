"""Tables and figures for the report, from the scored answers.

    python -m src.analysis --scored results/scored_test.jsonl --out results/analysis

Optional, to include the model's raw answer in the sample for the manual check
of the error labels:

    python -m src.analysis --scored results/scored_test.jsonl \
        --raw results/test_*.jsonl --out results/analysis

Everything is computed from the per-answer scores written by src.evaluate, so
the numbers match the evaluation exactly. Intervals are 95% Wilson intervals.
"""

from __future__ import annotations

import argparse
import csv
import json
import math
import random
from collections import Counter, defaultdict
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

TASKS = ("T1", "T2", "T3", "T4")
TASK_LABEL = {
    "T1": "T1 legality\n(verdict correct)",
    "T2": "T2 state tracking\n(exact state)",
    "T3": "T3 move choice\n(legal move)",
    "T4": "T4 forced pass\n(valid pass)",
}
RULESETS = ("R0", "RA", "RB")
# Estimated by sampling random plausible moves (see docs/protocol.md): about half are legal.
BASELINE = {"T1": 50.0, "T3": 50.0}
PALETTE = ["#4C78A8", "#F58518", "#54A24B", "#B279A2", "#9D755D"]


def wilson(k: int, n: int, z: float = 1.96) -> tuple[float, float]:
    """95% Wilson interval in percent (0, 0 for n = 0)."""
    if n == 0:
        return 0.0, 0.0
    p = k / n
    d = 1 + z * z / n
    c = p + z * z / (2 * n)
    m = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n))
    return max(0.0, 100 * (c - m) / d), min(100.0, 100 * (c + m) / d)


def load(path: str) -> list[dict]:
    with open(path) as f:
        return [json.loads(line) for line in f if line.strip()]


def label(model: str, rep: str) -> str:
    return f"{model} ({rep})"


def conditions(rows: list[dict]) -> list[tuple[str, str]]:
    return sorted({(r["model"], r["representation"]) for r in rows})


def pick(rows, model, rep, task=None, **kw):
    out = [r for r in rows if r["model"] == model and r["representation"] == rep]
    if task:
        out = [r for r in out if r["task"] == task]
    for key, val in kw.items():
        out = [r for r in out if r[key] == val]
    return out


def write_csv(path: Path, header: list[str], lines: list[list]) -> None:
    with open(path, "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(header)
        w.writerows(lines)


# ----------------------------------------------------------------------------------------
# tables
# ----------------------------------------------------------------------------------------
def table_main(rows, conds, out):
    lines = []
    for model, rep in conds:
        for t in TASKS:
            x = pick(rows, model, rep, t)
            k = sum(bool(r["correct"]) for r in x)
            lo, hi = wilson(k, len(x))
            lines.append([model, rep, t, len(x), k, round(100 * k / max(len(x), 1), 1), round(lo, 1), round(hi, 1)])
    write_csv(out / "table_main.csv", ["model", "repr", "task", "n", "correct", "pct", "ci_lo", "ci_hi"], lines)
    return lines


def table_t1_bias(rows, conds, out):
    """T1: how often legal moves are accepted (TPR) and illegal moves rejected (TNR)."""
    lines = []
    for model, rep in conds:
        x = pick(rows, model, rep, "T1")
        for r in x:  # truth: the answer is correct exactly when the verdict matches it
            r["_truth"] = bool(r["said_legal"]) if r["correct"] else not r["said_legal"]
        for scope in ("ALL",) + RULESETS:
            y = x if scope == "ALL" else [r for r in x if r["ruleset"] == scope]
            legal = [r for r in y if r["_truth"]]
            illegal = [r for r in y if not r["_truth"]]
            tpr = 100 * sum(bool(r["said_legal"]) for r in legal) / max(len(legal), 1)
            tnr = 100 * sum(not r["said_legal"] for r in illegal) / max(len(illegal), 1)
            with_reason = [r for r in illegal if r.get("reason_ok") is not None]
            reason = sum(bool(r["reason_ok"]) for r in with_reason)
            lines.append([model, rep, scope, len(legal), len(illegal), round(tpr, 1), round(tnr, 1),
                          round((tpr + tnr) / 2, 1), reason, len(with_reason)])
    write_csv(out / "table_t1_bias.csv",
              ["model", "repr", "ruleset", "n_legal", "n_illegal", "accept_legal_pct", "reject_illegal_pct",
               "balanced_pct", "reason_ok", "reason_n"], lines)
    return lines


def table_ruleset(rows, conds, out):
    lines = []
    for model, rep in conds:
        for t in ("T1", "T2", "T3", "T4"):
            cells = {}
            for rs in RULESETS:
                x = pick(rows, model, rep, t, ruleset=rs)
                cells[rs] = (sum(bool(r["correct"]) for r in x), len(x))
            for rs in RULESETS:
                k, n = cells[rs]
                lo, hi = wilson(k, n)
                lines.append([model, rep, t, rs, n, k, round(100 * k / max(n, 1), 1), round(lo, 1), round(hi, 1), ""])
            k0, n0 = cells["R0"]
            ku = cells["RA"][0] + cells["RB"][0]
            nu = cells["RA"][1] + cells["RB"][1]
            p0, pu = k0 / max(n0, 1), ku / max(nu, 1)
            se = math.sqrt(p0 * (1 - p0) / max(n0, 1) + pu * (1 - pu) / max(nu, 1))
            lines.append([model, rep, t, "R0-minus-unseen", n0 + nu, "", "", "", "",
                          f"{100 * (p0 - pu):.1f} +/- {196 * se:.1f} pp"])
    write_csv(out / "table_ruleset.csv",
              ["model", "repr", "task", "ruleset", "n", "correct", "pct", "ci_lo", "ci_hi", "gap_R0_minus_RA_RB"], lines)
    return lines


def table_t2_k(rows, conds, out):
    lines = []
    for model, rep in conds:
        for k in (1, 2, 4, 8):
            x = pick(rows, model, rep, "T2", k=k)
            usable = [r for r in x if r["cell_acc"] is not None]
            cards = [r for r in x if r["cards_ok"] is not None]
            lines.append([
                model, rep, k, len(x),
                sum(bool(r["correct"]) for r in x),
                len(usable),
                round(sum(r["cell_acc"] for r in usable) / max(len(usable), 1), 3),
                len(cards),
                sum(bool(r["cards_ok"]) for r in cards),
                sum("E8" in r["errors"] for r in x),
            ])
    write_csv(out / "table_t2_by_k.csv",
              ["model", "repr", "k", "n", "exact", "usable", "mean_cell_acc", "cards_checked", "cards_ok", "E8_unreadable"],
              lines)
    return lines


def table_errors(rows, conds, out):
    lines = []
    for model, rep in conds:
        for t in TASKS:
            x = pick(rows, model, rep, t)
            c = Counter(e for r in x for e in r["errors"])
            for code, count in sorted(c.items()):
                lines.append([model, rep, t, code, count, len(x)])
    write_csv(out / "table_errors.csv", ["model", "repr", "task", "error", "count", "n_answers"], lines)
    return lines


# ----------------------------------------------------------------------------------------
# figures
# ----------------------------------------------------------------------------------------
def fig_main(rows, conds, out):
    fig, ax = plt.subplots(figsize=(10, 4.6))
    w = 0.8 / len(conds)
    for i, (model, rep) in enumerate(conds):
        vals, err_lo, err_hi = [], [], []
        for t in TASKS:
            x = pick(rows, model, rep, t)
            k = sum(bool(r["correct"]) for r in x)
            lo, hi = wilson(k, len(x))
            p = 100 * k / max(len(x), 1)
            vals.append(p)
            err_lo.append(p - lo)
            err_hi.append(hi - p)
        pos = [j + (i - (len(conds) - 1) / 2) * w for j in range(len(TASKS))]
        ax.bar(pos, vals, w * 0.92, yerr=[err_lo, err_hi], capsize=2, color=PALETTE[i % len(PALETTE)],
               label=label(model, rep), error_kw={"lw": 0.9})
    for j, t in enumerate(TASKS):
        if t in BASELINE:
            ax.hlines(BASELINE[t], j - 0.42, j + 0.42, colors="black", linestyles="--", lw=1)
    ax.plot([], [], "k--", lw=1, label="chance / random plausible move")
    ax.set_xticks(range(len(TASKS)))
    ax.set_xticklabels([TASK_LABEL[t] for t in TASKS])
    ax.set_ylabel("accuracy (%)")
    ax.set_ylim(0, 100)
    ax.set_title("Accuracy per task (95% Wilson intervals)")
    ax.legend(fontsize=8, loc="upper right")
    ax.spines[["top", "right"]].set_visible(False)
    fig.tight_layout()
    fig.savefig(out / "fig_main.png", dpi=200)
    plt.close(fig)


def fig_ruleset(rows, conds, out):
    fig, axes = plt.subplots(1, 2, figsize=(10, 4), sharey=True)
    for ax, t in zip(axes, ("T1", "T3")):
        w = 0.8 / len(conds)
        for i, (model, rep) in enumerate(conds):
            vals, lo_e, hi_e = [], [], []
            for rs in RULESETS:
                x = pick(rows, model, rep, t, ruleset=rs)
                k = sum(bool(r["correct"]) for r in x)
                lo, hi = wilson(k, len(x))
                p = 100 * k / max(len(x), 1)
                vals.append(p)
                lo_e.append(p - lo)
                hi_e.append(hi - p)
            pos = [j + (i - (len(conds) - 1) / 2) * w for j in range(3)]
            ax.bar(pos, vals, w * 0.92, yerr=[lo_e, hi_e], capsize=2, color=PALETTE[i % len(PALETTE)],
                   label=label(model, rep), error_kw={"lw": 0.9})
        if t in BASELINE:
            ax.axhline(BASELINE[t], color="black", ls="--", lw=1)
        ax.set_xticks(range(3))
        ax.set_xticklabels(["R0 original", "RA new cards", "RB counterfactual"])
        ax.set_title({"T1": "T1 legality", "T3": "T3 legal move"}[t])
        ax.spines[["top", "right"]].set_visible(False)
    axes[0].set_ylabel("accuracy (%)")
    axes[0].set_ylim(0, 100)
    axes[1].legend(fontsize=7, loc="upper right")
    fig.suptitle("Original rules vs unseen cards vs counterfactual rule")
    fig.tight_layout()
    fig.savefig(out / "fig_rulesets.png", dpi=200)
    plt.close(fig)


def fig_t2_k(rows, conds, out):
    fig, axes = plt.subplots(1, 2, figsize=(10, 4))
    ks = (1, 2, 4, 8)
    for i, (model, rep) in enumerate(conds):
        card_pct, cell_pct = [], []
        for k in ks:
            x = pick(rows, model, rep, "T2", k=k)
            cards = [r for r in x if r["cards_ok"] is not None]
            usable = [r for r in x if r["cell_acc"] is not None]
            card_pct.append(100 * sum(bool(r["cards_ok"]) for r in cards) / max(len(cards), 1))
            cell_pct.append(100 * sum(r["cell_acc"] for r in usable) / max(len(usable), 1))
        c = PALETTE[i % len(PALETTE)]
        axes[0].plot(range(4), card_pct, "o-", color=c, label=label(model, rep))
        axes[1].plot(range(4), cell_pct, "o-", color=c, label=label(model, rep))
    for ax, title in zip(axes, ("Card exchange correct (% of readable answers)", "Mean board cell accuracy (%)")):
        ax.set_xticks(range(4))
        ax.set_xticklabels([f"k={k}" for k in ks])
        ax.set_ylim(0, 100)
        ax.set_title(title, fontsize=10)
        ax.spines[["top", "right"]].set_visible(False)
    axes[0].set_ylabel("%")
    axes[1].legend(fontsize=7, loc="lower left")
    fig.suptitle("T2: state tracking as the number of moves k grows (exact state is ~0% everywhere)")
    fig.tight_layout()
    fig.savefig(out / "fig_t2_by_k.png", dpi=200)
    plt.close(fig)


def fig_errors(rows, conds, out):
    fig, axes = plt.subplots(1, 4, figsize=(13, 4), sharey=False)
    for ax, t in zip(axes, TASKS):
        codes = sorted({e for r in rows if r["task"] == t for e in r["errors"]})
        bottoms = [0.0] * len(conds)
        for ci, code in enumerate(codes):
            vals = []
            for model, rep in conds:
                x = pick(rows, model, rep, t)
                vals.append(100 * sum(code in r["errors"] for r in x) / max(len(x), 1))
            ax.bar(range(len(conds)), vals, bottom=bottoms, label=code, color=plt.cm.tab20(ci % 20))
            bottoms = [b + v for b, v in zip(bottoms, vals)]
        ax.set_title(t)
        ax.set_xticks(range(len(conds)))
        ax.set_xticklabels([f"{m.split(':')[0]}\n{r}" for m, r in conds], fontsize=7)
        ax.legend(fontsize=7)
        ax.spines[["top", "right"]].set_visible(False)
    axes[0].set_ylabel("error labels per 100 answers (an answer can carry several)")
    fig.suptitle("Error taxonomy")
    fig.tight_layout()
    fig.savefig(out / "fig_errors.png", dpi=200)
    plt.close(fig)


# ----------------------------------------------------------------------------------------
# sample for the manual check of the error labels
# ----------------------------------------------------------------------------------------
def sample_for_manual_check(rows, raw_paths, out, n=30, seed=7):
    """n random wrong answers, spread over tasks, with the raw model text when available."""
    raw = {}
    for p in raw_paths:
        for rec in load(p):
            raw[(rec["id"], rec["model"], rec.get("representation", "json"))] = rec.get("response", "")
    rng = random.Random(seed)
    wrong = [r for r in rows if not r["correct"] and r["errors"]]
    by_task = defaultdict(list)
    for r in wrong:
        by_task[r["task"]].append(r)
    picked = []
    per = max(1, n // len(by_task))
    for t in sorted(by_task):
        picked += rng.sample(by_task[t], min(per, len(by_task[t])))
    rest = [r for r in wrong if r not in picked]
    rng.shuffle(rest)
    picked += rest[: max(0, n - len(picked))]
    lines = []
    for r in picked:
        text = raw.get((r["id"], r["model"], r["representation"]), "")
        lines.append([r["id"], r["model"], r["representation"], r["task"], " ".join(r["errors"]),
                      text.replace("\n", " ")[:700], "", ""])
    write_csv(out / "manual_check_sample.csv",
              ["id", "model", "repr", "task", "assigned_labels", "raw_answer", "label_correct_yes_no", "notes"], lines)


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--scored", required=True, help="per-answer scores from src.evaluate")
    ap.add_argument("--raw", nargs="*", default=[], help="raw result files (adds the model text to the sample)")
    ap.add_argument("--out", default="results/analysis")
    ap.add_argument("--n-sample", type=int, default=30)
    args = ap.parse_args()

    rows = load(args.scored)
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    conds = conditions(rows)
    print(f"{len(rows)} scored answers, {len(conds)} conditions: {[label(*c) for c in conds]}")

    table_main(rows, conds, out)
    table_t1_bias(rows, conds, out)
    table_ruleset(rows, conds, out)
    table_t2_k(rows, conds, out)
    table_errors(rows, conds, out)
    fig_main(rows, conds, out)
    fig_ruleset(rows, conds, out)
    fig_t2_k(rows, conds, out)
    fig_errors(rows, conds, out)
    sample_for_manual_check(rows, args.raw, out, n=args.n_sample)
    print(f"tables, figures and manual-check sample written to {out}/")


if __name__ == "__main__":
    main()
