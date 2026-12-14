# Hyperliquid & HIP-3 Multi-DEX Fee, Margin-Tier & L2 Depth Telemetry (MCP Ready)

`hyperliquid-hip3-microstructure-mcp` is an impersonal protocol microstructure normalizer (`$0.004` per market card) that resolves fee schedules, stepped margin tiers, and L2 depth across Hyperliquid validator-operated perpetuals (`dex=""`) and builder-deployed HIP-3 perpetual DEX namespaces (`xyz`, `io`, `para`). Using strictly impersonal, read-only, unauthenticated `POST https://api.hyperliquid.xyz/info` calls (`metaAndAssetCtxs` and 20-level `l2Book`), this Actor computes exact Tier-0 protocol fee schedules, stepped `marginTables` maintenance deductions, isolated-only Auto-Deleveraging (ADL) fallthrough flags, and live USD orderbook depth for AI agents, market-structure researchers, and execution desks. Zero wallet addresses and zero private keys are accepted.

## Resolving Hidden Fee Regimes, Stepped Margin Tiers, and ADL Fallthrough Across HIP-3 Markets

Standard ticker feeds treat Hyperliquid perpetual contracts as uniform markets and report only last price, 24-hour volume, and headline leverage. Under HIP-3 (Builder-Deployed Perpetuals), each deployer namespace configures independent fee scales, multi-tier margin tables (`marginTableId >= 50` with continuous maintenance deductions `D_n`), and isolated-only margin modes that lack backstop liquidator vault coverage. Routing orders or sizing hedges without inspecting these parameters exposes execution desks to 10x higher fees (`3.00 bps` / `9.00 bps` vs `0.30 bps` / `0.90 bps`), steep maintenance margin step-ups at larger notional brackets, and direct Auto-Deleveraging when orderbook liquidations fail.

| Microstructure Parameter | Validator Native Perps (`dex=""`) | HIP-3 `Growth Mode` (`scale=1.0`) | HIP-3 `Non-Growth 10x Fee Schedule` (`scale=1.0`) |
| :--- | :--- | :--- | :--- |
| **Tier-0 Maker Fee** | `1.50 bps` (`0.0150%`) | `0.30 bps` (`0.0030%`) | `3.00 bps` (`0.0300%`) |
| **Tier-0 Taker Fee** | `4.50 bps` (`0.0450%`) | `0.90 bps` (`0.0090%`) | `9.00 bps` (`0.0900%`) |
| **`is_10x_non_growth_fee_trap`** | `false` | `false` | `true` |
| **Margin Table Structure** | Flat or stepped (`marginTableId >= 50`) | Deployer-assigned `marginTables` with `D_n` | Deployer-assigned `marginTables` with `D_n` |
| **Backstop Liquidator Coverage** | Shared HLP vault on cross-margin markets | None on `onlyIsolated` / `noCross` / `strictIsolated` | None on `onlyIsolated` / `noCross` / `strictIsolated` |
| **Failed Book Liq Fallthrough** | Backstop liquidator vault absorption | Direct ADL (`direct_adl_fallthrough_on_book_liq_failure: true`) | Direct ADL (`direct_adl_fallthrough_on_book_liq_failure: true`) |

## Transparent Pay-Per-Event Pricing with Zero Charge for Unmatched Tickers

`hyperliquid-hip3-microstructure-mcp` uses deterministic Apify Pay-Per-Event (PPE) billing. Unmatched or misspelled symbols return `found: false` in the response array and do not trigger the `$0.004` card fee.

| Event Name | Price (USD) | Billing Trigger |
| :--- | :--- | :--- |
| `actor-start` | `$0.005` | Charged once per run; includes the multi-DEX `metaAndAssetCtxs` registry load across native (`dex=""`) and HIP-3 namespaces. |
| `hip3-microstructure-card` | `$0.004` | Charged per resolved market card (`found: true`), including 20-level `l2Book` depth integration and margin-tier evaluation. |
| Unmatched symbol (`found: false`) | `$0.000` | Not charged `$0.004`; returned with `found: false` for deterministic caller error handling. |

**Deterministic Run Cost Examples:**
- **1 resolved market** (e.g., `["xyz:NVDA"]`): `$0.005 + (1 × $0.004) = $0.009`
- **4 resolved markets** (e.g., `["BTC", "xyz:NVDA", "xyz:MSTR", "xyz:JPY"]`): `$0.005 + (4 × $0.004) = $0.021`
- **25 resolved markets** (maximum batch size per run): `$0.005 + (25 × $0.004) = $0.105`

