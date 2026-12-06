import csv
from pathlib import Path

import matplotlib
matplotlib.use("Agg")

import matplotlib.pyplot as plt
import matplotlib.dates as mdates
from datetime import datetime

DATA = Path("data/processed")
OUT = Path("charts")
OUT.mkdir(parents=True, exist_ok=True)

DPI = 180

def load_csv(filename):
    path = DATA / filename

    with path.open("r", newline="", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))

    for row in rows:
        row["date"] = datetime.strptime(
            row["date"], "%Y-%m-%d"
        )

    return rows

def date_axis(ax):
    ax.xaxis.set_major_locator(mdates.AutoDateLocator())
    ax.xaxis.set_major_formatter(
        mdates.ConciseDateFormatter(ax.xaxis.get_major_locator())
    )
    ax.grid(True, alpha=0.25)
    ax.set_axisbelow(True)

def footer(fig, method):
    fig.text(
        0.01, 0.015,
        "Source: Federal Reserve Bank of St. Louis (FRED) | "
        "DTWEXBGS and DFII10 | "
        "Common daily observations: 2006-01-03 to 2026-11-27\n"
        f"Method: {method} | Gold Chart | "
        "DTWEXBGS is not ICE DXY.",
        fontsize=7,
        color="dimgray"
    )

def save(fig, filename):
    path = OUT / filename
    fig.savefig(
        path,
        dpi=DPI,
        bbox_inches="tight",
        facecolor="white"
    )
    plt.close(fig)

    if not path.exists() or path.stat().st_size < 10000:
        raise RuntimeError(f"Chart output failed: {path}")

    print(f"CREATED: {path}")
    print(f"SIZE: {path.stat().st_size:,} bytes")

def chart_base100():
    rows = load_csv("base_100.csv")

    dates = [r["date"] for r in rows]
    dollar = [float(r["DTWEXBGS_base_100"]) for r in rows]
    tips = [float(r["DFII10_base_100"]) for r in rows]

    fig, ax = plt.subplots(figsize=(14, 7))

    ax.plot(
        dates, dollar,
        label="US Broad Trade-Weighted Dollar Index",
        linewidth=1.5
    )
    ax.plot(
        dates, tips,
        label="10-Year TIPS Real Yield",
        linewidth=1.5
    )

    ax.axhline(100, linestyle="--", linewidth=1, alpha=0.7)

    ax.set_title(
        "US Dollar Index vs 10-Year TIPS Real Yield",
        fontsize=15,
        pad=18
    )
    ax.set_ylabel("Index (2006-01-03 = 100)")
    ax.set_xlabel("Observation date")
    ax.legend(loc="best")
    date_axis(ax)

    fig.text(
        0.5, 0.91,
        "Base-100 normalization | Common observations",
        ha="center",
        fontsize=9,
        color="dimgray"
    )

    footer(
        fig,
        "Value / baseline value × 100. "
        "TIPS index is a ratio of yield levels, not investment return."
    )

    fig.tight_layout(rect=[0, 0.07, 1, 0.94])
    save(fig, "01_base_100_comparison.png")

def chart_dual_axis():
    rows = load_csv("dual_axis.csv")

    dates = [r["date"] for r in rows]
    dollar = [float(r["DTWEXBGS_index_points"]) for r in rows]
    tips = [float(r["DFII10_percent"]) for r in rows]

    fig, ax1 = plt.subplots(figsize=(14, 7))
    ax2 = ax1.twinx()

    line1 = ax1.plot(
        dates, dollar,
        label="US Broad Trade-Weighted Dollar Index",
        linewidth=1.5
    )
    line2 = ax2.plot(
        dates, tips,
        label="10-Year TIPS Real Yield",
        linewidth=1.5,
        linestyle="--"
    )

    ax1.set_title(
        "US Dollar Index vs 10-Year TIPS Real Yield",
        fontsize=15,
        pad=18
    )

    ax1.set_xlabel("Observation date")
    ax1.set_ylabel("Dollar index (index points)")
    ax2.set_ylabel("10-Year TIPS real yield (%)")

    lines = line1 + line2
    ax1.legend(
        lines,
        [line.get_label() for line in lines],
        loc="best"
    )

    date_axis(ax1)

    footer(fig, "Original values | Separate vertical axes")

    fig.tight_layout(rect=[0, 0.07, 1, 1])
    save(fig, "02_dual_axis_comparison.png")

