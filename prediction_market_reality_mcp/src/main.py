#!/usr/bin/env python3.12
# -*- coding: utf-8 -*-
"""Apify Pay-Per-Event (PPE) Entrypoint for Prediction Market Reality & Crowd-Distortion Card."""
from __future__ import annotations

import asyncio
from typing import List

import httpx
from apify import Actor

from .pm_reality_core import fetch_event_reality_card


async def main() -> None:
    async with Actor:
        await Actor.charge(event_name="actor-start", count=1)
        actor_input = await Actor.get_input() or {}
        queries: List[str] = list(actor_input.get("queries") or ["Fed Decision", "French Presidential"])[:10]
        top_n = int(actor_input.get("top_outcomes_limit") or 6)
        include_md = bool(actor_input.get("include_markdown_brief", True))

        headers = {"User-Agent": "HadayaLab-EventReality-Research-MCP/0.1"}
        with httpx.Client(timeout=15.0, headers=headers) as client:
            for q in queries:
                card = fetch_event_reality_card(
                    q,
                    client=client,
                    top_outcomes_limit=top_n,
                    include_markdown=include_md,
                )
                await Actor.push_data(card)
                if card.get("found"):
                    await Actor.charge(event_name="event-reality-card", count=1)


if __name__ == "__main__":
    asyncio.run(main())
