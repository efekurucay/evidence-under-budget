"""Build the manuscript's numerical macros and vector figures from the public CSVs."""

from pathlib import Path
import sys

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "lab"))
from paper_results import results

PAPER = ROOT / "docs/paper"
NAVY = "#18334b"
BLUE = "#217993"
AMBER = "#b3682c"
PALE = "#e3e9ec"
GREY = "#536570"


def write_macros(data):
    selector, packing, oracle = (data[field] for field in ("selector", "packing", "annotated_context"))
    base, exact, filled = (selector[key] for key in ("rerank_top3", "calibrated_f1", "rerank_pack"))
    depth20, depth40 = (packing[key] for key in ("bm25_20", "bm25_40"))
    cheap = packing["append"]
    oracle_f1 = oracle["mean_answer_f1"]
    rank = packing["rank_diagnostic"]
    matched = packing["reference_cost"]["feasible_omissions"]["matched"]
    selection_cost = data["selection_reference_cost"]["feasible_omissions"]
    packing_multi = packing["reference_cost"]["multi_paragraph_references_only"]
    selection_multi = data["selection_reference_cost"]["multi_paragraph_references_only"]
    selection_swap, depth_swap = (data["query_coverage"][name] for name in ("selection", "depth"))
    subgroups = oracle["context_relation"]
    sensitivity = data["reference_sensitivity"]
    astra, plain = (oracle[key] for key in ("astra", "plain"))
    primary_ci, oracle_ci = (data["bootstrap_intervals_pp"][key] for key in ("fractional", "answer_token_f1"))
    values = {
        "RerankF": f"{base['mean_f1']:.2f}", "RerankComplete": base["complete"],
        "RerankTokens": f"{base['mean_tokens']:.2f}",
        "ExactF": f"{exact['mean_f1']:.2f}", "ExactComplete": exact["complete"],
        "ExactTokens": f"{exact['mean_tokens']:.2f}",
        "FillF": f"{filled['mean_f1']:.2f}", "FillComplete": filled["complete"],
        "FillTokens": f"{filled['mean_tokens']:.2f}",
        "ExactDelta": f"{data['selector_difference_pp']:+.2f}",
        "ExactInterval": f"[{primary_ci[0]:+.2f}, {primary_ci[1]:+.2f}]",
        "PoolTwenty": depth20["pool"], "PoolForty": depth40["pool"], "Packed": depth40["context"],
        "PackingOmitted": rank["feasible_but_omitted"],
        "PoolMissing": 60 - depth40["pool"],
        "AnchoredIdentical": packing["anchored_context_identical"],
        "UnanchoredPool": packing["rrf_40"]["pool"], "UnanchoredContext": packing["rrf_40"]["context"],
        "MissesBeyondThree": rank["omitted_requires_rank_below_top_three"],
        "MissesMedianRank": f"{rank['omitted_min_prefix']['median']:g}",
        "MissesMinRank": rank["omitted_min_prefix"]["range"][0],
        "MissesMaxRank": rank["omitted_min_prefix"]["range"][1],
        "NewPoolComplete": rank["new_pool_complete"],
        "NewPoolSameContext": rank["new_pool_unchanged_context"],
        "NewPoolMedianRank": f"{rank['new_pool_median_prefix']:g}",
        "MatchedOmissions": matched[40],
        "MatchedDepthCounts": ", ".join(str(matched[depth]) for depth in (5, 10, 20, 40)),
        "SelectionOmissions": selection_cost["1024"][20],
        "SelectionMatchedOmissions": selection_cost["matched"][20],
        "SelectionBeyondThree": data["selection_reference_cost"]["omitted_requires_rank_below_top_three"],
        "PackingMultiMatched": packing_multi["matched_omissions"],
        "PackingMultiFeasible": packing_multi["feasible_omissions"],
        "SelectionMultiMatched": selection_multi["matched_omissions"],
        "SelectionMultiFeasible": selection_multi["feasible_omissions"],
        "SelectionSwapComplete": selection_swap["complete"][1],
        "SelectionSwapDelta": f"{selection_swap['mean_f1_delta_pp']:+.2f}",
        "DepthSwapComplete": depth_swap["complete"][1],
        "DepthSwapDelta": f"{depth_swap['mean_f1_delta_pp']:+.2f}",
        "CheapCeiling": packing["headroom"]["128"]["one"],
        "RetainedCeiling": packing["headroom"]["1024"]["any"],
        "AppendComplete": cheap["complete"], "AppendCount": cheap["changed_contexts"],
        "AppendF": f"{cheap['mean_f1']:.2f}", "AppendControlF": f"{cheap['mean_f1_control']:.2f}",
        "AppendDeltaF": f"{cheap['mean_f1'] - cheap['mean_f1_control']:+.2f}",
        "AppendTokens": f"{cheap['mean_added_tokens']:.2f}",
        "ReaderControlF": f"{oracle_f1['control']:.2f}", "ReaderAnnotatedF": f"{oracle_f1['annotated']:.2f}",
        "ReaderDeltaF": f"{data['answer_difference_pp']:+.2f}",
        "ReaderInterval": f"[{oracle_ci[0]:+.2f}, {oracle_ci[1]:+.2f}]",
        "ReaderControlTokens": f"{oracle['mean_context_tokens']['control']:.2f}",
        "ReaderAnnotatedTokens": f"{oracle['mean_context_tokens']['annotated']:.2f}",
        "SubsetPairs": subgroups["strict_subset"]["pairs"],
        "SubsetDelta": f"{subgroups['strict_subset']['mean_delta_f1_pp']:+.2f}",
        "AddedSourcePairs": subgroups["new_paragraph"]["pairs"],
        "AddedSourceDelta": f"{subgroups['new_paragraph']['mean_delta_f1_pp']:+.2f}",
        "PlainControl": plain["complete"]["control"], "PlainAnnotated": plain["complete"]["annotated"],
        "PlainGains": plain["resolved_gains"], "PlainLosses": plain["resolved_losses"],
        "PlainUnresolved": plain["unresolved"], "PlainUnsupported": plain["new_unsupported"],
        "PlainRange": f"[{plain['compatible_range'][0]:+d}, {plain['compatible_range'][1]:+d}]",
        "AstraControl": astra["complete"]["control"], "AstraAnnotated": astra["complete"]["annotated"],
        "AstraGains": astra["resolved_gains"], "AstraLosses": astra["resolved_losses"],
        "AstraUnresolved": astra["unresolved"], "AstraUnsupported": astra["new_unsupported"],
        "AstraRange": f"[{astra['compatible_range'][0]:+d}, {astra['compatible_range'][1]:+d}]",
        "AmbiguousScope": oracle["ambiguous_scope"],
        "RerankRefFraction": f"{sensitivity['rerank_top3']['reference_coverage_percent']:.2f}",
        "ExactRefFraction": f"{sensitivity['calibrated_f1']['reference_coverage_percent']:.2f}",
        "RerankAllRefs": sensitivity["rerank_top3"]["complete_all"],
        "ExactAllRefs": sensitivity["calibrated_f1"]["complete_all"],
        "ContextTwentyRefFraction": f"{sensitivity['bm25_20_context']['reference_coverage_percent']:.2f}",
        "ContextFortyRefFraction": f"{sensitivity['bm25_40_context']['reference_coverage_percent']:.2f}",
        "ContextTwentyAllRefs": sensitivity["bm25_20_context"]["complete_all"],
        "ContextFortyAllRefs": sensitivity["bm25_40_context"]["complete_all"],
    }
    body = "".join(f"\\newcommand{{\\{key}}}{{{value}}}\n" for key, value in values.items())
    (PAPER / "output/study-results.tex").write_text(body, encoding="utf-8")