def chart_full_zscore():
    rows = load_csv("z_score_full_history.csv")

    dates = [r["date"] for r in rows]
    dollar = [float(r["DTWEXBGS_z_score"]) for r in rows]
    tips = [float(r["DFII10_z_score"]) for r in rows]

    fig, ax = plt.subplots(figsize=(14, 7))

    ax.plot(
        dates, dollar,
        label="US Broad Trade-Weighted Dollar Index",
        linewidth=1.3
    )
    ax.plot(
        dates, tips,
        label="10-Year TIPS Real Yield",
        linewidth=1.3
    )

    ax.axhline(0, linestyle="-", linewidth=1, alpha=0.7)
    ax.axhline(2, linestyle=":", linewidth=1, alpha=0.6)
    ax.axhline(-2, linestyle=":", linewidth=1, alpha=0.6)

    ax.set_title(
        "Dollar Index vs 10-Year TIPS — Full-History Z-Scores",
        fontsize=15,
        pad=18
    )
    ax.set_ylabel("Z-score (standard deviations)")
    ax.set_xlabel("Observation date")
    ax.legend(loc="best")
    date_axis(ax)

    footer(
        fig,
        "Full-history mean and population standard deviation (ddof=0)"
    )

    fig.tight_layout(rect=[0, 0.07, 1, 1])
    save(fig, "03_full_history_zscore.png")

def chart_rolling_zscore():
    rows = load_csv("z_score_rolling_252.csv")

    dates = []
    dollar = []
    tips = []

    for row in rows:
        if row["DTWEXBGS_rolling_z"] == "":
            continue

        dates.append(row["date"])
        dollar.append(float(row["DTWEXBGS_rolling_z"]))
        tips.append(float(row["DFII10_rolling_z"]))

    fig, ax = plt.subplots(figsize=(14, 7))

    ax.plot(
        dates, dollar,
        label="US Broad Trade-Weighted Dollar Index",
        linewidth=1.3
    )
    ax.plot(
        dates, tips,
        label="10-Year TIPS Real Yield",
        linewidth=1.3
    )

    ax.axhline(0, linestyle="-", linewidth=1, alpha=0.7)
    ax.axhline(2, linestyle=":", linewidth=1, alpha=0.6)
    ax.axhline(-2, linestyle=":", linewidth=1, alpha=0.6)

    ax.set_title(
        "Dollar Index vs 10-Year TIPS — Rolling Z-Scores",
        fontsize=15,
        pad=18
    )
    ax.set_ylabel("Rolling Z-score (standard deviations)")
    ax.set_xlabel("Observation date")
    ax.legend(loc="best")
    date_axis(ax)

    footer(
        fig,
        "252-observation rolling window; population standard deviation. "
        "Current observation included."
    )

    fig.tight_layout(rect=[0, 0.07, 1, 1])
    save(fig, "04_rolling_252_zscore.png")

def main():
    print("\nGOLD CHART — CHART RENDERING")
    print("=" * 48)

    chart_base100()
    chart_dual_axis()
    chart_full_zscore()
    chart_rolling_zscore()

    print("\nCHART FILE VALIDATION")
    print("-" * 48)

    for path in sorted(OUT.glob("*.png")):
        with path.open("rb") as f:
            signature = f.read(8)

        valid = signature == b"\x89PNG\r\n\x1a\n"

        print(
            path.name,
            "| PNG signature:", "VALID" if valid else "INVALID",
            "| Bytes:", path.stat().st_size
        )

        if not valid:
            raise RuntimeError(f"Invalid PNG: {path}")

    print("\nALL FOUR CHARTS GENERATED SUCCESSFULLY.")

if __name__ == "__main__":
    main()
