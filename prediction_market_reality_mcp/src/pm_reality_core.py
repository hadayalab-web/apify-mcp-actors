#!/usr/bin/env python3.12
# -*- coding: utf-8 -*-
"""
Impersonal Event Reality & Crowd-Distortion Normalizer (Parimutuel De-Vigging Bridge)
====================================================================================
Applies parimutuel & multi-outcome market-microstructure mathematics (Power Method, Shin 1993 Insider-Adjusted
De-Vigging, and Thin-Pool Headline Distortion Scoring) to public zero-auth prediction-market
telemetry (`gamma-api.polymarket.com` & `api.elections.kalshi.com/trade-api/v2`) for journalists,
authors, researchers, and AI news agents.

Strict Legal & Editorial Safe-Harbor (US First Amendment / Lowe / CFTC 4.14(a)(9) & JP Basic Act Art. 9-2):
  - 100% impersonal, read-only public probability & media-literacy measurement hygiene.
  - ZERO betting/trading calls, ZERO clickable wagering URLs, ZERO referral codes, ZERO user wallet inputs.
"""
from __future__ import annotations

import datetime as dt
import json
import math
from typing import Any, Dict, List, Optional, Tuple

import httpx

PM_GAMMA_EVENTS_URL = "https://gamma-api.polymarket.com/events"
KALSHI_MARKETS_URL = "https://api.elections.kalshi.com/trade-api/v2/markets"
EDITORIAL_NOTICE = (
    "Epistemic news-probability & crowd-distortion telemetry for research/journalism only. "
    "Not investment, trading, or wagering advice; no platform endorsement or solicitation."
)


def devig_power_method(raw_probs: List[float], tol: float = 1e-7) -> Tuple[List[float], float]:
    """
    Power Method de-vigging (Clarke, Kovalchik & Ingram 2017):
    Solves sum(pi_i ** k) == 1 for k > 0 via bisection, compressing lottery-tail Favorite-Longshot Bias.
    """
    clean = [min(0.9999, max(1e-6, float(p))) for p in raw_probs]
    s = sum(clean)
    if len(clean) <= 1 or abs(s - 1.0) < 1e-5:
        norm = [p / max(1e-9, s) for p in clean]
        return norm, 1.0

    # Higher k shrinks probabilities in (0, 1); if sum > 1 we need k > 1, if sum < 1 we need 0 < k < 1
    lo, hi = (1.0, 25.0) if s > 1.0 else (0.02, 1.0)
    for _ in range(60):
        mid = 0.5 * (lo + hi)
        val = sum(p**mid for p in clean)
        if abs(val - 1.0) < tol:
            lo = hi = mid
            break
        if val > 1.0:
            lo = mid
        else:
            hi = mid
    k_star = 0.5 * (lo + hi)
    out = [p**k_star for p in clean]
    tot = sum(out)
    return [p / tot for p in out], round(k_star, 5)


def devig_shin_method(raw_probs: List[float], tol: float = 1e-7) -> Tuple[List[float], float]:
    """
    Shin (1991, 1993) insider-adjusted de-vigging:
    Solves sum_i (sqrt(z^2 + 4*(1-z)*(pi_i^2 / S)) - z) / (2*(1-z)) == 1 for z in [0, 0.99).
    """
    clean = [min(0.9999, max(1e-6, float(p))) for p in raw_probs]
    s = sum(clean)
    n = len(clean)
    if n <= 2 or s <= 1.0001:
        # For n=2, Clarke et al. (2017) proved Shin === Additive; fallback cleanly when no positive overround
        mult = [p / max(1e-9, s) for p in clean]
        return mult, 0.0

    def shin_probs(z: float) -> List[float]:
        denom = 2.0 * (1.0 - z)
        return [(math.sqrt(z * z + 4.0 * (1.0 - z) * (p * p / s)) - z) / denom for p in clean]

    lo, hi = 0.0, 0.98
    if sum(shin_probs(lo)) < 1.0:
        mult = [p / s for p in clean]
        return mult, 0.0

    for _ in range(60):
        mid = 0.5 * (lo + hi)
        val = sum(shin_probs(mid))
        if abs(val - 1.0) < tol:
            lo = hi = mid
            break
        if val > 1.0:
            lo = mid
        else:
            hi = mid
    z_star = 0.5 * (lo + hi)
    probs = shin_probs(z_star)
    tot = sum(probs)
    return [p / tot for p in probs], round(z_star, 5)


def _extract_yes_price(mkt: Dict[str, Any]) -> Optional[float]:
    raw_op = mkt.get("outcomePrices")
    if isinstance(raw_op, str):
        try:
            raw_op = json.loads(raw_op)
        except ValueError:
            raw_op = None
    if isinstance(raw_op, list) and raw_op:
        try:
            return float(raw_op[0])
        except (TypeError, ValueError):
            pass
    ask = mkt.get("bestAsk")
    bid = mkt.get("bestBid")
    if ask is not None and bid is not None:
        try:
            return 0.5 * (float(ask) + float(bid))
        except (TypeError, ValueError):
            pass
    return None


