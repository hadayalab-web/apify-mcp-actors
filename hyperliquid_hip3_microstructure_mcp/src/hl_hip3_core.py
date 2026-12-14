#!/usr/bin/env python3.12
# -*- coding: utf-8 -*-
"""
Impersonal, Read-Only HyperCore & HIP-3 Multi-DEX Microstructure Normalizer
===========================================================================
Queries strictly public, zero-auth `https://api.hyperliquid.xyz/info` endpoints:
  1. Resolves both validator-operated native perps (`dex=""`) and builder-deployed HIP-3 DEXs (`xyz`, `io`, `para`, etc.).
  2. Computes exact base protocol fee tiers (`Growth Mode` 0.30/0.90 bps vs `Non-Growth` 3.00/9.00 bps x `deployerFeeScale`).
  3. Resolves multi-tier `marginTables` (`marginTableId < 50` single-tier vs `>= 50` stepped notional tiers & continuous deduction D_n)
     at standardized impersonal reference notionals ($10k, $100k, $1M).
  4. Identifies `marginMode` (`noCross` / `strictIsolated` / `onlyIsolated`) missing-backstop Auto-Deleveraging (ADL) risk.
  5. Aggregates live 20-level `l2Book` effective USD liquidity within 5 bps and 15 bps of mid price.

Regulatory Guardrail (FIEA Art. 29 / Lowe v. SEC / CFTC 17 CFR 4.14(a)(9)):
  - Strictly impersonal, read-only protocol & orderbook observational data.
  - Zero user wallet/balance inputs; zero directional trading signals or recommendations.
"""
from __future__ import annotations

import datetime as dt
from typing import Any, Dict, List, Optional, Tuple

import httpx

HL_INFO_URL = "https://api.hyperliquid.xyz/info"
REFERENCE_NOTIONALS_USD: Tuple[float, ...] = (10_000.0, 100_000.0, 1_000_000.0)
NON_ADVISORY_NOTICE = (
    "Impersonal public protocol & orderbook microstructure telemetry only. "
    "No directional trading signals or investment advice."
)


def parse_dex_and_coin(raw_symbol: str) -> Tuple[str, str]:
    clean = str(raw_symbol or "").strip()
    if ":" in clean:
        dex_prefix, sub = clean.split(":", 1)
        dex = dex_prefix.strip().lower()
        return dex, f"{dex}:{sub.strip().upper()}"
    return "", clean.upper()


def compute_base_fee_schedule(dex: str, asset_meta: Dict[str, Any]) -> Dict[str, Any]:
    """Compute base Tier-0 protocol maker/taker fee bps from live asset metadata."""
    if dex == "":
        return {
            "fee_regime": "NATIVE_VALIDATOR_PERP",
            "growth_mode": "not_applicable",
            "deployer_fee_scale": 1.0,
            "maker_fee_bps": 1.50,
            "taker_fee_bps": 4.50,
            "round_trip_taker_bps": 9.00,
            "is_10x_non_growth_fee_trap": False,
        }

    growth = str(asset_meta.get("growthMode") or "disabled").lower()
    raw_scale = asset_meta.get("deployerFeeScale")
    scale = float(raw_scale) if raw_scale is not None else 1.0
    # HIP-3 base protocol schedule at scale=1.0: Non-Growth = 3.0 bps Maker / 9.0 bps Taker; Growth Mode = 0.1x (0.3 / 0.9 bps)
    # Note: para scale=0.5 in Growth Mode yields ~0.225 / 0.675 bps effective schedule (`0.5 + 0.5*scale` share adjustment)
    eff_scale = 0.5 * (1.0 + scale) if scale < 1.0 else scale
    growth_mult = 0.10 if growth == "enabled" else 1.00
    maker_bps = round(3.00 * eff_scale * growth_mult, 4)
    taker_bps = round(9.00 * eff_scale * growth_mult, 4)
    return {
        "fee_regime": "HIP3_GROWTH_DISCOUNT" if growth == "enabled" else "HIP3_NON_GROWTH_STANDARD_OR_SCALED",
        "growth_mode": growth,
        "deployer_fee_scale": scale,
        "maker_fee_bps": maker_bps,
        "taker_fee_bps": taker_bps,
        "round_trip_taker_bps": round(taker_bps * 2.0, 4),
        "is_10x_non_growth_fee_trap": bool(growth != "enabled" and taker_bps >= 4.50),
    }


