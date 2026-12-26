"""Draw the four charts from output/ and data/.   Usage: python charts.py   (offline, seconds)

Square, 2160 x 2160 pixels, with text large enough to read on a phone. Intervals and caveats are in the README.
"""
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

import findings
from scraper import HERE

ASSETS = HERE / "docs" / "assets"
INK, MUTED, GRID, PALE = "#191919", "#5c5c5c", "#e4e4e4", "#b9bec6"
BLUE, ORANGE = "#257de0", "#f47230"
TITLE, TEXT, NUMBER = 31, 20, 25
plt.rcParams.update({"font.family": ["Segoe UI", "DejaVu Sans"], "font.size": TEXT, "text.color": INK, "axes.edgecolor": GRID,
                     "xtick.color": MUTED, "ytick.color": INK, "axes.axisbelow": True})


def canvas(title, subtitle, left=.07, right=.93, bottom=.1):
    fig, ax = plt.subplots(figsize=(9, 9))
    fig.subplots_adjust(left=left, right=right, top=.72, bottom=bottom)
    fig.text(.07, .94, title, fontsize=TITLE, fontweight="bold", va="top", linespacing=1.15)
    fig.text(.07, .805, subtitle, fontsize=TEXT, color=MUTED, va="top")
    ax.spines[["top", "right", "left"]].set_visible(False)
    ax.tick_params(length=0)
    return fig, ax


def save(fig, name):
    fig.savefig(ASSETS / name, dpi=240, facecolor="white")
    plt.close(fig)


def growth_chart(f):
    share = {y: v for y, v in f["ai_share"].items()}
    fig, ax = canvas("AI is now in about 1 in 3\nacquisition agreements", "Share that mention “artificial intelligence”")
    ax.bar(list(share), list(share.values()), width=.72, color=[BLUE if y == "2026" else PALE for y in share])
    for y, v in share.items():
        ax.annotate(f"{v:.0f}%" if v >= 1 else "<1%", (y, v), xytext=(0, 7), textcoords="offset points", ha="center", fontsize=NUMBER, fontweight="bold")
    ax.set_yticks([])
    ax.set_ylim(0, 36)
    save(fig, "ai-growth.png")


def clause_chart(f):
    names = {"compliance": "Follows AI laws and policies", "ip_creation": "How AI was used to create IP", "secrets": "Limits secrets in AI tools",
             "training_data": "Rights to AI training data"}
    fig, ax = canvas("Buyers now want\npromises about AI", "Share of acquisition agreements with each clause", bottom=.05)
    for i, (key, label) in enumerate(names.items()):
        old, new = (f["clauses"][key][y][0] for y in ("2023", "2026"))
        ax.text(0, i - .36, label, fontweight="bold", va="center")
        ax.barh(i, new, height=.34, color=BLUE)
        ax.barh(i + .29, old, height=.14, color=PALE)
        ax.text(new + .4, i, f"{new:.0f}% in 2026", va="center", fontsize=NUMBER - 2, fontweight="bold")
        ax.text(old + .4, i + .29, "under 1% in 2023" if old < 1 else f"{old:.0f}% in 2023", va="center", fontsize=TEXT - 2, color=MUTED)
    ax.set_xlim(0, 28)
    ax.set_ylim(3.5, -.55)
    ax.set_xticks([])
    ax.set_yticks([])
    ax.spines["bottom"].set_visible(False)
    save(fig, "ai-clauses.png")


def spread_chart(f):
    fig, ax = canvas("AI took off in tech deals,\nthen spread", "Agreements that mention “artificial intelligence”", left=.12, right=.72)
    years = list(f["ai_share"])[3:]
    for key, label, color, dx, dy in (("ai_share_tech", "Tech\ncompanies", ORANGE, -34, 8), ("ai_share_other", "Everyone\nelse", BLUE, 6, -36)):
        y = [f[key][k] for k in years]
        ax.plot(years, y, color=color, lw=5, marker="o", ms=13, mec="white", mew=2.5, clip_on=False)
        for x, v in zip(years[:-1], y):
            ax.annotate(f"{v:.0f}%", (x, v), xytext=(dx, dy), textcoords="offset points", ha="center", color=MUTED)
        ax.annotate(f"{y[-1]:.0f}%", (years[-1], y[-1]), xytext=(18, 0), textcoords="offset points", va="center", fontsize=NUMBER, fontweight="bold", annotation_clip=False)
        ax.annotate(label, (years[-1], y[-1]), xytext=(78, 0), textcoords="offset points", va="center", annotation_clip=False)
    ax.set_ylim(-4, 54)
    ax.set_yticks([])
    save(fig, "ai-spread.png")


def debt_chart(f):
    debt = f["debt"]
    fig, ax = canvas(f"${debt['total_bn']:.0f} billion in debt\nfor AI computing", "Loans and notes in SEC filings", left=.27, bottom=.07)
    names, values = list(debt["by_borrower_bn"]), list(debt["by_borrower_bn"].values())
    ax.barh(names, values, height=.6, color=[BLUE] + [PALE] * (len(names) - 1))
    for i, v in enumerate(values):
        ax.annotate(f"${v:.1f}B", (v, i), xytext=(9, 0), textcoords="offset points", va="center", fontsize=NUMBER, fontweight="bold")
    ax.invert_yaxis()
    ax.set_xlim(0, max(values) * 1.22)
    ax.set_xticks([])
    ax.tick_params(axis="y", labelsize=TEXT + 1)
    ax.spines["bottom"].set_visible(False)
    save(fig, "compute-debt.png")


if __name__ == "__main__":
    f = findings.compute()
    growth_chart(f)
    clause_chart(f)
    spread_chart(f)
    debt_chart(f)
