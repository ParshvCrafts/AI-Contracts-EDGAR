"""Draw the README charts from output/ and data/.   Usage: python charts.py   (offline, seconds)"""
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd

import deals
from scraper import HERE, OUT

ASSETS = HERE / "docs" / "assets"
INK, MUTED, GRID = "#191919", "#666666", "#e4e4e4"
BLUE, ORANGE, AQUA = "#257de0", "#f47230", "#00b894"
plt.rcParams.update({"font.family": ["Segoe UI", "DejaVu Sans"], "font.size": 12, "text.color": INK,
                     "axes.edgecolor": GRID, "xtick.color": MUTED, "ytick.color": MUTED, "axes.axisbelow": True})


def canvas(title, subtitle, source, size=(10, 5.6), left=.07):
    fig, ax = plt.subplots(figsize=size)
    fig.subplots_adjust(left=left, right=.95, top=.80, bottom=.15)
    fig.text(.03, .93, title, fontsize=17, fontweight="bold")
    fig.text(.03, .875, subtitle, fontsize=12, color=MUTED)
    fig.text(.03, .03, source, fontsize=9.5, color=MUTED)
    ax.spines[["top", "right", "left"]].set_visible(False)
    ax.tick_params(length=0)
    return fig, ax


def save(fig, name):
    fig.savefig(ASSETS / name, dpi=160, facecolor="white")
    plt.close(fig)


def merger_shares():
    """% of merger agreements filed each year that contain a phrase."""
    t = pd.read_csv(OUT / "trend_merger.csv", keep_default_na=False)
    t = t.assign(year=t.month.str[:4].astype(int)).pivot_table(index="year", columns="phrase", values="exhibits", aggfunc="sum")
    return t.div(t["all"], axis=0) * 100


def trend_chart():
    s = merger_shares().loc[2015:]
    fig, ax = canvas("AI went from absent to more than 1 in 4 SEC-filed merger agreements",
                     "Share of merger agreements filed each year that contain each phrase",
                     "All EX-2 merger agreements in SEC EDGAR full-text search, Jan 2015 to Oct 2026 (*n = 731). "
                     "\u201cOpen source\u201d is a comparison phrase.", left=.07)
    for phrase, color, offset in (("open source", ORANGE, (0, 12)), ("artificial intelligence", BLUE, (-32, -12))):
        ax.plot(s.index, s[phrase], color=color, lw=2.5, solid_capstyle="round")
        ax.plot(2026, s[phrase][2026], "o", ms=9, color=color, mec="white", mew=2, clip_on=False, zorder=5)
        ax.annotate(f"\u201c{phrase}\u201d {s[phrase][2026]:.0f}%", (2026, s[phrase][2026]), offset,
                    textcoords="offset points", ha="right", fontweight="bold")
    ax.set(xlim=(2014.8, 2026.2), ylim=(0, 50), xticks=range(2015, 2027), yticks=range(0, 51, 10))
    ax.set_xticklabels([*map(str, range(2015, 2026)), "2026*"])
    ax.yaxis.set_major_formatter("{x:.0f}%")
    ax.grid(axis="y", color=GRID, lw=.8)
    save(fig, "merger-ai-trend.png")


def secrets_chart():
    c = pd.read_csv(OUT / "merger_ai_clauses.csv", keep_default_na=False)
    g = (c.no_secrets_in_ai_tools != "").groupby(c.filed.str[:4]).agg(["sum", "size"])
    fig, ax = canvas("A new contract clause: keep secrets out of AI tools",
                     "Share of acquisition agreements with 5+ AI mentions that restrict putting secrets into AI tools",
                     "346 unique agreements filed with the SEC. *Through October 2026. Clauses found by a text rule.")
    share = g["sum"] / g["size"] * 100
    ax.bar(range(len(g)), share, width=.32, color=BLUE)
    for i, (n, size) in enumerate(g.itertuples(index=False)):
        ax.text(i, share.iloc[i] + 1, f"{share.iloc[i]:.0f}%", ha="center", fontweight="bold", fontsize=14)
    ax.set(ylim=(0, 45), yticks=[], xticks=range(len(g)))
    ax.set_xticklabels([f"{y}{'*' if y == '2026' else ''}\n{n} of {size}" for y, (n, size) in zip(g.index, g.itertuples(index=False))])
    save(fig, "secrets-clause.png")


def loans_chart():
    rows = sorted((r for r in deals.rows() if r["type"] == "GPU loan"), key=lambda r: r["agreement_date"], reverse=True)
    total = sum(int(r["max_usd"]) for r in rows) / 1e9
    fig, ax = canvas(f"${total:.1f} billion of loans to finance AI servers, from {len(rows)} filed contracts",
                     "Amount committed in each credit agreement, by signing date ($ billions)",
                     "Commitments, not amounts drawn. Two Aug 2026 Nscale copies are unsigned. Only loans whose full contract was filed on SEC EDGAR and found by this search.",
                     size=(10, 6.2), left=.13)
    colors = {"CoreWeave": BLUE, "Nscale": ORANGE, "IREN": AQUA}
    for i, r in enumerate(rows):
        v = int(r["max_usd"]) / 1e9
        ax.barh(i, v, height=.55, color=colors[r["recipient"]])
        ax.text(v + .1, i, f"{v:.1f}", va="center", fontweight="bold")
    ax.set(yticks=range(len(rows)), xticks=[], xlim=(0, 9.2))
    ax.spines["bottom"].set_visible(False)
    ax.set_yticklabels([pd.Timestamp(r["agreement_date"]).strftime("%b %Y") for r in rows], color=INK)
    ax.legend([plt.Rectangle((0, 0), 1, 1, color=c) for c in colors.values()], colors, frameon=False, loc="lower right",
              title="Borrower", title_fontproperties={"weight": "bold"}, alignment="left")
    save(fig, "gpu-loans.png")


if __name__ == "__main__":
    ASSETS.mkdir(parents=True, exist_ok=True)
    trend_chart(), secrets_chart(), loans_chart()
    print(merger_shares().round(1).to_string())
