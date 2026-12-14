from __future__ import annotations

import datetime as dt
import httpx
import pytest

import sec_edgar_redflag_mcp.src.sec_redflag_core as sec_core
from sec_edgar_redflag_mcp.src.sec_redflag_core import (
    _latest_annual_usd,
    _pad_cik,
    _share_dilution_yoy_pct,
    fetch_company_telemetry_card,
    load_ticker_to_cik_map,
)


def test_pad_cik_normalization() -> None:
    assert _pad_cik(320193) == "0000320193"
    assert _pad_cik("CIK0001045810") == "0001045810"


def test_latest_annual_usd_and_share_dilution_dedup() -> None:
    gaap = {
        "NetIncomeLoss": {
            "units": {
                "USD": [
                    {"form": "10-Q", "end": "2026-06-30", "filed": "2026-08-01", "val": 25_000_000},
                    {"form": "10-K", "end": "2024-12-31", "filed": "2025-02-15", "val": 80_000_000},
                    {"form": "10-K", "end": "2025-12-31", "filed": "2026-02-15", "val": 100_000_000},
                ]
            }
        }
    }
    val, end_dt, tag = _latest_annual_usd(gaap, ["NetIncomeLoss"]) or (None, None, None)
    assert val == 100_000_000.0
    assert end_dt == "2025-12-31"
    assert tag == "NetIncomeLoss"

    dei = {
        "EntityCommonStockSharesOutstanding": {
            "units": {
                "shares": [
                    # Prior year comparative restated on later 10-K should deduplicate cleanly by period end
                    {"form": "10-K", "end": "2024-12-31", "filed": "2025-02-15", "val": 100_000_000},
                    {"form": "10-K", "end": "2024-12-31", "filed": "2026-02-15", "val": 100_000_000},
                    {"form": "10-K", "end": "2025-12-31", "filed": "2026-02-15", "val": 105_500_000},
                ]
            }
        }
    }
    assert _share_dilution_yoy_pct(dei, gaap) == pytest.approx(5.50)


def test_fetch_company_telemetry_card_e2e_mock(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(sec_core.time, "sleep", lambda _: None)
    today = dt.date.today()
    d5 = (today - dt.timedelta(days=5)).isoformat()
    d20 = (today - dt.timedelta(days=20)).isoformat()
    d120 = (today - dt.timedelta(days=120)).isoformat()

    def handler(request: httpx.Request) -> httpx.Response:
        url = str(request.url)
        if url.endswith("company_tickers.json"):
            return httpx.Response(200, json={"0": {"cik_str": 320193, "ticker": "AAPL"}})
        if "submissions/CIK0000320193.json" in url:
            return httpx.Response(
                200,
                json={
                    "name": "Apple Inc.",
                    "filings": {
                        "recent": {
                            "form": ["4", "8-K", "10-K", "4"],
                            "filingDate": [d5, d20, d120, d120],
                            "items": ["", "1.05,8.01", "", ""],
                        }
                    },
                },
            )
        if "companyfacts/CIK0000320193.json" in url:
            return httpx.Response(
                200,
                json={
                    "facts": {
                        "dei": {
                            "EntityCommonStockSharesOutstanding": {
                                "units": {
                                    "shares": [
                                        {"form": "10-K", "end": "2024-09-28", "filed": "2024-11-01", "val": 15_400_000_000},
                                        {"form": "10-K", "end": "2025-09-27", "filed": "2025-11-01", "val": 15_092_000_000},
                                    ]
                                }
                            }
                        },
                        "us-gaap": {
                            "NetIncomeLoss": {
                                "units": {"USD": [{"form": "10-K", "end": "2025-09-27", "filed": "2025-11-01", "val": 100_000_000_000}]}
                            },
                            "NetCashProvidedByUsedInOperatingActivities": {
                                "units": {"USD": [{"form": "10-K", "end": "2025-09-27", "filed": "2025-11-01", "val": 118_000_000_000}]}
                            },
                            "CashAndCashEquivalentsAtCarryingValue": {
                                "units": {"USD": [{"form": "10-K", "end": "2025-09-27", "filed": "2025-11-01", "val": 50_000_000_000}]}
                            },
                            "LongTermDebtNoncurrent": {
                                "units": {"USD": [{"form": "10-K", "end": "2025-09-27", "filed": "2025-11-01", "val": 80_000_000_000}]}
                            },
                        },
                    }
                },
            )
        return httpx.Response(404, json={})

    with httpx.Client(transport=httpx.MockTransport(handler)) as client:
        tmap = load_ticker_to_cik_map(client)
        assert tmap["AAPL"] == "0000320193"

        card = fetch_company_telemetry_card("aapl", client, tmap, include_markdown=True)
        assert card["found"] is True
        assert card["entity_name"] == "Apple Inc."
        assert card["ocf_to_net_income_ratio"] == pytest.approx(1.18)
        assert card["cash_to_long_term_debt_ratio"] == pytest.approx(0.625)
        assert card["share_dilution_yoy_pct"] == pytest.approx(-2.0)
        assert card["recent_form4_30d_count"] == 1
        assert card["recent_8k_90d_count"] == 1
        assert card["recent_8k_item105_cyber_90d_count"] == 1
        assert "markdown_brief" in card

        unknown = fetch_company_telemetry_card("NOTREAL", client, tmap)
        assert unknown["found"] is False
