"""Draw the README charts from output/ and data/.   Usage: python charts.py   (offline, seconds)"""
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd

import findings
from scraper import HERE

ASSETS = HERE / "docs" / "assets"
INK, MUTED, GRID = "#191919", "#666666", "#e4e4e4"
BLUE, ORANGE, AQUA = "#257de0", "#f47230", "#00b894"
plt.rcParams.update({"font.family": ["Segoe UI", "DejaVu Sans"], "font.size": 12, "text.color": INK,
                     "axes.edgecolor": GRID, "xtick.color": MUTED, "ytick.color": MUTED, "axes.axisbelow": True})
SOURCE = "Source: {:,} unique acquisition agreements filed with the SEC, by signing date. 2026 covers January to October."


def canvas(title, subtitle, source, size=(10, 5.6), left=.07, cols=1):
    fig, ax = plt.subplots(1, cols, figsize=size, sharey=True)
    fig.subplots_adjust(left=left, right=.95, top=.82 if cols == 1 else .72, bottom=.15, wspace=.12)
    fig.text(.03, .93, title, fontsize=17, fontweight="bold")
    fig.text(.03, .875, subtitle, fontsize=12, color=MUTED)
    fig.text(.03, .03, source, fontsize=9.5, color=MUTED)
    for a in fig.axes:
        a.spines[["top", "right", "left"]].set_visible(False)
        a.tick_params(length=0)
    return fig, ax


def save(fig, name):
    fig.savefig(ASSETS / name, dpi=160, facecolor="white")
    plt.close(fig)


def spread_chart(f):
    fig, ax = canvas("AI wording took off in tech deals first, then spread", 'Share of acquisition agreements that mention "artificial intelligence"',
                     SOURCE.format(f["agreements"]) + " Tech = industry code of the filer.")
    fig.subplots_adjust(right=.80)
    years = list(f["ai_share"])
    for key, label, color in (("ai_share_tech", "Tech filers", ORANGE), ("ai_share_other", "All other filers", BLUE)):
        y = [f[key][k] for k in years]
        ax.plot(years, y, color=color, lw=2.2, marker="o", ms=7, mec="white", mew=1.5)
        ax.annotate(f"{label}\n{y[-1]:.0f}%", (years[-1], y[-1]), xytext=(12, 0), textcoords="offset points", va="center", fontweight="bold")
        for i in (4, 5):
            ax.annotate(f"{y[i]:.0f}%", (years[i], y[i]), xytext=(0, 9 if color == ORANGE else -18), textcoords="offset points", ha="center", color=MUTED, fontsize=10.5)
    ax.set_ylim(0, 60)
    ax.set_yticks(range(0, 61, 20), [f"{v}%" for v in range(0, 61, 20)])
    ax.grid(axis="y", color=GRID, lw=.8)
    save(fig, "ai-spread.png")


def clause_chart(f):
    names = {"compliance": "Follows AI laws,\nlicenses or policies", "secrets": "Limits secrets\nin AI tools", "ip_creation": "How AI was used\nto create IP",
             "training_data": "Rights to AI\ntraining data"}
    fig, axes = canvas("Four AI clauses that were almost absent in 2023", "Estimated share of all acquisition agreements with each clause; lines show 95% intervals",
                       SOURCE.format(f["agreements"]), cols=4)
    for ax, (key, label) in zip(axes, names.items()):
        years, est = list(f["clauses"][key]), list(f["clauses"][key].values())
        y = [e[0] for e in est]
        ax.bar(years, y, width=.62, color=BLUE)
        ax.errorbar(years, y, yerr=[[e[0] - e[1] for e in est], [e[2] - e[0] for e in est]], fmt="none", ecolor=INK, elinewidth=1.1, capsize=2.5)
        ax.set_title(label, loc="left", fontsize=12, fontweight="bold", pad=10)
        ax.annotate(f"{y[-1]:.0f}%", (years[-1], est[-1][2]), xytext=(0, 5), textcoords="offset points", ha="center", fontweight="bold")
        ax.grid(axis="y", color=GRID, lw=.8)
        ax.set_ylim(0, 27)
        ax.set_yticks([0, 10, 20], ["0%", "10%", "20%"])
        ax.set_xticks(range(4), ["’23", "’24", "’25", "’26"])
    save(fig, "ai-clauses.png")


def debt_chart(f):
    d = pd.read_csv(HERE / "data" / "deals.csv", dtype={"signed": str})
    d = d[(d.category == "compute_debt") & (d.amount_usd >= 1e9)].sort_values(["signed", "amount_usd"]).reset_index(drop=True)
    total, n = f["debt"]["total_bn"], f["debt"]["contracts"]
    fig, ax = canvas(f"${total:.0f} billion in loans and notes for AI computing", f"Debt contracts of $1 billion or more, in billions of dollars. These are {len(d)} of the {n} contracts in the total.",
                     "Source: 209 computing contracts chosen by a fixed rule. Amounts agreed at signing, not drawn. Four Nscale contracts ($4.1 billion) were filed unsigned.",
                     size=(10, 1.9 + .42 * len(d)), left=.28)
    top = {b: c for b, c in zip(d.groupby("recipient").amount_usd.sum().sort_values(ascending=False).index, (BLUE, ORANGE, AQUA))}
    ax.barh(d.index, d.amount_usd / 1e9, height=.64, color=[top.get(r, "#9a9a9a") for r in d.recipient])
    when = pd.to_datetime(d.signed.str[:7]).dt.strftime("%b %Y")
    ax.set_yticks(d.index, [f"{r}, {w}" for r, w in zip(d.recipient, when)], color=INK, fontsize=11)
    ax.invert_yaxis()
    for i, v in enumerate(d.amount_usd / 1e9):
        ax.annotate(f"{v:.1f}", (v, i), xytext=(6, 0), textcoords="offset points", va="center")
    ax.set_xticks([])
    ax.spines["bottom"].set_visible(False)
    save(fig, "compute-debt.png")


if __name__ == "__main__":
    f = findings.compute()
    spread_chart(f)
    clause_chart(f)
    if "debt" in f:
        debt_chart(f)