## Empirical Hyperliquid API Observations vs Derived Microstructure Formulas

Every telemetry card separates raw protocol state observed from `POST https://api.hyperliquid.xyz/info` and deterministic mathematical quantities derived from those observations.

### 1. Empirical Protocol Observations (Measured State)
- **Multi-DEX Registry & Asset Contexts (`metaAndAssetCtxs`)**: Fetched across native validator perpetuals (`dex=""`) and active HIP-3 builder namespaces (`xyz`, `io`, `para`, and registered HIP-3 deployers). Observed fields include `name`, `szDecimals`, `maxLeverage`, `marginTableId`, `marginTables`, `onlyIsolated`, `marginMode` (`noCross`, `strictIsolated`), `growthMode`, `deployerFeeScale`, `markPx`, `oraclePx`, `midPx`, hourly `funding`, `openInterest`, and `dayNtlVlm`.
- **Live 20-Level Orderbook (`l2Book`)**: Fetched per resolved market to read resting bid and ask levels `(px, sz, n)` up to 20 price levels per side.

### 2. Derived Microstructure Metrics (Exact Formulas)
1. **Exact Tier-0 Protocol Fee Schedule**:
   - **Validator Native Perps (`dex=""`)**: Evaluates to `1.50 bps` Maker / `4.50 bps` Taker.
   - **HIP-3 `Growth Mode`**: Evaluates to `0.30 bps` Maker / `0.90 bps` Taker at `scale=1.0` (a 90% protocol reduction relative to the default 2x HIP-3 schedule, scaled according to `deployerFeeScale`).
   - **HIP-3 `Non-Growth 10x Fee Schedule`**: Evaluates to `3.00 bps` Maker / `9.00 bps` Taker at `scale=1.0`—10x the Growth Mode fee rate—and sets `is_10x_non_growth_fee_trap: true`.
2. **Multi-Tier `marginTables` Resolution (`marginTableId >= 50`)**:
   - For flat tables (`marginTableId < 50`), a single tier applies with `mmr_rate = 1 / (2 * maxLeverage)` and `maintenance_deduction_usd = 0`.
   - For stepped multi-tier tables (`marginTableId >= 50`), each bracket `n` with notional lower bound `B_n` and bracket leverage `maxLeverage_n` has an exact stepped maintenance margin rate:
     `mmr_rate = 1 / (2 * maxLeverage_n)`
   - Continuous maintenance deduction `D_n` (`maintenance_deduction_usd`) preserves continuity of required maintenance margin across tier boundaries, starting at `D_0 = 0`:
     `D_n = D_{n-1} + B_n * (mmr_rate_n - mmr_rate_{n-1})`
   - The Actor evaluates active `mmr_rate`, `maintenance_deduction_usd`, and net dollar maintenance margin (`notional * mmr_rate - maintenance_deduction_usd`) at three standardized, impersonal reference notionals: `$10,000`, `$100,000`, and `$1,000,000`.
3. **Backstop Liquidator vs Direct Auto-Deleveraging (ADL) Flag**:
   - Inspects `onlyIsolated`, `noCross`, and `strictIsolated` constraints. HIP-3 contracts restricted to isolated margin lack shared backstop liquidator vault coverage (`has_backstop_liquidator_vault: false`), setting `direct_adl_fallthrough_on_book_liq_failure: true` because underwater positions that fail orderbook liquidation fall through directly to Auto-Deleveraging against opposing positions.
4. **Live L2 Orderbook Liquidity, Basis, and Annualized Funding**:
   - **Top-of-Book Spread**: `spread_bps = ((best_ask - best_bid) / mid_px) * 10000`, where `mid_px = (best_bid + best_ask) / 2`.
   - **Band-Integrated USD Depth (`5 bps` & `15 bps`)**: Sums `px * sz` in USD across resting bid and ask levels within `5 bps` and `15 bps` of `mid_px`, outputting `l2_bid_depth_5bps_usd`, `l2_ask_depth_5bps_usd`, `l2_bid_depth_15bps_usd`, and `l2_ask_depth_15bps_usd`.
   - **Mark-Oracle Basis**: `mark_vs_oracle_basis_bps = ((mark_px - oracle_px) / oracle_px) * 10000`.
   - **Annualized Funding Rate**: `annualized_funding_pct = hourly_funding * 24 * 365 * 100`.