def setup_axis(axis, grid):
    for side in ("top", "right", "left"):
        axis.spines[side].set_visible(False)
    axis.spines["bottom"].set_color(PALE)
    axis.grid(axis=grid, color=PALE, linewidth=0.6)
    axis.set_axisbelow(True)
    axis.tick_params(length=0)


def save(figure, stem, title):
    figure.savefig(PAPER / "figures" / f"{stem}.pdf",
                   metadata={"Title": title, "CreationDate": None, "ModDate": None})
    plt.close(figure)


def packing_figure(packing):
    fig, (ax, split) = plt.subplots(1, 2, figsize=(7.25, 2.66), layout="constrained",
                                    gridspec_kw={"width_ratios": [0.85, 1]})
    offsets = (-0.17, 0.17)
    names = ("BM25-20", "BM25-40")
    for i, (metric, label, color) in enumerate((
        ("pool", "Candidate pool", BLUE), ("context", "Selected context", NAVY)
    )):
        values = [packing[key][metric] for key in ("bm25_20", "bm25_40")]
        bars = ax.bar([x + offsets[i] for x in range(2)], values, width=0.28,
                      color=color, label=label)
        ax.bar_label(bars, padding=2, color=NAVY, fontweight="bold", fontsize=9)
    setup_axis(ax, "y")
    ax.set_xticks(range(2), names)
    ax.set(ylim=(0, 63), ylabel="Complete cases / 60", title="A  Retrieval depth")
    ax.legend(loc="upper center", bbox_to_anchor=(0.5, -0.13),
              ncol=2, frameon=False, fontsize=7.5)

    base = packing["bm25_40"]["context"]
    recoverable = packing["headroom"]["1024"]["any"]
    replace = packing["bm25_40"]["pool"] - base - recoverable
    missing = 60 - packing["bm25_40"]["pool"]
    categories = [
        (base, NAVY, "Complete in selected context", "white", ""),
        (recoverable, BLUE, "Recoverable while retaining it", "white", ""),
        (replace, AMBER, "Requires dropping a selected passage", "white", ""),
        (missing, PALE, "Complete reference absent from pool", NAVY, "///"),
    ]
    edges = 0
    for height, color, _, ink, hatch in categories:
        split.barh(0, height, left=edges, color=color, height=0.55,
                   hatch=hatch, edgecolor="white", linewidth=0.7)
        split.text(edges + height / 2, 0, str(height), ha="center", va="center",
                   color=ink, fontweight="bold", fontsize=9)
        edges += height
    setup_axis(split, "x")
    split.set(ylim=(-1.1, 0.7), yticks=[], xlim=(0, 60), xticks=[0, 15, 30, 45, 60],
              xlabel="Papers", title="B  BM25-40 coverage accounting")
    legends = [Patch(facecolor=color, edgecolor="white", hatch=hatch, label=label)
               for _, color, label, _, hatch in categories]
    split.legend(handles=legends, loc="lower left", bbox_to_anchor=(0, 0.0),
                 frameon=False, fontsize=7.5)
    save(fig, "packing", "Evidence pool and context coverage across 60 papers")


