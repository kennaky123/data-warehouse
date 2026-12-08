"""Deterministic generator for TechRetail external CSV and JSON feeds."""

import argparse
import csv
from datetime import date, timedelta
import json
import math
from pathlib import Path
import random

from app.config import get_settings
from scripts.reference_data import GEO_REGIONS, PRODUCTS, WAREHOUSES

DEFAULT_START_DATE = date(2023, 1, 1)
DEFAULT_END_DATE = date(2026, 12, 8)


def _validate_date_range(start_date: date, end_date: date) -> None:
    if end_date < start_date:
        raise ValueError(f"end_date ({end_date}) must be >= start_date ({start_date})")


def generate_geo_regions_csv(output_path: Path) -> int:
    """Write normalized Vietnam geography hierarchy rows to UTF-8/LF CSV."""
    output_path.parent.mkdir(parents=True, exist_ok=True)
    with output_path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.writer(handle, lineterminator="\n")
        writer.writerow(
            [
                "city_name",
                "province_name",
                "region_name",
                "country_name",
                "region_code",
                "population",
            ]
        )
        for geo in GEO_REGIONS:
            writer.writerow(
                [
                    geo.city_name,
                    geo.province_name,
                    geo.region_name,
                    geo.country_name,
                    geo.region_code,
                    geo.population,
                ]
            )
    return len(GEO_REGIONS)


def generate_exchange_rates_csv(
    output_path: Path,
    start_date: date = DEFAULT_START_DATE,
    end_date: date = DEFAULT_END_DATE,
) -> int:
    """Write deterministic daily VND/USD/EUR exchange rates to UTF-8/LF CSV."""
    _validate_date_range(start_date, end_date)
    output_path.parent.mkdir(parents=True, exist_ok=True)

    rng = random.Random(20261208)
    total_days = (end_date - start_date).days + 1
    row_count = 0

    with output_path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.writer(handle, lineterminator="\n")
        writer.writerow(["rate_date", "currency_code", "rate_to_vnd"])

        for day_idx in range(total_days):
            cur_date = start_date + timedelta(days=day_idx)
            date_iso = cur_date.isoformat()

            # Smooth bounded curve strictly inside [24500, 25400] for USD and [26500, 27800] for EUR
            usd_base = 24950.0 + 360.0 * math.sin(day_idx / 58.0) + rng.uniform(-75.0, 75.0)
            usd_rate = round(min(25400.0, max(24500.0, usd_base)), 4)

            eur_base = 27150.0 + 520.0 * math.cos(day_idx / 71.0) + rng.uniform(-110.0, 110.0)
            eur_rate = round(min(27800.0, max(26500.0, eur_base)), 4)

            writer.writerow([date_iso, "VND", "1.0000"])
            writer.writerow([date_iso, "USD", f"{usd_rate:.4f}"])
            writer.writerow([date_iso, "EUR", f"{eur_rate:.4f}"])
            row_count += 3

    return row_count


def generate_warehouse_stock_json(
    output_path: Path,
    start_date: date = DEFAULT_START_DATE,
    end_date: date = DEFAULT_END_DATE,
) -> int:
    """Write deterministic warehouse end-of-day stock snapshots to UTF-8/LF JSON."""
    _validate_date_range(start_date, end_date)
    output_path.parent.mkdir(parents=True, exist_ok=True)

    snapshot_dates = sorted(
        {
            max(start_date, end_date - timedelta(days=offset))
            for offset in (2, 1, 0)
        }
    )

    rng = random.Random(20261209)
    records: list[dict[str, object]] = []

    for snap_date in snapshot_dates:
        snap_iso = snap_date.isoformat()
        for warehouse in WAREHOUSES:
            for product in PRODUCTS:
                qty_on_hand = rng.randint(40, 280)
                qty_reserved = rng.randint(0, min(20, qty_on_hand))
                units_received = rng.randint(0, 40)
                units_sold_day = rng.randint(0, 25)
                records.append(
                    {
                        "snapshot_date": snap_iso,
                        "warehouse_code": warehouse.warehouse_code,
                        "sku": product.sku,
                        "quantity_on_hand": qty_on_hand,
                        "quantity_reserved": qty_reserved,
                        "units_received": units_received,
                        "units_sold_day": units_sold_day,
                    }
                )

    with output_path.open("w", encoding="utf-8", newline="\n") as handle:
        json.dump(records, handle, ensure_ascii=False, indent=2)
        handle.write("\n")

    return len(records)


def generate_all_external_files(
    output_dir: Path,
    start_date: date = DEFAULT_START_DATE,
    end_date: date = DEFAULT_END_DATE,
) -> dict[str, int]:
    """Generate all three external reference/feed files into output_dir."""
    _validate_date_range(start_date, end_date)
    output_dir.mkdir(parents=True, exist_ok=True)

    return {
        "geo_regions": generate_geo_regions_csv(output_dir / "geo_regions.csv"),
        "exchange_rates": generate_exchange_rates_csv(
            output_dir / "exchange_rates.csv",
            start_date=start_date,
            end_date=end_date,
        ),
        "warehouse_stock": generate_warehouse_stock_json(
            output_dir / "warehouse_stock_feed.json",
            start_date=start_date,
            end_date=end_date,
        ),
    }


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description="Generate TechRetail external CSV/JSON feeds.")
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=None,
        help="Target directory (defaults to Settings.external_data_dir).",
    )
    parser.add_argument(
        "--start-date",
        type=date.fromisoformat,
        default=DEFAULT_START_DATE,
        help="Start date (YYYY-MM-DD).",
    )
    parser.add_argument(
        "--end-date",
        type=date.fromisoformat,
        default=DEFAULT_END_DATE,
        help="End date (YYYY-MM-DD).",
    )
    args = parser.parse_args(argv)

    target_dir = args.output_dir or get_settings().external_data_dir
    counts = generate_all_external_files(
        target_dir,
        start_date=args.start_date,
        end_date=args.end_date,
    )
    print(json.dumps(counts, indent=2))


if __name__ == "__main__":
    main()