## Connecting AI Agents via Apify MCP Server in Claude, Cursor, and Antigravity

Connect AI agents and IDE assistants to `hyperliquid-hip3-microstructure-mcp` through the hosted Apify Model Context Protocol endpoint (`https://mcp.apify.com`).

### Streamable HTTP MCP Configuration (Cursor, Antigravity, Claude Code)

Add the following server entry to `.cursor/mcp.json`, your Antigravity MCP settings, or your MCP client configuration file, replacing `<YOUR_APIFY_API_TOKEN>` with your Apify API token (and `<ACTOR_OWNER>` with the Actor's Apify namespace if pinning to a single tool):

```json
{
  "mcpServers": {
    "hyperliquid-hip3-microstructure": {
      "url": "https://mcp.apify.com?actors=<ACTOR_OWNER>/hyperliquid-hip3-microstructure-mcp",
      "headers": {
        "Authorization": "Bearer <YOUR_APIFY_API_TOKEN>"
      }
    }
  }
}
```

To enable dynamic Actor discovery across your Apify account without pinning the query string, set `"url": "https://mcp.apify.com"` and instruct your agent to invoke `hyperliquid-hip3-microstructure-mcp`.

### Stdio Bridge Configuration (Claude Desktop Local Config)

For MCP clients that require a local `stdio` command wrapper in `claude_desktop_config.json`:

```json
{
  "mcpServers": {
    "hyperliquid-hip3-microstructure": {
      "command": "npx",
      "args": [
        "-y",
        "@apify/actors-mcp-server",
        "--actors",
        "<ACTOR_OWNER>/hyperliquid-hip3-microstructure-mcp"
      ],
      "env": {
        "APIFY_TOKEN": "<YOUR_APIFY_API_TOKEN>"
      }
    }
  }
}
```

## Input Parameters and Normalized Microstructure Telemetry Schema

### Input Fields

| Field | Type | Constraints / Default | Description |
| :--- | :--- | :--- | :--- |
| `coins` | `string[]` | Required; `1` to `25` symbols | Tickers to resolve. Use bare tickers for validator native perps (`"BTC"`, `"ETH"`, `"SOL"`) and `<dex>:<symbol>` notation for HIP-3 builder namespaces (`"xyz:NVDA"`, `"xyz:MSTR"`, `"xyz:JPY"`, `"io:GOLD"`, `"para:SPX"`). |
| `include_markdown_brief` | `boolean` | Optional; default `true` | Appends a compact Markdown comparison brief to the output payload so LLM agents can parse multi-market telemetry with minimal context tokens. |

### Sample JSON Input

```json
{
  "coins": [
    "BTC",
    "xyz:NVDA",
    "xyz:MSTR",
    "xyz:JPY"
  ],
  "include_markdown_brief": true
}
```

### Sample JSON Output (Illustrative Point-in-Time Snapshot)

The sample payload below illustrates the exact field names and mathematical relationships returned per resolved card (stepped `mmr_rate` and continuous `maintenance_deduction_usd` across brackets, fee schedule flags, ADL fallthrough flags, and L2 depth metrics):

```json
{
  "observed_at_utc": "2026-04-12T08:15:00Z",
  "source_endpoint": "POST https://api.hyperliquid.xyz/info",
  "requested_count": 4,
  "resolved_count": 4,
  "cards": [
    {
      "query": "BTC",
      "found": true,
      "dex": "",
      "coin": "BTC",
      "is_hip3_builder_market": false,
      "fee_schedule": {
        "regime": "native_validator_perp",
        "growth_mode": false,
        "deployer_fee_scale": null,
        "tier0_maker_bps": 1.5,
        "tier0_taker_bps": 4.5,
        "is_10x_non_growth_fee_trap": false
      },
      "margin_schedule": {
        "margin_table_id": 56,
        "is_multi_tier_table": true,
        "max_leverage": 40,
        "reference_notional_tiers": {
          "10000": {
            "notional_usd": 10000,
            "bracket_max_leverage": 40,
            "mmr_rate": 0.0125,
            "maintenance_deduction_usd": 0.0,
            "required_maintenance_margin_usd": 125.0
          },
          "100000": {
            "notional_usd": 100000,
            "bracket_max_leverage": 40,
            "mmr_rate": 0.0125,
            "maintenance_deduction_usd": 0.0,
            "required_maintenance_margin_usd": 1250.0
          },
          "1000000": {
            "notional_usd": 1000000,
            "bracket_max_leverage": 40,
            "mmr_rate": 0.0125,
            "maintenance_deduction_usd": 0.0,
            "required_maintenance_margin_usd": 12500.0
          }
        }
      },
      "liquidation_mechanics": {
        "only_isolated": false,
        "margin_mode": "cross_and_isolated",
        "has_backstop_liquidator_vault": true,
        "direct_adl_fallthrough_on_book_liq_failure": false
      },
      "market_and_l2_telemetry": {
        "mid_px": 84250.5,
        "mark_px": 84252.0,
        "oracle_px": 84245.0,
        "spread_bps": 0.12,
        "l2_bid_depth_5bps_usd": 4820500.0,
        "l2_ask_depth_5bps_usd": 4615200.0,
        "l2_bid_depth_15bps_usd": 14290000.0,
        "l2_ask_depth_15bps_usd": 13840000.0,
        "mark_vs_oracle_basis_bps": 0.83,
        "annualized_funding_pct": 10.95,
        "open_interest_usd": 3185000000.0,
        "volume_24h_usd": 6420000000.0
      }
    },
    {
      "query": "xyz:NVDA",
      "found": true,
      "dex": "xyz",
      "coin": "xyz:NVDA",
      "is_hip3_builder_market": true,
      "fee_schedule": {
        "regime": "hip3_growth_mode",
        "growth_mode": true,
        "deployer_fee_scale": 1.0,
        "tier0_maker_bps": 0.3,
        "tier0_taker_bps": 0.9,
        "is_10x_non_growth_fee_trap": false
      },
      "margin_schedule": {
        "margin_table_id": 52,
        "is_multi_tier_table": true,
        "max_leverage": 20,
        "reference_notional_tiers": {
          "10000": {
            "notional_usd": 10000,
            "bracket_max_leverage": 20,
            "mmr_rate": 0.025,
            "maintenance_deduction_usd": 0.0,
            "required_maintenance_margin_usd": 250.0
          },
          "100000": {
            "notional_usd": 100000,
            "bracket_max_leverage": 10,
            "mmr_rate": 0.05,
            "maintenance_deduction_usd": 1250.0,
            "required_maintenance_margin_usd": 3750.0
          },
          "1000000": {
            "notional_usd": 1000000,
            "bracket_max_leverage": 5,
            "mmr_rate": 0.1,
            "maintenance_deduction_usd": 13750.0,
            "required_maintenance_margin_usd": 86250.0
          }
        }
      },
      "liquidation_mechanics": {
        "only_isolated": true,
        "margin_mode": "strictIsolated",
        "has_backstop_liquidator_vault": false,
        "direct_adl_fallthrough_on_book_liq_failure": true
      },
      "market_and_l2_telemetry": {
        "mid_px": 138.46,
        "mark_px": 138.47,
        "oracle_px": 138.4,
        "spread_bps": 1.44,
        "l2_bid_depth_5bps_usd": 185400.0,
        "l2_ask_depth_5bps_usd": 179200.0,
        "l2_bid_depth_15bps_usd": 642000.0,
        "l2_ask_depth_15bps_usd": 618500.0,
        "mark_vs_oracle_basis_bps": 5.06,
        "annualized_funding_pct": 10.95,
        "open_interest_usd": 28450000.0,
        "volume_24h_usd": 94120000.0
      }
    },
    {
      "query": "xyz:MSTR",
      "found": true,
      "dex": "xyz",
      "coin": "xyz:MSTR",
      "is_hip3_builder_market": true,
      "fee_schedule": {
        "regime": "hip3_non_growth_10x",
        "growth_mode": false,
        "deployer_fee_scale": 1.0,
        "tier0_maker_bps": 3.0,
        "tier0_taker_bps": 9.0,
        "is_10x_non_growth_fee_trap": true
      },
      "margin_schedule": {
        "margin_table_id": 54,
        "is_multi_tier_table": true,
        "max_leverage": 10,
        "reference_notional_tiers": {
          "10000": {
            "notional_usd": 10000,
            "bracket_max_leverage": 10,
            "mmr_rate": 0.05,
            "maintenance_deduction_usd": 0.0,
            "required_maintenance_margin_usd": 500.0
          },
          "100000": {
            "notional_usd": 100000,
            "bracket_max_leverage": 5,
            "mmr_rate": 0.1,
            "maintenance_deduction_usd": 2500.0,
            "required_maintenance_margin_usd": 7500.0
          },
          "1000000": {
            "notional_usd": 1000000,
            "bracket_max_leverage": 3,
            "mmr_rate": 0.166667,
            "maintenance_deduction_usd": 19166.67,
            "required_maintenance_margin_usd": 147500.0
          }
        }
      },
      "liquidation_mechanics": {
        "only_isolated": true,
        "margin_mode": "noCross",
        "has_backstop_liquidator_vault": false,
        "direct_adl_fallthrough_on_book_liq_failure": true
      },
      "market_and_l2_telemetry": {
        "mid_px": 312.25,
        "mark_px": 312.4,
        "oracle_px": 312.0,
        "spread_bps": 3.2,
        "l2_bid_depth_5bps_usd": 62400.0,
        "l2_ask_depth_5bps_usd": 58900.0,
        "l2_bid_depth_15bps_usd": 245000.0,
        "l2_ask_depth_15bps_usd": 231800.0,
        "mark_vs_oracle_basis_bps": 12.82,
        "annualized_funding_pct": 18.4,
        "open_interest_usd": 9820000.0,
        "volume_24h_usd": 31500000.0
      }
    }
  ]
}
```

## Pre-Trade Execution Cost, Margin Budgeting, and ADL Screening Workflows

- **Pre-Trade Fee Regime Verification**: Detect whether a builder-deployed HIP-3 contract runs in `Growth Mode` (`0.30 bps` / `0.90 bps` at `scale=1.0`) or imposes the `Non-Growth 10x Fee Schedule` (`3.00 bps` / `9.00 bps`, flagged via `is_10x_non_growth_fee_trap`) before dispatching market or limit orders.
- **Stepped Maintenance Margin Modeling**: Audit exact `mmr_rate` and continuous `maintenance_deduction_usd` values across `$10,000`, `$100,000`, and `$1,000,000` notional tiers on `marginTableId >= 50` contracts without manually parsing raw nested Hyperliquid `marginTables` arrays.
- **Isolated-Only ADL Counterparty Screening**: Identify `onlyIsolated`, `noCross`, and `strictIsolated` HIP-3 markets where `has_backstop_liquidator_vault` is `false` and failed book liquidations route directly to Auto-Deleveraging (`direct_adl_fallthrough_on_book_liq_failure: true`).
- **Liquidity & Off-Hours Basis Observation**: Compare resting USD depth inside `5 bps` and `15 bps` bands (`l2_bid_depth_5bps_usd`, `l2_ask_depth_15bps_usd`, `spread_bps`) alongside `mark_vs_oracle_basis_bps` and `annualized_funding_pct` on 24/7 synthetic equity and FX perpetuals (`xyz:NVDA`, `xyz:MSTR`, `xyz:JPY`).

## Zero-Credential Architecture and Multi-Jurisdictional Regulatory Safe-Harbor Notice

### Impersonal, Zero-Auth Protocol Architecture
This Actor executes read-only, unauthenticated HTTP `POST` queries exclusively against the public Hyperliquid `https://api.hyperliquid.xyz/info` endpoint. It never requests, accepts, logs, or processes wallet addresses, private keys, API secrets, or user-specific account positions. Reference notional evaluations (`$10,000`, `$100,000`, `$1,000,000`) are fixed, impersonal protocol constants applied identically to all callers.

### Regulatory Safe-Harbor Notice
All telemetry produced by `hyperliquid-hip3-microstructure-mcp` consists solely of impersonal, factual observations and deterministic mathematical normalizations of public blockchain protocol parameters and public L2 orderbook state. Nothing in the Actor's JSON or Markdown outputs constitutes investment advice, directional trading signals, transaction solicitation, execution routing advice, or individualized risk management.

This software and its standardized, non-personalized market-structure data outputs operate strictly as impersonal information publishing outside the scope of Investment Advisory and Agency Business registration under Article 29 of the Financial Instruments and Exchange Act of Japan (FIEA), within the bona fide impersonal publisher exclusion established under *Lowe v. SEC*, 472 U.S. 181 (1985), and within the commodity trading advisor exemption under CFTC Regulation 17 CFR § 4.14(a)(9) as standardized technical market data not tailored to the commodity interest account or financial circumstances of any specific person. Users bear sole responsibility for independent verification of protocol parameters and all downstream research or execution decisions.