def reader_figure(data):
    reader = data["annotated_context"]
    fig, (lexical, support) = plt.subplots(1, 2, figsize=(7.25, 2.42), layout="constrained")
    a, b = (reader["mean_answer_f1"][key] for key in ("control", "annotated"))
    bars = lexical.bar([0, 1], [a, b], color=[NAVY, BLUE], width=0.56)
    lexical.bar_label(bars, fmt="%.2f", padding=2, color=NAVY, fontweight="bold")
    low, high = data["bootstrap_intervals_pp"]["answer_token_f1"]
    lexical.text(0.5, 0.97, f"+{data['answer_difference_pp']:.2f} pp · 95% CI {low:.2f} to {high:.2f}",
                 transform=lexical.transAxes, va="top", ha="center", color=GREY, fontsize=8)
    setup_axis(lexical, "y")
    lexical.set(ylim=(0, 63), ylabel="Mean token F1 (%)", title="A  Lexical answer similarity")
    lexical.set_xticks([0, 1], ["Control", "Annotated context"])

    for y, key, color in ((1, "plain", NAVY), (0, "astra", BLUE)):
        entry = reader[key]
        low, high = entry["compatible_range"]
        base, treatment = (entry["complete"][name] for name in ("control", "annotated"))
        support.hlines(y, low, high, color=color, linewidth=2)
        support.vlines([low, high], y - 0.07, y + 0.07, color=color, linewidth=1)
        support.plot(treatment - base, y, "o", color=color, markersize=5)
        support.text(high, y + 0.16, f"{base}/20 to {treatment}/20", ha="right", va="bottom",
                     color=color, fontsize=8)
    setup_axis(support, "x")
    support.axvline(0, color=GREY, lw=1, linestyle="--")
    support.set(xlim=(-6.5, 7), ylim=(-0.35, 1.55), xticks=[-6, -4, -2, 0, 2, 4, 6],
                xlabel="Net complete answers / 20", title="B  Supported completeness")
    support.set_yticks([0, 1], ["Checklist-first", "Source-only"])
    save(fig, "reader", "Lexical F1 and compatible net change in supported completeness")


