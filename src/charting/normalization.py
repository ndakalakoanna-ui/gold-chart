import csv
import json
import math
import sqlite3
import hashlib
from pathlib import Path
from datetime import datetime, timezone

DB = Path("database/gold_chart.db")
OUT = Path("data/processed")
OUT.mkdir(parents=True, exist_ok=True)

BASELINE_DATE = "2006-01-03"
ROLLING_WINDOW = 252

def population_zscore(values):
    mean = sum(values) / len(values)
    variance = sum((x - mean) ** 2 for x in values) / len(values)
    std = math.sqrt(variance)

    if std == 0:
        return mean, std, None

    return mean, std, None

def write_csv(filename, headers, rows):
    path = OUT / filename

    with path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(headers)
        writer.writerows(rows)

    digest = hashlib.sha256(path.read_bytes()).hexdigest()

    print(f"\nCREATED: {path}")
    print(f"Rows: {len(rows)}")
    print(f"SHA256: {digest}")

    return path

def main():
    print("\nGOLD CHART — NORMALIZATION ENGINE")
    print("=" * 52)

    if not DB.exists():
        raise FileNotFoundError(f"Database not found: {DB}")

    with sqlite3.connect(DB) as conn:
        records = conn.execute("""
            SELECT
                d.observation_date,
                d.value,
                t.value
            FROM macro_observations d
            INNER JOIN macro_observations t
                ON d.observation_date = t.observation_date
            WHERE d.indicator_code = 'DTWEXBGS'
              AND t.indicator_code = 'DFII10'
            ORDER BY d.observation_date
        """).fetchall()

    if not records:
        raise RuntimeError("No common observations found.")

    dates = [r[0] for r in records]
    dollar = [float(r[1]) for r in records]
    tips = [float(r[2]) for r in records]

    print("Common observations:", len(records))
    print("Start:", dates[0])
    print("End:", dates[-1])

    # Locate the exact baseline observation.
    if BASELINE_DATE not in dates:
        raise RuntimeError(
            f"Baseline date {BASELINE_DATE} is unavailable."
        )

    baseline_index = dates.index(BASELINE_DATE)
    dollar_base = dollar[baseline_index]
    tips_base = tips[baseline_index]

    if dollar_base == 0 or tips_base == 0:
        raise RuntimeError("A Base-100 baseline cannot be zero.")

    print("\nBASELINE")
    print("Date:", BASELINE_DATE)
    print("Dollar:", dollar_base)
    print("TIPS:", tips_base)

    # 1. Base-100 normalization.
    base_rows = []

    for date, d, t in zip(dates, dollar, tips):
        base_rows.append([
            date,
            round((d / dollar_base) * 100, 8),
            round((t / tips_base) * 100, 8),
        ])

    write_csv(
        "base_100.csv",
        ["date", "DTWEXBGS_base_100", "DFII10_base_100"],
        base_rows,
    )

    # 2. Original values for dual-axis charting.
    dual_rows = [
        [date, d, t]
        for date, d, t in zip(dates, dollar, tips)
    ]

    write_csv(
        "dual_axis.csv",
        ["date", "DTWEXBGS_index_points", "DFII10_percent"],
        dual_rows,
    )

    # 3. Full-history Z-scores.
    d_mean = sum(dollar) / len(dollar)
    t_mean = sum(tips) / len(tips)

    d_std = math.sqrt(
        sum((x - d_mean) ** 2 for x in dollar) / len(dollar)
    )
    t_std = math.sqrt(
        sum((x - t_mean) ** 2 for x in tips) / len(tips)
    )

    if d_std == 0 or t_std == 0:
        raise RuntimeError("Cannot calculate Z-scores with zero variance.")

    full_rows = []

    for date, d, t in zip(dates, dollar, tips):
        full_rows.append([
            date,
            round((d - d_mean) / d_std, 8),
            round((t - t_mean) / t_std, 8),
        ])

    write_csv(
        "z_score_full_history.csv",
        ["date", "DTWEXBGS_z_score", "DFII10_z_score"],
        full_rows,
    )

    # 4. Rolling Z-scores.
    # Uses the current observation and previous 251 observations.
    # Population standard deviation (ddof=0).
    rolling_rows = []

    for i in range(len(records)):
        if i + 1 < ROLLING_WINDOW:
            rolling_rows.append([dates[i], "", ""])
            continue

        d_window = dollar[i - ROLLING_WINDOW + 1:i + 1]
        t_window = tips[i - ROLLING_WINDOW + 1:i + 1]

        d_avg = sum(d_window) / ROLLING_WINDOW
        t_avg = sum(t_window) / ROLLING_WINDOW

        d_sd = math.sqrt(
            sum((x - d_avg) ** 2 for x in d_window)
            / ROLLING_WINDOW
        )
        t_sd = math.sqrt(
            sum((x - t_avg) ** 2 for x in t_window)
            / ROLLING_WINDOW
        )

        d_z = "" if d_sd == 0 else round(
            (dollar[i] - d_avg) / d_sd, 8
        )
        t_z = "" if t_sd == 0 else round(
            (tips[i] - t_avg) / t_sd, 8
        )

        rolling_rows.append([dates[i], d_z, t_z])

    write_csv(
        "z_score_rolling_252.csv",
        ["date", "DTWEXBGS_rolling_z", "DFII10_rolling_z"],
        rolling_rows,
    )

    # Quality and interpretation warnings.
    negative_tips = sum(x < 0 for x in tips)
    zero_tips = sum(x == 0 for x in tips)

    metadata = {
        "project": "Gold Chart",
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "observations": len(records),
        "start_date": dates[0],
        "end_date": dates[-1],
        "baseline_date": BASELINE_DATE,
        "baseline_values": {
            "DTWEXBGS": dollar_base,
            "DFII10": tips_base,
        },
        "latest_common_values": {
            "date": dates[-1],
            "DTWEXBGS": dollar[-1],
            "DFII10": tips[-1],
        },
        "base_100_latest": {
            "DTWEXBGS": base_rows[-1][1],
            "DFII10": base_rows[-1][2],
        },
        "full_history_zscore_latest": {
            "DTWEXBGS": full_rows[-1][1],
            "DFII10": full_rows[-1][2],
        },
        "rolling_window_observations": ROLLING_WINDOW,
        "rolling_standard_deviation": "population (ddof=0)",
        "full_history_standard_deviation": "population (ddof=0)",
        "negative_tips_observations": negative_tips,
        "zero_tips_observations": zero_tips,
        "warnings": [
            "DFII10 Base-100 is a ratio of yield levels, not an investment return.",
            "Z-scores describe relative statistical position, not direction or causation.",
            "Rolling Z-scores use the current observation and previous observations.",
            "Only dates with actual observations for both indicators are included."
        ],
    }

    metadata_path = OUT / "normalization_metadata.json"
    metadata_path.write_text(
        json.dumps(metadata, indent=4),
        encoding="utf-8"
    )

    print(f"\nCREATED: {metadata_path}")

    print("\nLATEST NORMALIZED VALUES")
    print("-" * 42)
    print("Date:", dates[-1])
    print("Dollar Base-100:", base_rows[-1][1])
    print("TIPS Base-100:", base_rows[-1][2])
    print("Dollar full-history Z:", full_rows[-1][1])
    print("TIPS full-history Z:", full_rows[-1][2])
    print("Dollar rolling Z:", rolling_rows[-1][1])
    print("TIPS rolling Z:", rolling_rows[-1][2])

    print("\nTIPS DATA QUALITY")
    print("Negative yield observations:", negative_tips)
    print("Zero yield observations:", zero_tips)

    print("\nNORMALIZATION COMPLETE")
    print("Raw database was not modified.")
    print("Output directory:", OUT)

if __name__ == "__main__":
    main()