def score_headline_reliability(
    total_liquidity_usd: float,
    volume_24h_usd: float,
    overround_pct: float,
    median_spread_cents: float,
) -> Tuple[str, str]:
    """
    Grade whether media/social headlines quoting this market reflect deep liquidity or thin-book distortion
    (Pew Research Nov 2026 noted ~50% of political markets had <$1,000 volume).
    """
    if total_liquidity_usd < 2_500.0 or volume_24h_usd < 1_000.0 or median_spread_cents > 8.0:
        return (
            "HIGH_DISTORTION_THIN_BOOK",
            "Thin orderbook (<$2.5k liquidity, <$1k 24h vol, or >8c spread): single small trades can manufacture viral headline percentages.",
        )
    if total_liquidity_usd < 25_000.0 or overround_pct > 12.0 or median_spread_cents > 3.5:
        return (
            "MODERATE_VIG_OR_SPREAD_NOISE",
            "Moderate liquidity or multi-outcome vig (>12% overround / >3.5c spread): raw headline quotes overstate longshot tail odds unless de-vigged.",
        )
    return (
        "DEEP_INSTITUTIONAL_CALIBRATION",
        "High liquidity (>=$25k depth) & tight spread (<=3.5c): low single-wallet headline manipulation risk, though 1c-10c lottery bias still applies.",
    )


def search_kalshi_cross_check(client: httpx.Client, keyword: str) -> Optional[Dict[str, Any]]:
    """Best-effort public zero-auth Kalshi v2 title match for cross-venue divergence annotation."""
    tokens = [t.lower() for t in keyword.split() if len(t) >= 3]
    if not tokens:
        return None
    try:
        resp = client.get(KALSHI_MARKETS_URL, params={"status": "open", "limit": 60})
        if resp.status_code != 200:
            return None
        markets = resp.json().get("markets") or []
    except Exception:
        return None

    for m in markets:
        title = str(m.get("title") or "")
        # Skip multi-leg MVE combo strings containing 3+ commas
        if title.count(",") >= 3:
            continue
        low = title.lower()
        if all(tok in low for tok in tokens[:2]):
            yb, ya = m.get("yes_bid"), m.get("yes_ask")
            mid_pct = round(0.5 * (float(yb) + float(ya)), 2) if (yb is not None and ya is not None) else None
            return {
                "kalshi_ticker": m.get("ticker"),
                "kalshi_title": title[:120],
                "kalshi_mid_implied_pct": mid_pct,
                "kalshi_volume": m.get("volume"),
            }
    return None


