import csv
import hashlib
import math
import sqlite3
import subprocess
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DB_PATH = ROOT / "database" / "gold_chart.db"
RAW_DIR = ROOT / "data" / "raw" / "fred"

SERIES = ["DTWEXBGS", "DFII10"]
START_DATE = "2006-01-03"


def utc_now():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def download_series(code):
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    final_path = RAW_DIR / f"{code}_{stamp}.csv"
    temp_path = RAW_DIR / f"{code}_{stamp}.part"

    url = (
        "https://fred.stlouisfed.org/graph/fredgraph.csv"
        f"?id={code}&cosd={START_DATE}"
    )

    command = [
        "curl",
        "--http1.1",
        "--location",
        "--fail",
        "--silent",
        "--show-error",
        "--connect-timeout", "20",
        "--max-time", "180",
        "--retry", "2",
        "--retry-all-errors",
        "--output", str(temp_path),
        "--write-out", "%{http_code}",
        url,
    ]

    print(f"Downloading {code} through curl...")

    result = subprocess.run(
        command,
        capture_output=True,
        text=True,
        timeout=210
    )

    if result.returncode != 0:
        temp_path.unlink(missing_ok=True)
        raise RuntimeError(
            f"curl failed ({result.returncode}): "
            f"{result.stderr.strip()}"
        )

    status = result.stdout.strip()

    if status != "200":
        temp_path.unlink(missing_ok=True)
        raise RuntimeError(f"Unexpected HTTP status: {status}")

    if not temp_path.exists() or temp_path.stat().st_size == 0:
        temp_path.unlink(missing_ok=True)
        raise RuntimeError("Downloaded file is empty.")

    content = temp_path.read_bytes()
    text = content.decode("utf-8-sig")

    first_line = text.splitlines()[0] if text.splitlines() else ""

    if first_line.strip() != f"observation_date,{code}":
        temp_path.unlink(missing_ok=True)
        raise RuntimeError(
            f"Unexpected CSV header: {first_line}"
        )

    temp_path.replace(final_path)

    digest = hashlib.sha256(content).hexdigest()

    print("HTTP status:", status)
    print("File size:", len(content), "bytes")
    print("SHA256:", digest)
    print("Saved:", final_path.name)

    return text


def import_series(conn, source_id, code, text):
    reader = csv.DictReader(text.splitlines())

    received = 0
    saved = 0
    skipped = 0
    retrieved = utc_now()

    for row in reader:
        received += 1

        date = (row.get("observation_date") or "").strip()
        raw_value = (row.get(code) or "").strip()

        if not date or not raw_value or raw_value == ".":
            skipped += 1
            continue

        try:
            value = float(raw_value)
        except ValueError:
            skipped += 1
            continue

        if not math.isfinite(value):
            skipped += 1
            continue

        try:
            datetime.strptime(date, "%Y-%m-%d")
        except ValueError:
            skipped += 1
            continue

        conn.execute("""
            INSERT INTO macro_observations (
                indicator_code,
                observation_date,
                value,
                retrieved_at,
                source_id,
                quality_status
            )
            VALUES (?, ?, ?, ?, ?, 'source_observation')
            ON CONFLICT(
                indicator_code,
                observation_date,
                source_id
            )
            DO UPDATE SET
                value = excluded.value,
                retrieved_at = excluded.retrieved_at,
                quality_status = 'source_observation'
        """, (
            code, date, value, retrieved, source_id
        ))

        saved += 1

    return received, saved, skipped


def main():
    print("\nGOLD CHART — FRED DATA IMPORT")
    print("=" * 48)
    print("Downloader: curl")
    print("Start date:", START_DATE)

    RAW_DIR.mkdir(parents=True, exist_ok=True)

    with sqlite3.connect(DB_PATH) as conn:
        conn.execute("PRAGMA foreign_keys = ON")

        source = conn.execute("""
            SELECT source_id
            FROM data_sources
            WHERE source_name = 'FRED'
        """).fetchone()

        if not source:
            raise RuntimeError("FRED source is not registered.")

        source_id = source[0]

        for code in SERIES:
            print("\n" + "-" * 44)
            print("INDICATOR:", code)

            cursor = conn.execute("""
                INSERT INTO ingestion_runs (
                    source_id,
                    indicator_code,
                    started_at,
                    status
                )
                VALUES (?, ?, ?, 'running')
            """, (source_id, code, utc_now()))

            run_id = cursor.lastrowid
            conn.commit()

            try:
                text = download_series(code)

                received, saved, skipped = import_series(
                    conn, source_id, code, text
                )

                conn.execute("""
                    UPDATE ingestion_runs
                    SET completed_at = ?,
                        records_received = ?,
                        records_saved = ?,
                        status = 'success'
                    WHERE run_id = ?
                """, (
                    utc_now(), received, saved, run_id
                ))

                conn.commit()

                coverage = conn.execute("""
                    SELECT COUNT(*),
                           MIN(observation_date),
                           MAX(observation_date)
                    FROM macro_observations
                    WHERE indicator_code = ?
                """, (code,)).fetchone()

                print("\nIMPORT SUCCESS")
                print("CSV rows:", received)
                print("Valid rows processed:", saved)
                print("Missing/invalid rows skipped:", skipped)
                print("Database observations:", coverage[0])
                print("First observation:", coverage[1])
                print("Latest observation:", coverage[2])

            except Exception as error:
                conn.rollback()

                conn.execute("""
                    UPDATE ingestion_runs
                    SET completed_at = ?,
                        status = 'failed',
                        error_message = ?
                    WHERE run_id = ?
                """, (
                    utc_now(), str(error)[:1000], run_id
                ))

                conn.commit()

                print("\nIMPORT FAILED:", code)
                print(error)

        print("\n" + "=" * 48)
        print("FINAL DATABASE CHECK")

        for code in SERIES:
            result = conn.execute("""
                SELECT COUNT(*),
                       MIN(observation_date),
                       MAX(observation_date)
                FROM macro_observations
                WHERE indicator_code = ?
            """, (code,)).fetchone()

            print(
                f"{code}: {result[0]} observations | "
                f"{result[1]} to {result[2]}"
            )

        print("\nLATEST INGESTION RUNS")

        for row in conn.execute("""
            SELECT run_id, indicator_code, status,
                   records_received, records_saved, error_message
            FROM ingestion_runs
            ORDER BY run_id DESC
            LIMIT 2
        """):
            print(row)


if __name__ == "__main__":
    main()
