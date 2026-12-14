#!/usr/bin/env python3.12
# -*- coding: utf-8 -*-
"""Apify Pay-Per-Event (PPE) Entrypoint for Hyperliquid & HIP-3 Microstructure Telemetry Actor."""
from __future__ import annotations

import asyncio
from typing import List

import httpx
from apify import Actor

from .hl_hip3_core import fetch_coin_microstructure_card, load_dex_registries, parse_dex_and_coin


async def main() -> None:
    async with Actor:
        await Actor.charge(event_name="actor-start", count=1)
        actor_input = await Actor.get_input() or {}
        coins: List[str] = list(actor_input.get("coins") or ["BTC", "xyz:NVDA", "xyz:MSTR", "xyz:JPY"])[:25]
        include_md = bool(actor_input.get("include_markdown_brief", True))

        needed_dexs = {parse_dex_and_coin(c)[0] for c in coins}
        headers = {"User-Agent": "HadayaLab-HIP3-Microstructure-Telemetry/0.1"}

        with httpx.Client(timeout=15.0, headers=headers) as client:
            dex_cache = load_dex_registries(client, needed_dexs)
            for coin in coins:
                card = fetch_coin_microstructure_card(
                    coin,
                    client=client,
                    dex_cache=dex_cache,
                    include_markdown=include_md,
                )
                await Actor.push_data(card)
                if card.get("found"):
                    await Actor.charge(event_name="hip3-microstructure-card", count=1)


if __name__ == "__main__":
    asyncio.run(main())
