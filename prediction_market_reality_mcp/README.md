# Prediction Market Reality & Crowd-Distortion Card (Newsroom / MCP Ready)

`prediction-market-reality-mcp` is an epistemic verification Actor and Model Context Protocol (MCP) tool (`$0.005` per event card) built for **data journalists, newsrooms, policy researchers, Substack and financial writers, and AI news agents**. When a screenshot of a prediction market "headline percentage" goes viral on social media, raw contract prices summing to `104%–125%` rarely equal calibrated consensus probabilities. Multi-outcome bookmaker overround, favorite-longshot bias (FLB), wide bid-ask spreads, and shallow `< $2,500` orderbooks routinely allow a few hundred dollars to manufacture dramatic headline odds.

This Actor queries public, read-only orderbook and event metadata (`gamma-api.polymarket.com/events`) alongside automated public cross-venue reference quotes (`api.elections.kalshi.com/trade-api/v2/markets`), strips vig and tail inflation using peer-reviewed econometric solvers, audits resolution fine print, and assigns an explicit newsroom reliability grade. It contains **zero wagering links, zero referral codes, and zero wallet or trading inputs**.

## Newsroom Headline Reliability Grades and Pay-Per-Event Pricing

Before citing a prediction market percentage in an article, broadcast segment, or automated research brief, editors need to know whether an implied probability is backed by deep two-sided liquidity or vulnerable to small-dollar manipulation. `prediction-market-reality-mcp` classifies every matched event into one of three microstructure tiers (`headline_reliability_grade`) and bills strictly per matched audit card.

### Headline Reliability Classification Thresholds

| `headline_reliability_grade` | Empirical Microstructure Criteria | Vulnerability to Price Distortion | Editorial Citing Guidance |
| :--- | :--- | :--- | :--- |
| `DEEP_INSTITUTIONAL_CALIBRATION` | Orderbook depth `>= $25,000` **and** median bid-ask spread `<= 3.5c` | Low; requires substantial capital to move mid-market odds | Suitable for citing as an active market-implied probability alongside Shin/Power de-vigged figures and contract resolution terms |
| `MODERATE_VIG_OR_SPREAD_NOISE` | Depth and spread between thin-book danger thresholds and institutional depth | Moderate; multi-outcome vig and spread bounce add 1%–5% quote noise | Cite calibrated `shin_devig_true_pct` or `power_devig_true_pct` rather than raw "Yes" midpoints; disclose spread width |
| `HIGH_DISTORTION_THIN_BOOK` | Liquidity `< $2,500`, **or** 24h volume `< $1,000`, **or** median spread `> 8.0c` | High; minor retail orders can manufacture viral headline spikes | Do **not** cite raw percentages as public or institutional consensus; flag thin-book microstructure in reporting |

### Pay-Per-Event (PPE) Billing Schedule

| Billing Event Name | Unit Price (USD) | Trigger Condition | Unmatched Query Policy |
| :--- | :--- | :--- | :--- |
| `actor-start` | `$0.005` | Charged once per Actor execution | Applies once regardless of batch size (`1` to `10` keywords) |
| `event-reality-card` | `$0.005` | Charged once per matched event card (`found: true`) | Unmatched queries (`found: false`) incur **`$0.000`** card charge |

A single-event verification run costs **`$0.010`** (`$0.005` start + `$0.005` matched card). A 5-keyword newsroom batch where 4 events match and 1 keyword returns `found: false` costs **`$0.025`** (`$0.005` start + `4 x $0.005` matched cards).

## Separating Empirical Orderbook Facts from De-Vigged Probability Derivations

Rigorous data journalism requires separating directly observed market data from model-derived probability estimates. Every output card maintains a strict boundary between raw public telemetry and mathematical calibration.

### 1. Empirical Measured Facts (Read-Only Public Telemetry)

The Actor fetches live, unauthenticated market records without placing orders, authenticating wallets, or generating platform referral URLs:

* **Primary Event & CLOB Telemetry (`gamma-api.polymarket.com/events`)**: Extracts outcome labels, raw "Yes" prices, best bid/ask spreads, resting liquidity depth, 24-hour traded volume, raw probability simplex sum (`raw_yes_sum_pct`), gross multi-outcome overround (`overround_vig_pct`), scheduled expiration (`end_date_iso`), and settlement rules (`resolution_clause_summary`).
* **Automated Cross-Venue Check (`api.elections.kalshi.com/trade-api/v2/markets`)**: Queries public Kalshi election and macroeconomic market endpoints, filters out noisy multi-leg combo tickers, and pairs single-event contracts to report `kalshi_ticker` and `kalshi_mid_implied_pct`.

### 2. Mathematical Probability Derivations (Shin & Power De-Vigging)

