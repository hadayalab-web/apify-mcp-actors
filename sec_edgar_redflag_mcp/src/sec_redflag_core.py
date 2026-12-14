#!/usr/bin/env python3.12
# -*- coding: utf-8 -*-
"""
Deterministic SEC EDGAR XBRL & Submissions Telemetry Normalizer (Pure Objective Filing Facts).
Zero directional investment advice (FIEA Art. 29 compliant); zero scraping / zero proxy burn.
"""
from __future__ import annotations

import datetime as dt
import json
import time
from typing import Any, Dict, List, Optional

import httpx

SEC_HEADERS = {
    "User-Agent": "HadayaLabResearch/1.0 (contact@hadayalab.com)",
    "Accept-Encoding": "gzip, deflate",
}
TICKERS_JSON_URL = "https://www.sec.gov/files/company_tickers.json"


def _pad_cik(raw: str | int) -> str:
    digits = "".join(ch for ch in str(raw) if ch.isdigit())
    return digits.zfill(10)


def load_ticker_to_cik_map(client: httpx.Client) -> Dict[str, str]:
    resp = client.get(TICKERS_JSON_URL)
    resp.raise_for_status()
    payload = resp.json()
    mapping: Dict[str, str] = {}
    for entry in payload.values():
        ticker = str(entry.get("ticker", "")).upper().strip()
        cik = _pad_cik(entry.get("cik_str", ""))
        if ticker and cik:
            mapping[ticker] = cik
    return mapping


def _latest_annual_usd(facts_gaap: Dict[str, Any], tag_candidates: List[str]) -> Optional[tuple[float, str, str]]:
    for tag in tag_candidates:
        node = facts_gaap.get(tag)
        if not node:
            continue
        units = node.get("units", {})
        usd_rows = units.get("USD", [])
        annual = [
            r for r in usd_rows
            if str(r.get("form", "")) in ("10-K", "20-F") and r.get("val") is not None
        ]
        if annual:
            annual.sort(key=lambda r: (str(r.get("end", "")), str(r.get("filed", ""))))
            top = annual[-1]
            return float(top["val"]), str(top.get("end", "")), tag
    return None


def _share_dilution_yoy_pct(facts_dei: Dict[str, Any], facts_gaap: Dict[str, Any]) -> Optional[float]:
    for bucket, tag in [
        (facts_dei, "EntityCommonStockSharesOutstanding"),
        (facts_gaap, "CommonStockSharesOutstanding"),
        (facts_gaap, "WeightedAverageNumberOfDilutedSharesOutstanding"),
    ]:
        node = bucket.get(tag)
        if not node:
            continue
        shares = node.get("units", {}).get("shares", [])
        annual = [r for r in shares if str(r.get("form", "")) in ("10-K", "20-F") and r.get("val")]
        if len(annual) >= 2:
            # Deduplicate by period end date
            by_end: Dict[str, float] = {}
            for r in sorted(annual, key=lambda x: str(x.get("filed", ""))):
                by_end[str(r.get("end", ""))] = float(r["val"])
            ends = sorted(by_end.keys())
            if len(ends) >= 2 and by_end[ends[-2]] > 0:
                return round(((by_end[ends[-1]] - by_end[ends[-2]]) / by_end[ends[-2]]) * 100.0, 2)
    return None


