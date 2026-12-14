# HadayaLab Public Telemetry MCP Actors

[![CI](https://github.com/hadayalab-web/apify-mcp-actors/actions/workflows/ci.yml/badge.svg)](https://github.com/hadayalab-web/apify-mcp-actors/actions/workflows/ci.yml)
[![Python 3.11–3.13](https://img.shields.io/badge/Python-3.11%20%7C%203.12%20%7C%203.13-3776AB?logo=python&logoColor=white)](https://github.com/hadayalab-web/apify-mcp-actors/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-047857.svg)](./LICENSE)
[![MCP Ready](https://img.shields.io/badge/Protocol-Apify%20MCP%20Server-000000)](https://mcp.apify.com)

Deterministic, zero-auth public-API financial & market-microstructure telemetry normalizers engineered for **Model Context Protocol (MCP)** clients (`https://mcp.apify.com`) and autonomous research agents.

Raw public data feeds (multi-megabyte SEC EDGAR XBRL `companyfacts` JSONs, stepped perpetual DEX `marginTables`, and multi-outcome event markets distorted by overround vig and Favorite-Longshot Bias) routinely overflow LLM context windows or induce silent numerical hallucinations. Each Actor in this monorepo compresses raw public telemetry into deterministic, schema-validated `~400-token` JSON & Markdown cards.

---

## 🏛️ Monorepo Architecture & Telemetry Engines

| Actor Directory | Upstream Public Authority | Mathematical & Accounting Normalization | Core Module |
| :--- | :--- | :--- | :--- |
| [**`sec_edgar_redflag_mcp`**](./sec_edgar_redflag_mcp) | US SEC EDGAR (`data.sec.gov` XBRL `companyfacts` & `submissions`, `<=10 req/s` compliant) | Annual `10-K` / `20-F` `OCF / Net Income` accrual quality, `Cash / Long-Term Debt` solvency, period-deduplicated YoY share dilution, `30d Form 4` insider filing velocity, and `90d 8-K Item 1.05` cybersecurity incident counts. | [`sec_redflag_core.py`](./sec_edgar_redflag_mcp/src/sec_redflag_core.py) |
| [**`hyperliquid_hip3_microstructure_mcp`**](./hyperliquid_hip3_microstructure_mcp) | HyperCore & HIP-3 Multi-DEX Public `info` API (`api.hyperliquid.xyz/info`) | Native vs HIP-3 `Growth Mode` (`0.30 / 0.90 bps`) vs `10x Non-Growth` (`3.00 / 9.00 bps × deployerFeeScale`) fee regimes, continuous multi-tier maintenance margin deductions $D_n = D_{n-1} + B_n (r_n - r_{n-1})$ at `$10k / $100k / $1M`, `onlyIsolated` missing-backstop ADL fallthrough detection, and `5 bps` / `15 bps` L2 USD book depth. | [`hl_hip3_core.py`](./hyperliquid_hip3_microstructure_mcp/src/hl_hip3_core.py) |
| [**`prediction_market_reality_mcp`**](./prediction_market_reality_mcp) | Public Polymarket Gamma & Kalshi v2 Read-Only APIs | **Power Method** ($\sum \pi_i^{k^*} = 1$, Clarke et al. 2017) and **Shin (1991, 1993)** insider-adjusted de-vigging ($z^* \in [0, 0.98)$), Favorite-Longshot Bias tail-inflation quantification (bps), thin-book headline distortion grading, and MVE-filtered Kalshi cross-venue checks. | [`pm_reality_core.py`](./prediction_market_reality_mcp/src/pm_reality_core.py) |

---

## 🧪 Local Verification & Deterministic Test Suite

All core mathematical normalizers, accounting ratio calculators, schema contracts, and HTTP transport pipelines are verified offline via `pytest` and `httpx.MockTransport` across Python `3.11`, `3.12`, and `3.13`:

```bash
python -m pip install -e ".[dev]"
pytest -v
```

---

## ⚖️ Regulatory & Editorial Safe-Harbor Notice

All three Actors expose **100% impersonal, read-only public observational data and mathematical normalizations** (FIEA Art. 29 / *Lowe v. SEC* / CFTC 17 CFR 4.14(a)(9) editorial safe-harbor). Zero user wallet or portfolio inputs, zero directional trading or wagering recommendations, and zero solicitation links.

## 📄 License

Released under the [MIT License](./LICENSE). Copyright (c) 2026 Hajime Chiba ([HadayaLab](https://hadayalab.com)).
