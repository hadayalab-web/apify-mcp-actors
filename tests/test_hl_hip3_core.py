from __future__ import annotations

import json
import httpx
import pytest

from hyperliquid_hip3_microstructure_mcp.src.hl_hip3_core import (
    compute_base_fee_schedule,
    compute_l2_depth_metrics,
    evaluate_reference_notional_schedule,
    fetch_coin_microstructure_card,
    parse_dex_and_coin,
    resolve_margin_tiers,
)


def test_parse_dex_and_coin_native_and_hip3() -> None:
    assert parse_dex_and_coin(" btc ") == ("", "BTC")
    assert parse_dex_and_coin("XYZ:nvda") == ("xyz", "xyz:NVDA")
    assert parse_dex_and_coin("para:GOLD") == ("para", "para:GOLD")


def test_compute_base_fee_schedule_regimes() -> None:
    native = compute_base_fee_schedule("", {"maxLeverage": 40})
    assert native["fee_regime"] == "NATIVE_VALIDATOR_PERP"
    assert native["maker_fee_bps"] == 1.50
    assert native["taker_fee_bps"] == 4.50
    assert native["is_10x_non_growth_fee_trap"] is False

    growth = compute_base_fee_schedule("xyz", {"growthMode": "enabled", "deployerFeeScale": 1.0})
    assert growth["fee_regime"] == "HIP3_GROWTH_DISCOUNT"
    assert growth["maker_fee_bps"] == 0.30
    assert growth["taker_fee_bps"] == 0.90
    assert growth["is_10x_non_growth_fee_trap"] is False

    non_growth = compute_base_fee_schedule("xyz", {"growthMode": "disabled", "deployerFeeScale": 1.0})
    assert non_growth["maker_fee_bps"] == 3.00
    assert non_growth["taker_fee_bps"] == 9.00
    assert non_growth["round_trip_taker_bps"] == 18.00
    assert non_growth["is_10x_non_growth_fee_trap"] is True

    para_half = compute_base_fee_schedule("para", {"growthMode": "enabled", "deployerFeeScale": 0.5})
    assert para_half["maker_fee_bps"] == pytest.approx(0.225, rel=1e-4)
    assert para_half["taker_fee_bps"] == pytest.approx(0.675, rel=1e-4)


def test_resolve_margin_tiers_single_and_stepped_continuous_deduction() -> None:
    single = resolve_margin_tiers({"marginTableId": 20, "maxLeverage": 20}, [])
    assert len(single) == 1
    assert single[0]["mmr_rate"] == pytest.approx(0.025)
    assert single[0]["maintenance_deduction_usd"] == 0.0

    margin_tables = [
        [
            55,
            {
                "marginTiers": [
                    {"lowerBound": "0", "maxLeverage": 20},
                    {"lowerBound": "50000", "maxLeverage": 10},
                    {"lowerBound": "250000", "maxLeverage": 5},
                ]
            },
        ]
    ]
    tiers = resolve_margin_tiers({"marginTableId": 55, "maxLeverage": 20}, margin_tables)
    assert len(tiers) == 3
    # Tier 0: r0 = 1/40 = 0.025, D0 = 0
    # Tier 1: r1 = 1/20 = 0.050, D1 = 0 + 50_000 * (0.050 - 0.025) = 1250.0
    # Tier 2: r2 = 1/10 = 0.100, D2 = 1250 + 250_000 * (0.100 - 0.050) = 13750.0
    assert tiers[1]["mmr_rate"] == pytest.approx(0.05)
    assert tiers[1]["maintenance_deduction_usd"] == pytest.approx(1250.0)
    assert tiers[2]["mmr_rate"] == pytest.approx(0.10)
    assert tiers[2]["maintenance_deduction_usd"] == pytest.approx(13750.0)

    # Continuity check at boundary $50k and $250k + standardized reference schedule ($10k, $100k, $1M)
    sched = evaluate_reference_notional_schedule(tiers)
    assert [row["reference_notional_usd"] for row in sched] == [10_000.0, 100_000.0, 1_000_000.0]
    assert sched[0]["maintenance_margin_usd"] == pytest.approx(250.0)
    assert sched[1]["maintenance_margin_usd"] == pytest.approx(100_000.0 * 0.05 - 1250.0)
    assert sched[2]["maintenance_margin_usd"] == pytest.approx(1_000_000.0 * 0.10 - 13750.0)


def test_compute_l2_depth_metrics_empty_and_populated() -> None:
    empty = compute_l2_depth_metrics({})
    assert empty["best_bid_px"] is None
    assert empty["l2_bid_depth_5bps_usd"] == 0.0

    # Mid = 100.00; 5 bps = +/- 0.05 ([99.95, 100.05]); 15 bps = +/- 0.15 ([99.85, 100.15])
    l2 = {
        "levels": [
            [{"px": "99.98", "sz": "10"}, {"px": "99.90", "sz": "20"}, {"px": "99.50", "sz": "50"}],
            [{"px": "100.02", "sz": "15"}, {"px": "100.10", "sz": "10"}, {"px": "100.50", "sz": "40"}],
        ]
    }
    res = compute_l2_depth_metrics(l2)
    assert res["spread_bps"] == pytest.approx(4.0, abs=1e-3)
    assert res["l2_bid_depth_5bps_usd"] == pytest.approx(999.80, abs=1e-2)
    assert res["l2_bid_depth_15bps_usd"] == pytest.approx(999.80 + 1998.00, abs=1e-2)
    assert res["l2_ask_depth_5bps_usd"] == pytest.approx(1500.30, abs=1e-2)
    assert res["l2_ask_depth_15bps_usd"] == pytest.approx(1500.30 + 1001.00, abs=1e-2)


def test_fetch_coin_microstructure_card_mock_transport() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        body = json.loads(request.content.decode("utf-8"))
        if body.get("type") == "metaAndAssetCtxs" and body.get("dex") == "xyz":
            payload = [
                {
                    "universe": [
                        {
                            "name": "xyz:TSLA",
                            "maxLeverage": 10,
                            "marginTableId": 10,
                            "growthMode": "disabled",
                            "deployerFeeScale": 1.0,
                            "onlyIsolated": True,
                        }
                    ],
                    "marginTables": [],
                },
                [
                    {
                        "markPx": "250.0",
                        "oraclePx": "249.5",
                        "funding": "0.00005",
                        "openInterest": "4000",
                        "dayNtlVlm": "12500000",
                    }
                ],
            ]
            return httpx.Response(200, json=payload)
        if body.get("type") == "l2Book":
            return httpx.Response(
                200,
                json={
                    "levels": [
                        [{"px": "249.95", "sz": "100"}],
                        [{"px": "250.05", "sz": "100"}],
                    ]
                },
            )
        return httpx.Response(404, json={})

    with httpx.Client(transport=httpx.MockTransport(handler)) as client:
        cache: dict = {}
        card = fetch_coin_microstructure_card("xyz:tsla", client=client, dex_cache=cache, include_markdown=True)
        assert card["found"] is True
        assert card["coin"] == "xyz:TSLA"
        assert card["is_10x_non_growth_fee_trap"] is True
        assert card["has_backstop_liquidator_vault"] is False
        assert card["direct_adl_fallthrough_on_book_liq_failure"] is True
        assert "markdown_brief" in card

        missing = fetch_coin_microstructure_card("xyz:UNKNOWN", client=client, dex_cache=cache)
        assert missing["found"] is False
