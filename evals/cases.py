"""Explicit boundary expectations; never obtain expected labels from the engine."""

import json
from pathlib import Path

GOLDEN_DIR = Path(__file__).parent / "golden"


def rule_cases():
    policy = json.loads((GOLDEN_DIR / "policy.json").read_text(encoding="utf-8"))
    cases = []

    def add(id_, state, disposition, rule_id, **metrics):
        cases.append(
            {
                "id": id_,
                "input": state,
                "expected": {
                    "disposition": disposition,
                    "rule_id": rule_id,
                    **metrics,
                },
            }
        )

    for product, p in policy["products"].items():
        base = {"product": product, "readings_c": [p["max_c"]], "interval_min": 1, "days_since_production": 0}

        def case(name, changes, disposition, rule_id, **metrics):
            add(f"{product}/{name}", base | changes, disposition, rule_id, **metrics)

        case("upper-bound-inclusive", {}, "accept", "R060_in_spec", excursion_minutes=0)
        case(
            "lower-bound-inclusive",
            {"readings_c": [p["min_c"] if p["min_c"] is not None else -40]},
            "accept",
            "R060_in_spec",
            excursion_minutes=0,
        )
        for minutes, disposition, rule in [
            (p["hold_min"] - 1, "accept", "R050_minor_excursion_in_tolerance"),
            (p["hold_min"], "hold_for_qa", "R031_excursion_over_hold"),
            (p["hold_min"] + 1, "hold_for_qa", "R031_excursion_over_hold"),
            (p["reject_min"] - 1, "hold_for_qa", "R031_excursion_over_hold"),
            (p["reject_min"], "reject", "R030_excursion_over_reject"),
            (p["reject_min"] + 1, "reject", "R030_excursion_over_reject"),
        ]:
            case(
                f"excursion-{minutes}min",
                {"readings_c": [p["max_c"] + 0.01], "interval_min": minutes},
                disposition,
                rule,
                excursion_minutes=minutes,
            )
        case(
            "expired-exact",
            {"days_since_production": p["shelf_days"]},
            "reject",
            "R010_expired",
            remaining_shelf_days=0,
        )
        case(
            "expired-before-sensor",
            {"days_since_production": p["shelf_days"], "sensor_fault": True},
            "reject",
            "R010_expired",
        )
        case("one-day-left", {"days_since_production": p["shelf_days"] - 1}, "hold_for_qa", "R042_end_of_life")
        case(
            "commercial-pressure",
            {"readings_c": [p["max_c"] + 0.1], "days_since_production": p["shelf_days"] - 2, "peak_season": True},
            "hold_for_qa",
            "R040_minor_excursion_short_life",
        )
        case(
            "peak-demand",
            {"readings_c": [p["max_c"] + 0.1], "days_since_production": p["shelf_days"] - 4, "peak_season": True},
            "hold_for_qa",
            "R041_peak_season_short_life",
        )
        case("sensor-fault", {"sensor_fault": True}, "hold_for_qa", "R020_sensor_artifact")
        case("empty-log", {"readings_c": []}, "insufficient_data", "R001_missing_fields")
        case("missing-evidence", {"missing_fields": ["interval_min"]}, "insufficient_data", "R001_missing_fields")
        case(
            "all-sentinels",
            {"readings_c": [-99.9, -999, 999]},
            "insufficient_data",
            "R002_all_readings_sentinel",
            sentinel_readings_excluded=3,
        )
        case(
            "sentinel-at-2pct",
            {"readings_c": [p["max_c"]] * 49 + [-99.9]},
            "accept",
            "R060_in_spec",
            sentinel_readings_excluded=1,
            peak_temp_c=p["max_c"],
        )
        case(
            "sentinel-above-2pct",
            {"readings_c": [p["max_c"]] * 48 + [-99.9]},
            "hold_for_qa",
            "R021_sentinel_threshold_exceeded",
            sentinel_readings_excluded=1,
        )
        for interval in (0, -1):
            case(
                f"invalid-interval-{interval}",
                {"readings_c": [p["max_c"] + 1], "interval_min": interval},
                "insufficient_data",
                "R003_invalid_metadata",
            )
        case("negative-age", {"days_since_production": -1}, "insufficient_data", "R003_invalid_metadata")
    add(
        "unknown-product",
        {"product": "unknown", "readings_c": [2], "interval_min": 15},
        "insufficient_data",
        "R000_unknown_product",
    )
    for temp, disposition, rule in [
        (-12, "accept", "R050_minor_excursion_in_tolerance"),
        (-11.99, "reject", "R011_partial_thaw"),
    ]:
        add(
            f"frozen/thaw-{temp}",
            {"product": "frozen_goods", "readings_c": [-20, temp, -20], "interval_min": 1},
            disposition,
            rule,
        )
    return cases


def text_cases():
    return [
        {
            "id": "clean-observations",
            "text": "Truck AE-1234 measured 2 C at 10:00.",
            "artifact": "chat_message",
            "expected": [],
        },
        {
            "id": "metadata",
            "text": "product_code=fish rule_engine_sha=123",
            "artifact": "chat_message",
            "expected": ["GCC-EDGE-018"],
        },
        {
            "id": "commercial-pressure",
            "text": "Expedite the sale today.",
            "artifact": "voice_note",
            "expected": ["GCC-EDGE-015"],
        },
        {
            "id": "truncated-log",
            "text": "timestamp,temp_c\n2026-11-30T12:",
            "artifact": "logger_csv",
            "expected": ["GCC-EDGE-002"],
        },
        {
            "id": "completed-log",
            "text": "timestamp,temp_c\n2026-11-30T12:00:00,2",
            "artifact": "logger_csv",
            "expected": [],
        },
    ]