In a multi-outcome event (such as a central bank rate decision or a multi-candidate election), raw "Yes" prices across mutually exclusive outcomes frequently sum to `104%`–`125%`. Dividing each raw price by the sum (`naive proportional normalization`) fails to correct **favorite-longshot bias (FLB)**—the empirical regularity in which speculative crowds overpay for low-probability tail outcomes relative to high-probability favorites.

To isolate calibrated consensus probabilities, the Actor solves two independent econometric models on the observed outcome simplex:

* **Shin (1991, 1993) Insider-Adjusted True Probabilities (`shin_devig_true_pct`, `shin_insider_z`)**: Models a market maker quoting prices against a fraction $z$ (`shin_insider_z`) of informed flow amid uninformed noise traders. Solving the non-linear Shin constraint $\sum_{i=1}^{N} p_i(z) = 1$ compresses inflated longshot odds far more aggressively than liquid favorites.
* **Power Method True Probabilities (`power_devig_true_pct`, `power_exponent_k`)**: Implements the Clarke, Kovalchik & Ingram (2017) constant-elasticity calibration by numerically solving $\sum_{i=1}^{N} q_i^{k} = 1$ for exponent $k > 1$ (`power_exponent_k`), providing an independent benchmark for non-linear vig removal.
* **Tail Inflation Basis Points (`flb_tail_inflation_bps`)**: Quantifies per-outcome distortion in basis points (`100 bps = 1.00 percentage point`), allowing journalists to state precisely how much a raw headline quote overstates a tail outcome relative to calibrated probability.

## Auditing Thin Orderbooks and Multi-Outcome Crowd Distortions

Viral social posts routinely strip away orderbook context. Three structural mechanisms explain why raw prediction market screenshots mislead general audiences:

1. **Manufactured Odds on Thin Orderbooks**: When resting liquidity sits below `$2,500` or 24-hour volume falls under `$1,000`, buying `$150` to `$400` of a "Yes" contract can sweep several price levels and push the displayed last-traded price from `12%` to `28%`. `prediction-market-reality-mcp` flags these markets immediately as `HIGH_DISTORTION_THIN_BOOK`.
2. **Multi-Candidate Overround Inflation**: In an 8-way parliamentary or presidential primary field where `raw_yes_sum_pct` reaches `114.0%` (`overround_vig_pct: 14.0`), six minor candidates quoted at `4%` each represent `24%` of raw headline share, even when their Shin-calibrated combined probability is below `15%`.
3. **Resolution Clause Divergence**: A contract titled after a major geopolitical or regulatory headline often settles on a narrow procedural trigger (for example, an official gazette filing date in UTC rather than an informal press announcement). Extracting `end_date_iso` and `resolution_clause_summary` side-by-side with `kalshi_cross_venue_check` exposes cases where cross-market price gaps stem from differing contract definitions rather than genuine disagreement.

## Input Parameters for Batch Event Audits and Newsroom Briefs

The Actor accepts a compact JSON configuration designed for both interactive Console runs and automated AI agent tool calls.

| Parameter | Type | Constraints / Default | Purpose |
| :--- | :--- | :--- | :--- |
| `queries` | `array<string>` | Required; `1` to `10` keywords | Event search queries (for example, `["Fed Decision", "French Presidential"]`) |
| `top_outcomes_limit` | `integer` | `2` to `15` (Default: `8`) | Maximum number of leading outcomes returned per matched event |
| `include_markdown_brief` | `boolean` | Default: `true` | Generates a copy-ready Markdown newsroom verification table and citation note per card |

### Sample JSON Input

```json
{
  "queries": [
    "Fed Decision",
    "French Presidential"
  ],
  "top_outcomes_limit": 5,
  "include_markdown_brief": true
}
```

## Structured Output Schema and Audited Event Reality Card

Each item pushed to the default Apify dataset corresponds to one input query. Matched events return empirical microstructure metrics, Shin and Power de-vigged probabilities, resolution fine print, and cross-venue checks; unmatched queries return `found: false` with zero `event-reality-card` charge.

### Sample JSON Output (`found: true` and `found: false`)