def resolve_margin_tiers(asset_meta: Dict[str, Any], margin_tables_raw: List[Any]) -> List[Dict[str, float]]:
    """Resolve continuous multi-tier maintenance margin rates r_n = 1/(2*L_max) and deductions D_n."""
    table_id = int(asset_meta.get("marginTableId") or asset_meta.get("maxLeverage") or 20)
    fallback_max_lev = max(1, int(asset_meta.get("maxLeverage") or table_id or 20))

    table_map: Dict[int, List[Dict[str, Any]]] = {}
    for entry in margin_tables_raw or []:
        if isinstance(entry, list) and len(entry) == 2 and isinstance(entry[1], dict):
            table_map[int(entry[0])] = list(entry[1].get("marginTiers") or [])

    if table_id < 50 or table_id not in table_map or not table_map[table_id]:
        mmr = 1.0 / (2.0 * float(fallback_max_lev))
        return [
            {
                "tier_index": 0,
                "lower_bound_usd": 0.0,
                "max_leverage": float(fallback_max_lev),
                "mmr_rate": round(mmr, 6),
                "maintenance_deduction_usd": 0.0,
            }
        ]

    tiers_out: List[Dict[str, float]] = []
    prev_r = 0.0
    prev_d = 0.0
    for idx, t in enumerate(table_map[table_id]):
        lb = float(t.get("lowerBound") or 0.0)
        max_lev = max(1.0, float(t.get("maxLeverage") or fallback_max_lev))
        r_n = 1.0 / (2.0 * max_lev)
        d_n = 0.0 if idx == 0 else (prev_d + lb * (r_n - prev_r))
        tiers_out.append(
            {
                "tier_index": idx,
                "lower_bound_usd": lb,
                "max_leverage": max_lev,
                "mmr_rate": round(r_n, 6),
                "maintenance_deduction_usd": round(d_n, 4),
            }
        )
        prev_r = r_n
        prev_d = d_n
    return tiers_out


def evaluate_reference_notional_schedule(tiers: List[Dict[str, float]]) -> List[Dict[str, float]]:
    """Evaluate standardized impersonal maintenance margin requirements at $10k, $100k, and $1M notionals."""
    schedule: List[Dict[str, float]] = []
    for notional in REFERENCE_NOTIONALS_USD:
        chosen = tiers[0]
        for t in tiers:
            if notional >= t["lower_bound_usd"]:
                chosen = t
        mm_usd = max(0.0, notional * chosen["mmr_rate"] - chosen["maintenance_deduction_usd"])
        eff_mmr_pct = (mm_usd / notional) * 100.0
        max_lev = chosen["max_leverage"]
        init_margin_pct = 100.0 / max_lev
        # Approximate isolated distance from initial margin (1/L_max) down to effective MMR
        approx_liq_buffer_pct = max(0.0, init_margin_pct - eff_mmr_pct)
        schedule.append(
            {
                "reference_notional_usd": notional,
                "tier_max_leverage": max_lev,
                "maintenance_margin_usd": round(mm_usd, 2),
                "effective_mmr_pct": round(eff_mmr_pct, 4),
                "max_lev_isolated_buffer_pct": round(approx_liq_buffer_pct, 4),
            }
        )
    return schedule


