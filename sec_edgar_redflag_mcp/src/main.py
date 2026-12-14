#!/usr/bin/env python3.12
# -*- coding: utf-8 -*-
"""Apify Pay-Per-Event (PPE) Entrypoint for SEC EDGAR Financial Statement & Filing Telemetry Actor."""
from __future__ import annotations

import asyncio
from typing import List

import httpx
from apify import Actor

from .sec_redflag_core import SEC_HEADERS, fetch_company_telemetry_card, load_ticker_to_cik_map


async def main() -> None:
    async with Actor:
        await Actor.charge(event_name="actor-start", count=1)
        actor_input = await Actor.get_input() or {}
        queries: List[str] = list(actor_input.get("tickers_or_ciks") or ["AAPL"])[:25]
        include_md = bool(actor_input.get("include_markdown_brief", True))

        with httpx.Client(timeout=20.0, headers=SEC_HEADERS, follow_redirects=True) as client:
            ticker_map = load_ticker_to_cik_map(client)
            for q in queries:
                card = fetch_company_telemetry_card(
                    q,
                    client=client,
                    ticker_map=ticker_map,
                    include_markdown=include_md,
                )
                await Actor.push_data(card)
                if card.get("found"):
                    await Actor.charge(event_name="company-redflag-card", count=1)


if __name__ == "__main__":
    asyncio.run(main())