def share_figure(packing):
    paper = "#f6f3eb"
    fig = plt.figure(figsize=(12, 6.3), facecolor=paper)
    fig.text(0.065, 0.86, "EVIDENCE UNDER BUDGET", fontsize=15, fontweight="bold", color=BLUE)
    fig.text(0.065, 0.70, "More evidence in the pool.\nSame final coverage.",
             fontfamily="DejaVu Serif", fontsize=29, linespacing=1.28, va="top")
    fig.text(0.065, 0.37, "60 questions from 60 QASPER papers\n1,024-token evidence budget",
             fontsize=13, linespacing=1.55, color=GREY, va="top")
    fig.text(0.065, 0.16, "Yahya Efe Kuruçay", fontsize=13, fontweight="bold")
    fig.text(0.065, 0.105, "Independent research", fontsize=11, color=GREY)

    axis = fig.add_axes((0.62, 0.18, 0.31, 0.59), facecolor=paper)
    fig.text(0.62, 0.86, "Complete annotated evidence", fontsize=14, fontweight="bold")
    rows = [
        ("Pool · depth 20", packing["bm25_20"]["pool"], BLUE),
        ("Pool · depth 40", packing["bm25_40"]["pool"], BLUE),
        ("Final context · either depth", packing["bm25_40"]["context"], NAVY),
    ]
    for y, (label, count, color) in zip((2, 1, 0), rows, strict=True):
        axis.barh(y, 60, height=0.40, color="#dbe3de")
        axis.barh(y, count, height=0.40, color=color)
        axis.text(0, y + 0.30, label, fontsize=12, va="bottom")
        axis.text(count - 1.5, y, f"{count}/60", fontsize=12, fontweight="bold",
                  color="white", ha="right", va="center")
    axis.set(xlim=(0, 60), ylim=(-0.38, 2.76), xticks=[], yticks=[])
    axis.set_frame_on(False)
    fig.savefig(PAPER / "figures/share.png", dpi=100,
                metadata={"Title": "Evidence Under Budget — Retrieval depth and final coverage"})
    plt.close(fig)


if __name__ == "__main__":
    plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 8.5, "axes.titleweight": "bold",
                         "axes.titlelocation": "left", "pdf.fonttype": 42, "text.color": NAVY,
                         "axes.labelcolor": NAVY, "xtick.color": NAVY, "ytick.color": NAVY})
    (PAPER / "figures").mkdir(exist_ok=True)
    data = results(bootstrap=True)
    write_macros(data)
    packing_figure(data["packing"])
    reader_figure(data)
    share_figure(data["packing"])