def compute_l2_depth_metrics(l2_payload: Dict[str, Any]) -> Dict[str, Optional[float]]:
    levels = l2_payload.get("levels") or []
    if len(levels) < 2 or not levels[0] or not levels[1]:
        return {
            "best_bid_px": None,
            "best_ask_px": None,
            "spread_bps": None,
            "l2_bid_depth_5bps_usd": 0.0,
            "l2_ask_depth_5bps_usd": 0.0,
            "l2_bid_depth_15bps_usd": 0.0,
            "l2_ask_depth_15bps_usd": 0.0,
        }
    bids, asks = levels[0], levels[1]
    best_bid = float(bids[0]["px"])
    best_ask = float(asks[0]["px"])
    mid = 0.5 * (best_bid + best_ask)
    if mid <= 0:
        return {
            "best_bid_px": best_bid,
            "best_ask_px": best_ask,
            "spread_bps": None,
            "l2_bid_depth_5bps_usd": 0.0,
            "l2_ask_depth_5bps_usd": 0.0,
            "l2_bid_depth_15bps_usd": 0.0,
            "l2_ask_depth_15bps_usd": 0.0,
        }

    spread_bps = ((best_ask - best_bid) / mid) * 10_000.0
    bid_5 = sum(float(lv["px"]) * float(lv["sz"]) for lv in bids if ((mid - float(lv["px"])) / mid) * 10_000.0 <= 5.0)
    ask_5 = sum(float(lv["px"]) * float(lv["sz"]) for lv in asks if ((float(lv["px"]) - mid) / mid) * 10_000.0 <= 5.0)
    bid_15 = sum(float(lv["px"]) * float(lv["sz"]) for lv in bids if ((mid - float(lv["px"])) / mid) * 10_000.0 <= 15.0)
    ask_15 = sum(float(lv["px"]) * float(lv["sz"]) for lv in asks if ((float(lv["px"]) - mid) / mid) * 10_000.0 <= 15.0)

    return {
        "best_bid_px": best_bid,
        "best_ask_px": best_ask,
        "spread_bps": round(spread_bps, 3),
        "l2_bid_depth_5bps_usd": round(bid_5, 2),
        "l2_ask_depth_5bps_usd": round(ask_5, 2),
        "l2_bid_depth_15bps_usd": round(bid_15, 2),
        "l2_ask_depth_15bps_usd": round(ask_15, 2),
    }


def load_dex_registries(client: httpx.Client, needed_dexs: set[str]) -> Dict[str, Tuple[Dict[str, Any], List[Any]]]:
    """Fetch `metaAndAssetCtxs` once per needed DEX namespace."""
    cache: Dict[str, Tuple[Dict[str, Any], List[Any]]] = {}
    for dex in sorted(needed_dexs):
        body: Dict[str, Any] = {"type": "metaAndAssetCtxs"}
        if dex:
            body["dex"] = dex
        resp = client.post(HL_INFO_URL, json=body)
        resp.raise_for_status()
        data = resp.json()
        if isinstance(data, list) and len(data) >= 2:
            cache[dex] = (data[0], data[1])
    return cache