```json
[
  {
    "query": "Fed Decision",
    "found": true,
    "event_title": "Fed Decision in Next FOMC Meeting",
    "headline_reliability_grade": "DEEP_INSTITUTIONAL_CALIBRATION",
    "raw_yes_sum_pct": 104.0,
    "overround_vig_pct": 4.0,
    "shin_insider_z": 0.0205,
    "power_exponent_k": 1.0531,
    "end_date_iso": "2026-05-06T18:00:00Z",
    "resolution_clause_summary": "Resolves according to the target federal funds rate range stated in the official FOMC post-meeting policy statement.",
    "kalshi_cross_venue_check": {
      "matched": true,
      "kalshi_ticker": "KXFEDDECISION-26MAY",
      "kalshi_mid_implied_pct": 71.0
    },
    "outcomes": [
      {
        "outcome_label": "No change (0 bps)",
        "raw_yes_pct": 72.0,
        "shin_devig_true_pct": 70.3,
        "power_devig_true_pct": 70.75,
        "flb_tail_inflation_bps": 170.0
      },
      {
        "outcome_label": "25 bps decrease",
        "raw_yes_pct": 24.0,
        "shin_devig_true_pct": 22.76,
        "power_devig_true_pct": 22.25,
        "flb_tail_inflation_bps": 124.0
      },
      {
        "outcome_label": "50+ bps decrease",
        "raw_yes_pct": 8.0,
        "shin_devig_true_pct": 6.95,
        "power_devig_true_pct": 7.0,
        "flb_tail_inflation_bps": 105.0
      }
    ],
    "markdown_brief": "### Newsroom Reality Card: Fed Decision in Next FOMC Meeting\n- **Reliability Grade**: `DEEP_INSTITUTIONAL_CALIBRATION`\n- **Raw Simplex Sum / Overround**: `104.0%` (`+4.0%` vig)\n- **Lead Outcome**: No change (`72.0%` raw -> `70.30%` Shin / `70.75%` Power; Kalshi `KXFEDDECISION-26MAY` mid `71.0%`)"
  },
  {
    "query": "Nonexistent Municipal Bond Referendum 2099",
    "found": false,
    "billing_note": "No matching active public event found; event-reality-card fee not charged."
  }
]
```

## Connecting AI Research Agents via Apify MCP Server

Newsroom copilots and autonomous research agents running in **Claude Desktop, Cursor, or Antigravity** can invoke `prediction-market-reality-mcp` on demand through the official Apify MCP Server (`https://mcp.apify.com`) to fact-check viral odds claims mid-draft.

### Copy-Paste MCP Configuration (`mcp.json` / `claude_desktop_config.json`)

Replace `<YOUR_APIFY_API_TOKEN>` with your Apify API token and `<YOUR_ACTOR_USERNAME>` with the publisher namespace (or select `prediction-market-reality-mcp` in your Apify MCP toolset):

```json
{
  "mcpServers": {
    "apify-prediction-reality": {
      "url": "https://mcp.apify.com?actors=<YOUR_ACTOR_USERNAME>/prediction-market-reality-mcp",
      "headers": {
        "Authorization": "Bearer <YOUR_APIFY_API_TOKEN>"
      }
    }
  }
}
```

### Recommended Agent Verification Prompt

```text
Use prediction-market-reality-mcp to audit ["Fed Decision", "French Presidential"] with top_outcomes_limit=6.
Report each event's headline_reliability_grade, compare raw Yes percentages against shin_devig_true_pct and power_devig_true_pct, highlight flb_tail_inflation_bps on longshot outcomes, summarize resolution_clause_summary, and compare against kalshi_cross_venue_check. Do not cite HIGH_DISTORTION_THIN_BOOK contracts as consensus probabilities.
```

## Pre-Publication Fact-Checking Checklist for Editors and Analysts

1. **Gate on `headline_reliability_grade` First**: If an event returns `HIGH_DISTORTION_THIN_BOOK`, treat viral screenshots of its price chart as unverified thin-book noise rather than crowd wisdom.
2. **Report De-Vigged Probabilities Over Raw Sums**: When `overround_vig_pct` exceeds `2.5%`, cite `shin_devig_true_pct` or `power_devig_true_pct` and note `flb_tail_inflation_bps` whenever discussing tail candidates below `15%`.
3. **Inspect `resolution_clause_summary` and `end_date_iso`**: Confirm that the contract's legal settlement deadline and adjudicating source match the real-world policy timeline described in your story.
4. **Verify Cross-Venue Alignment**: Compare the primary de-vigged probability against `kalshi_mid_implied_pct` (`kalshi_ticker`). A divergence greater than `4` to `5` percentage points usually signals either thin liquidity on one venue or a subtle difference in settlement cutoffs.

## Epistemic Scope and Strict Editorial Safe-Harbor Notice

`prediction-market-reality-mcp` provides **epistemic news-probability and media-literacy measurement telemetry solely for journalism, policy analysis, and academic research**.

* **Not Financial or Wagering Advice**: Nothing produced by this Actor constitutes investment, legal, financial, trading, or wagering advice, nor a recommendation to participate in any event contract or derivatives venue.
* **Zero Platform Solicitation**: This tool operates strictly on unauthenticated, read-only public market data. It includes zero wagering links, zero affiliate or referral codes, and zero order-execution or wallet-connection functionality. Users remain solely responsible for complying with applicable local laws and editorial standards when publishing market-implied probability research.