def fetch_company_telemetry_card(
    query: str,
    client: httpx.Client,
    ticker_map: Dict[str, str],
    include_markdown: bool = True,
) -> Dict[str, Any]:
    q_clean = query.strip().upper()
    if q_clean.isdigit():
        cik = _pad_cik(q_clean)
        ticker = next((k for k, v in ticker_map.items() if v == cik), q_clean)
    else:
        ticker = q_clean
        cik = ticker_map.get(ticker, "")
        if not cik:
            return {
                "ticker": ticker,
                "cik": None,
                "found": False,
                "error": f"Unknown US SEC ticker or CIK: {query}",
                "compliance_notice": "Objective public SEC EDGAR filing telemetry only. Zero investment advice.",
            }

    time.sleep(0.12)  # Strict SEC <=10 req/s rate-limit compliance
    sub_resp = client.get(f"https://data.sec.gov/submissions/CIK{cik}.json")
    sub_resp.raise_for_status()
    sub = sub_resp.json()

    time.sleep(0.12)
    facts_resp = client.get(f"https://data.sec.gov/api/xbrl/companyfacts/CIK{cik}.json")
    facts_resp.raise_for_status()
    facts = facts_resp.json().get("facts", {})
    gaap = facts.get("us-gaap", {})
    dei = facts.get("dei", {})

    entity_name = str(sub.get("name", ticker))
    recent = sub.get("filings", {}).get("recent", {})
    forms = recent.get("form", [])
    dates = recent.get("filingDate", [])
    items_list = recent.get("items", [])

    today = dt.date.today()
    d30 = (today - dt.timedelta(days=30)).isoformat()
    d90 = (today - dt.timedelta(days=90)).isoformat()

    latest_10k_date = None
    form4_30d = 0
    form8k_90d = 0
    cyber_item105_90d = 0
    for idx, frm in enumerate(forms):
        fdate = dates[idx] if idx < len(dates) else ""
        fitems = str(items_list[idx]) if idx < len(items_list) else ""
        if frm in ("10-K", "20-F") and latest_10k_date is None:
            latest_10k_date = fdate
        if frm == "4" and fdate >= d30:
            form4_30d += 1
        if frm.startswith("8-K") and fdate >= d90:
            form8k_90d += 1
            if "1.05" in fitems:
                cyber_item105_90d += 1

    ni_tup = _latest_annual_usd(gaap, ["NetIncomeLoss", "ProfitLoss"])
    ocf_tup = _latest_annual_usd(gaap, ["NetCashProvidedByUsedInOperatingActivities"])
    cash_tup = _latest_annual_usd(
        gaap,
        ["CashAndCashEquivalentsAtCarryingValue", "CashCashEquivalentsRestrictedCashAndRestrictedCashEquivalents"],
    )
    debt_tup = _latest_annual_usd(gaap, ["LongTermDebtNoncurrent", "LongTermDebt"])
    capex_tup = _latest_annual_usd(gaap, ["PaymentsToAcquirePropertyPlantAndEquipment"])

    ni_val = ni_tup[0] if ni_tup else None
    ocf_val = ocf_tup[0] if ocf_tup else None
    cash_val = cash_tup[0] if cash_tup else None
    debt_val = debt_tup[0] if debt_tup else None
    capex_val = capex_tup[0] if capex_tup else None

    ocf_ni_ratio = round(ocf_val / ni_val, 3) if (ocf_val is not None and ni_val and ni_val > 0) else None
    cash_debt_ratio = round(cash_val / debt_val, 3) if (cash_val is not None and debt_val and debt_val > 0) else None
    dilution_pct = _share_dilution_yoy_pct(dei, gaap)

    card: Dict[str, Any] = {
        "ticker": ticker,
        "cik": cik,
        "found": True,
        "entity_name": entity_name,
        "latest_10k_date": latest_10k_date,
        "fiscal_period_end": ocf_tup[1] if ocf_tup else (ni_tup[1] if ni_tup else None),
        "net_income_usd": ni_val,
        "operating_cash_flow_usd": ocf_val,
        "capex_usd": capex_val,
        "cash_and_equivalents_usd": cash_val,
        "long_term_debt_usd": debt_val,
        "ocf_to_net_income_ratio": ocf_ni_ratio,
        "cash_to_long_term_debt_ratio": cash_debt_ratio,
        "share_dilution_yoy_pct": dilution_pct,
        "recent_form4_30d_count": form4_30d,
        "recent_8k_90d_count": form8k_90d,
        "recent_8k_item105_cyber_90d_count": cyber_item105_90d,
        "source_authority": f"https://data.sec.gov/api/xbrl/companyfacts/CIK{cik}.json",
        "compliance_notice": "Objective public SEC EDGAR filing telemetry only. Zero investment advice.",
    }

    if include_markdown:
        def _fmt_b(v: Optional[float]) -> str:
            return f"${v / 1e9:,.2f}B" if v is not None else "N/A"

        card["markdown_brief"] = (
            f"### {entity_name} (`{ticker}` | CIK `{cik}`)\n"
            f"- **Latest 10-K Filed**: `{latest_10k_date}` (Period End: `{card['fiscal_period_end']}`)\n"
            f"- **Operating Cash Flow vs Net Income**: `{_fmt_b(ocf_val)}` vs `{_fmt_b(ni_val)}` "
            f"(OCF/NI Ratio: `{ocf_ni_ratio}`)\n"
            f"- **Cash vs Long-Term Debt**: `{_fmt_b(cash_val)}` vs `{_fmt_b(debt_val)}` "
            f"(Cash/Debt: `{cash_debt_ratio}`) | **CapEx**: `{_fmt_b(capex_val)}`\n"
            f"- **YoY Share Count Change**: `{dilution_pct}%` | **30d Form 4 Filings**: `{form4_30d}` | "
            f"**90d 8-K Filings**: `{form8k_90d}` (Item 1.05 Cyber: `{cyber_item105_90d}`)"
        )
    return card


if __name__ == "__main__":
    with httpx.Client(timeout=20.0, headers=SEC_HEADERS, follow_redirects=True) as cli:
        tmap = load_ticker_to_cik_map(cli)
        out = [fetch_company_telemetry_card(sym, cli, tmap) for sym in ("AAPL", "NVDA")]
        print(json.dumps(out, ensure_ascii=False, indent=2))