def fetch_event_reality_card(
    query: str,
    *,
    client: httpx.Client,
    top_outcomes_limit: int = 6,
    include_markdown: bool = True,
) -> Dict[str, Any]:
    now_utc = dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds")
    resp = client.get(
        PM_GAMMA_EVENTS_URL,
        params={"closed": "false", "limit": 50, "order": "volume24hr", "ascending": "false"},
    )
    resp.raise_for_status()
    events = resp.json() if isinstance(resp.json(), list) else []

    q_tokens = [tok.lower() for tok in str(query).strip().split() if tok.strip()]
    matched_event: Optional[Dict[str, Any]] = None
    for ev in events:
        hay = f"{ev.get('title', '')} {ev.get('slug', '')} {ev.get('description', '')}".lower()
        if all(tok in hay for tok in q_tokens):
            matched_event = ev
            break

    if matched_event is None and q_tokens:
        # Second pass: broader 200-event scan
        r2 = client.get(
            PM_GAMMA_EVENTS_URL,
            params={"closed": "false", "limit": 200, "order": "liquidity", "ascending": "false"},
        )
        if r2.status_code == 200 and isinstance(r2.json(), list):
            for ev in r2.json():
                hay = f"{ev.get('title', '')} {ev.get('slug', '')}".lower()
                if any(tok in hay for tok in q_tokens):
                    matched_event = ev
                    break

    if matched_event is None:
        return {
            "query": query,
            "found": False,
            "observed_at_utc": now_utc,
            "error": f"No active public multi-outcome event matched '{query}'.",
            "notice": EDITORIAL_NOTICE,
        }

    raw_markets = [
        m
        for m in (matched_event.get("markets") or [])
        if m.get("active") is not False and m.get("closed") is not True
    ]
    parsed_outcomes: List[Dict[str, Any]] = []
    spreads_cents: List[float] = []

    for m in raw_markets:
        p_yes = _extract_yes_price(m)
        if p_yes is None or p_yes <= 0.0:
            continue
        label = str(m.get("groupItemTitle") or m.get("question") or "Outcome").strip()
        bid = float(m.get("bestBid") or p_yes)
        ask = float(m.get("bestAsk") or p_yes)
        sp_c = max(0.0, (ask - bid) * 100.0)
        if p_yes >= 0.01:
            spreads_cents.append(sp_c)
        parsed_outcomes.append(
            {
                "label": label[:80],
                "raw_yes_pct": round(p_yes * 100.0, 2),
                "raw_prob": p_yes,
                "spread_cents": round(sp_c, 2),
                "market_liquidity_usd": round(float(m.get("liquidityNum") or m.get("liquidity") or 0.0), 2),
                "market_volume_24h_usd": round(float(m.get("volume24hr") or 0.0), 2),
            }
        )

    if not parsed_outcomes:
        return {
            "query": query,
            "found": False,
            "observed_at_utc": now_utc,
            "error": f"Matched event '{matched_event.get('title')}' had no active priced sub-markets.",
            "notice": EDITORIAL_NOTICE,
        }

    raw_vec = [o["raw_prob"] for o in parsed_outcomes]
    raw_sum = sum(raw_vec)
    is_mutually_exclusive = bool(matched_event.get("negRisk") or matched_event.get("enableNegRisk") or (len(raw_vec) >= 2 and 0.85 <= raw_sum <= 1.65))

    if is_mutually_exclusive and len(raw_vec) >= 2:
        pow_vec, k_exp = devig_power_method(raw_vec)
        shin_vec, z_ins = devig_shin_method(raw_vec)
        overround_pct = round((raw_sum - 1.0) * 100.0, 2)
    else:
        # Independent binary/prop menu (e.g. sports props where outcomes are non-exclusive)
        pow_vec, k_exp = raw_vec, 1.0
        shin_vec, z_ins = raw_vec, 0.0
        overround_pct = 0.0

    for idx, o in enumerate(parsed_outcomes):
        o["power_devig_true_pct"] = round(pow_vec[idx] * 100.0, 2)
        o["shin_devig_true_pct"] = round(shin_vec[idx] * 100.0, 2)
        o["flb_tail_inflation_bps"] = round((o["raw_prob"] - shin_vec[idx]) * 10_000.0, 1)
        del o["raw_prob"]

    parsed_outcomes.sort(key=lambda x: x["shin_devig_true_pct"], reverse=True)
    top_slice = parsed_outcomes[: max(2, min(15, top_outcomes_limit))]

    total_liq = round(float(matched_event.get("liquidity") or sum(o["market_liquidity_usd"] for o in parsed_outcomes)), 2)
    vol_24h = round(float(matched_event.get("volume24hr") or sum(o["market_volume_24h_usd"] for o in parsed_outcomes)), 2)
    sorted_sp = sorted(spreads_cents) if spreads_cents else [0.0]
    med_spread = round(sorted_sp[len(sorted_sp) // 2], 2)
    grade, grade_note = score_headline_reliability(total_liq, vol_24h, max(0.0, overround_pct), med_spread)

    desc_raw = " ".join(str(matched_event.get("description") or raw_markets[0].get("description") or "").split())
    resolution_clause_excerpt = desc_raw[:280] + ("..." if len(desc_raw) > 280 else "")
    end_date = str(matched_event.get("endDate") or raw_markets[0].get("endDate") or "")[:10]
    kalshi_match = search_kalshi_cross_check(client, str(matched_event.get("title") or query))

    card: Dict[str, Any] = {
        "query": query,
        "found": True,
        "observed_at_utc": now_utc,
        "event_title": matched_event.get("title"),
        "outcomes_count": len(parsed_outcomes),
        "is_mutually_exclusive_simplex": is_mutually_exclusive,
        "raw_yes_sum_pct": round(raw_sum * 100.0, 2),
        "overround_vig_pct": overround_pct,
        "power_exponent_k": k_exp,
        "shin_insider_z": z_ins,
        "volume_24h_usd": vol_24h,
        "total_liquidity_usd": total_liq,
        "median_spread_cents": med_spread,
        "headline_reliability_grade": grade,
        "headline_distortion_note": grade_note,
        "end_date_iso": end_date,
        "resolution_clause_summary": resolution_clause_excerpt,
        "kalshi_cross_venue_check": kalshi_match,
        "top_de_vigged_outcomes": top_slice,
        "notice": EDITORIAL_NOTICE,
    }

    if include_markdown:
        lines = [
            f"### {card['event_title']} — Event Reality & Crowd-Distortion Card ({now_utc})",
            f"- **Simplex & Vig**: `{card['outcomes_count']}` outcomes | Raw Sum `{card['raw_yes_sum_pct']}%` (Overround `{overround_pct:+.2f}%`) | Shin `z={z_ins}` / Power `k={k_exp}`",
            f"- **Headline Reliability**: **`{grade}`** (24h Vol `${vol_24h:,.0f}` | Liquidity `${total_liq:,.0f}` | Median Spread `{med_spread}c`)",
            f"- **De-Vigged True Implied Probabilities (Top {len(top_slice)})**:",
        ]
        for o in top_slice:
            lines.append(
                f"  - **{o['label']}**: Shin True **`{o['shin_devig_true_pct']}%`** (Power `{o['power_devig_true_pct']}%` vs Raw Quote `{o['raw_yes_pct']}%`, Vig/FLB bias `{o['flb_tail_inflation_bps']:+.1f} bps`)"
            )
        lines.append(f"- **Resolution Clause & Deadline (`{end_date}`)**: {resolution_clause_excerpt}")
        lines.append(f"- *Notice*: {EDITORIAL_NOTICE}")
        card["markdown_brief"] = "\n".join(lines)

    return card
