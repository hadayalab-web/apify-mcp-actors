from __future__ import annotations

import httpx
import pytest

from prediction_market_reality_mcp.src.pm_reality_core import (
    devig_power_method,
    devig_shin_method,
    fetch_event_reality_card,
    score_headline_reliability,
    search_kalshi_cross_check,
)


def test_devig_power_method_simplex_and_longshot_compression() -> None:
    raw = [0.62, 0.30, 0.12, 0.04]  # Sum = 1.08 (8% overround)
    probs, k_star = devig_power_method(raw)
    assert sum(probs) == pytest.approx(1.0, abs=1e-6)
    assert k_star > 1.0
    # Favorite-Longshot Bias compression: 4% tail shrinks proportionally more than 62% favorite
    tail_shrink_ratio = probs[3] / raw[3]
    fav_shrink_ratio = probs[0] / raw[0]
    assert tail_shrink_ratio < fav_shrink_ratio


def test_devig_shin_method_multi_outcome_and_binary_fallback() -> None:
    raw_multi = [0.55, 0.28, 0.15, 0.08, 0.04]  # Sum = 1.10 (10% overround across 5 outcomes)
    probs, z_star = devig_shin_method(raw_multi)
    assert sum(probs) == pytest.approx(1.0, abs=1e-6)
    assert 0.0 < z_star < 0.50
    assert probs[-1] < raw_multi[-1]

    # n=2 binary market falls back cleanly to multiplicative normalization with z=0.0
    p_bin, z_bin = devig_shin_method([0.54, 0.50])
    assert z_bin == 0.0
    assert sum(p_bin) == pytest.approx(1.0, abs=1e-6)


def test_score_headline_reliability_tiers() -> None:
    g1, _ = score_headline_reliability(1_200.0, 500.0, 5.0, 2.0)
    assert g1 == "HIGH_DISTORTION_THIN_BOOK"

    g2, _ = score_headline_reliability(15_000.0, 8_000.0, 6.0, 2.5)
    assert g2 == "MODERATE_VIG_OR_SPREAD_NOISE"

    g3, _ = score_headline_reliability(250_000.0, 120_000.0, 3.2, 1.0)
    assert g3 == "DEEP_INSTITUTIONAL_CALIBRATION"


def test_fetch_event_reality_card_and_kalshi_mve_filter() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        url = str(request.url)
        if "gamma-api.polymarket.com/events" in url:
            return httpx.Response(
                200,
                json=[
                    {
                        "title": "Fed Interest Rate Decision December",
                        "slug": "fed-interest-rate-decision-december",
                        "description": "Resolves according to official FOMC target rate statement.",
                        "endDate": "2026-12-18T19:00:00Z",
                        "negRisk": True,
                        "liquidity": 500000.0,
                        "volume24hr": 180000.0,
                        "markets": [
                            {
                                "groupItemTitle": "25 bps cut",
                                "outcomePrices": '["0.68", "0.32"]',
                                "bestBid": 0.67,
                                "bestAsk": 0.69,
                                "liquidityNum": 250000,
                                "volume24hr": 110000,
                                "active": True,
                                "closed": False,
                            },
                            {
                                "groupItemTitle": "No change",
                                "outcomePrices": '["0.27", "0.73"]',
                                "bestBid": 0.26,
                                "bestAsk": 0.28,
                                "liquidityNum": 180000,
                                "volume24hr": 55000,
                                "active": True,
                                "closed": False,
                            },
                            {
                                "groupItemTitle": "50 bps cut",
                                "outcomePrices": '["0.11", "0.89"]',
                                "bestBid": 0.10,
                                "bestAsk": 0.12,
                                "liquidityNum": 70000,
                                "volume24hr": 15000,
                                "active": True,
                                "closed": False,
                            },
                        ],
                    }
                ],
            )
        if "kalshi.com/trade-api/v2/markets" in url:
            return httpx.Response(
                200,
                json={
                    "markets": [
                        # 3+ commas MVE combo should be skipped
                        {"ticker": "KXMVE-1", "title": "Fed, CPI, GDP, Payrolls parlay", "yes_bid": 10, "yes_ask": 14, "volume": 50},
                        {"ticker": "KXFED-DEC", "title": "Fed Interest Rate Decision December 25bps", "yes_bid": 65, "yes_ask": 67, "volume": 42000},
                    ]
                },
            )
        return httpx.Response(404, json={})

    with httpx.Client(transport=httpx.MockTransport(handler)) as client:
        k_match = search_kalshi_cross_check(client, "Fed Interest Rate")
        assert k_match is not None
        assert k_match["kalshi_ticker"] == "KXFED-DEC"
        assert k_match["kalshi_mid_implied_pct"] == pytest.approx(66.0)

        card = fetch_event_reality_card("Fed Interest", client=client, include_markdown=True)
        assert card["found"] is True
        assert card["outcomes_count"] == 3
        assert card["overround_vig_pct"] == pytest.approx(6.0)
        assert card["headline_reliability_grade"] == "DEEP_INSTITUTIONAL_CALIBRATION"
        assert card["kalshi_cross_venue_check"]["kalshi_ticker"] == "KXFED-DEC"
        assert "markdown_brief" in card