def fetch_coin_microstructure_card(
    raw_symbol: str,
    *,
    client: httpx.Client,
    dex_cache: Dict[str, Tuple[Dict[str, Any], List[Any]]],
    include_markdown: bool = True,
) -> Dict[str, Any]:
    dex, canonical_coin = parse_dex_and_coin(raw_symbol)
    now_utc = dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds")

    if dex not in dex_cache:
        dex_cache.update(load_dex_registries(client, {dex}))

    meta_obj, ctx_list = dex_cache.get(dex, ({}, []))
    universe = meta_obj.get("universe") or []
    asset_idx: Optional[int] = None
    for idx, item in enumerate(universe):
        if str(item.get("name") or "").upper() == canonical_coin.upper():
            asset_idx = idx
            canonical_coin = str(item.get("name"))
            break

    if asset_idx is None:
        return {
            "coin": canonical_coin,
            "dex_namespace": dex or "native",
            "found": False,
            "observed_at_utc": now_utc,
            "error": f"Symbol '{canonical_coin}' not found in DEX namespace '{dex or 'native'}'.",
            "notice": NON_ADVISORY_NOTICE,
        }

    asset_meta = universe[asset_idx]
    asset_ctx = ctx_list[asset_idx] if asset_idx < len(ctx_list) else {}

    fee_info = compute_base_fee_schedule(dex, asset_meta)
    margin_mode = str(
        asset_meta.get("marginMode")
        or ("onlyIsolated" if asset_meta.get("onlyIsolated") else "crossEligible")
    )
    is_isolated_only = bool(asset_meta.get("onlyIsolated")) or margin_mode in ("noCross", "strictIsolated", "onlyIsolated")
    # HIP-3 isolated-only assets lack backstop vault coverage and fall straight through to ADL if book liquidation fails
    has_backstop_vault = True if dex == "" else (not is_isolated_only)

    tiers = resolve_margin_tiers(asset_meta, meta_obj.get("marginTables") or [])
    ref_schedule = evaluate_reference_notional_schedule(tiers)

    l2_resp = client.post(HL_INFO_URL, json={"type": "l2Book", "coin": canonical_coin})
    try:
        parsed_l2 = l2_resp.json() if l2_resp.status_code == 200 else {}
    except ValueError:
        parsed_l2 = {}
    l2_data = parsed_l2 if isinstance(parsed_l2, dict) else {}
    depth_info = compute_l2_depth_metrics(l2_data)

    mark_px = float(asset_ctx.get("markPx") or 0.0)
    oracle_px = float(asset_ctx.get("oraclePx") or 0.0)
    hourly_funding = float(asset_ctx.get("funding") or 0.0)
    annualized_funding_pct = round(hourly_funding * 24.0 * 365.0 * 100.0, 3)
    oi_coins = float(asset_ctx.get("openInterest") or 0.0)
    oi_usd = round(oi_coins * mark_px, 2)
    vol_24h_usd = round(float(asset_ctx.get("dayNtlVlm") or 0.0), 2)
    mark_oracle_basis_bps = round(((mark_px - oracle_px) / oracle_px) * 10_000.0, 3) if oracle_px > 0 else None

    card: Dict[str, Any] = {
        "coin": canonical_coin,
        "dex_namespace": dex or "native",
        "found": True,
        "observed_at_utc": now_utc,
        "mark_px": mark_px,
        "oracle_px": oracle_px,
        "mark_vs_oracle_basis_bps": mark_oracle_basis_bps,
        "hourly_funding_rate": hourly_funding,
        "annualized_funding_pct": annualized_funding_pct,
        "open_interest_usd": oi_usd,
        "volume_24h_usd": vol_24h_usd,
        "max_leverage": int(asset_meta.get("maxLeverage") or 1),
        "margin_mode": margin_mode,
        "is_isolated_only": is_isolated_only,
        "has_backstop_liquidator_vault": has_backstop_vault,
        "direct_adl_fallthrough_on_book_liq_failure": not has_backstop_vault,
        **fee_info,
        **depth_info,
        "margin_tiers": tiers,
        "reference_notional_mmr_schedule": ref_schedule,
        "notice": NON_ADVISORY_NOTICE,
    }

    if include_markdown:
        fee_tag = "10x NON-GROWTH FEE SCHEDULE" if fee_info["is_10x_non_growth_fee_trap"] else fee_info["fee_regime"]
        adl_tag = "NO BACKSTOP VAULT (Direct ADL Fallthrough)" if not has_backstop_vault else "Backstop Liquidator Eligible"
        t100k = ref_schedule[1]
        card["markdown_brief"] = (
            f"### {canonical_coin} ({dex or 'native'} perp) — Microstructure Telemetry ({now_utc})\n"
            f"- **Prices & Basis**: Mark `{mark_px}` | Oracle `{oracle_px}` | Mark-Oracle `{mark_oracle_basis_bps} bps` | Spread `{depth_info['spread_bps']} bps`\n"
            f"- **Fee Schedule**: Maker `{fee_info['maker_fee_bps']} bps` / Taker `{fee_info['taker_fee_bps']} bps` (`{fee_tag}`, scale `{fee_info['deployer_fee_scale']}`)\n"
            f"- **Margin & Backstop**: Max `{card['max_leverage']}x` | Mode `{margin_mode}` | `{adl_tag}` | `$100k` Eff. MMR `{t100k['effective_mmr_pct']}%` (`${t100k['maintenance_margin_usd']}`)\n"
            f"- **L2 Book Depth (USD)**: 5bps Bid/Ask `${depth_info['l2_bid_depth_5bps_usd']:,.0f}` / `${depth_info['l2_ask_depth_5bps_usd']:,.0f}` | "
            f"15bps Bid/Ask `${depth_info['l2_bid_depth_15bps_usd']:,.0f}` / `${depth_info['l2_ask_depth_15bps_usd']:,.0f}`\n"
            f"- **Funding & Activity**: Hourly `{hourly_funding:.6%}` (`{annualized_funding_pct}% APR`) | OI `${oi_usd:,.0f}` | 24h Vol `${vol_24h_usd:,.0f}`\n"
            f"- *Notice*: {NON_ADVISORY_NOTICE}"
        )
    return card
