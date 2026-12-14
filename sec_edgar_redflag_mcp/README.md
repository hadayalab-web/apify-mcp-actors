# SEC EDGAR Financial Statement & Filing Telemetry (AI/MCP Ready)

`sec-edgar-redflag-mcp` is a deterministic SEC EDGAR XBRL normalizer (`$0.008` per card) that extracts audited US-GAAP/IFRS financial figures directly from official US SEC endpoints, returning `~400-token` JSON and Markdown telemetry cards for up to `25` US stock tickers or 10-digit CIKs per run. Built for Model Context Protocol (MCP) clients, autonomous research agents, and quantitative screening pipelines, this Actor eliminates raw XBRL context-window overflow and taxonomy tag-selection errors.

## Why Do Raw 25 MB SEC XBRL Payloads Break LLM Agents?

Fetching raw SEC `companyfacts` JSON files directly into an LLM agent creates two empirical failure modes: payload size overflow (`5 MB to 25 MB` per issuer, equivalent to `1.2M to 6.0M+` tokens) and inconsistent XBRL concept selection across historical taxonomy revisions. `sec-edgar-redflag-mcp` resolves tickers to zero-padded 10-digit CIKs, normalizes primary annual 10-K monetary disclosures, counts recent insider and material event filings, and outputs fixed-schema telemetry records.

| Operational Metric | Direct Raw SEC EDGAR JSON Ingestion | `sec-edgar-redflag-mcp` Telemetry Card |
| :--- | :--- | :--- |
| **Payload Size per Issuer** | `5 MB to 25 MB` (`companyfacts` + `submissions`) | `~1.5 KB` (`~400 tokens` including Markdown brief) |
| **Batch Capacity per Request** | Commonly `1` issuer before LLM context truncation | Up to `25` tickers or 10-digit CIKs per run |
| **XBRL Tag Normalization** | Manual LLM disambiguation across `3,000+` GAAP tags | Deterministic canonical tag resolution (`10-K` audited facts) |
| **SEC Rate-Limit Governance** | Risk of `HTTP 403/429` under parallel agent calls | Enforced `<= 10 req/s` pacing across all SEC endpoints |
| **Insider & Cyber Event Counts** | Requires multi-array date parsing over 1,000+ filings | Pre-counted 30-day Form 4, 90-day 8-K, and Item 1.05 Cyber 8-K |

## How Does Pay-Per-Event Pricing Work for SEC Telemetry Cards?

This Actor uses Apify Pay-Per-Event (PPE) billing so automated agents pay strictly in proportion to resolved company records. Unrecognized tickers or malformed CIKs fail gracefully (`found: false`) without triggering the per-company card event charge.

| Billing Event Name | Unit Price (USD) | Trigger Condition |
| :--- | :--- | :--- |
| `actor-start` | `$0.005` | Charged once when an Actor run initializes |
| `company-redflag-card` | `$0.008` | Charged once per resolved issuer (`found: true`); `$0.000` if `found: false` |

**Cost Derivation Formula:**

$$\text{Total Run Cost} = \$0.005 + (\$0.008 \times N_{\text{resolved}})$$

* **5 S&P 500 Issuers (`AAPL`, `NVDA`, `MSFT`, `AMZN`, `GOOGL`)**: $\$0.005 + (5 \times \$0.008) = \$0.045$ total.
* **5 Requested Tickers Where 1 Ticker Is Invalid**: $\$0.005 + (4 \times \$0.008) + (1 \times \$0.000) = \$0.037$ total.
* **Maximum 25-Issuer Batch (All Resolved)**: $\$0.005 + (25 \times \$0.008) = \$0.205$ total.

## How to Connect Claude, Cursor, and Antigravity via Apify MCP Server?

AI coding environments and desktop assistants that support the Model Context Protocol can invoke `sec-edgar-redflag-mcp` over HTTPS via the hosted Apify MCP Server (`https://mcp.apify.com`). Pass `?tools=HadayaLab/sec-edgar-redflag-mcp` (or substitute the deployed Actor ID) in the endpoint query string and authenticate with an Apify API token.

Add the following server block to your Cursor (`.cursor/mcp.json`), Claude Desktop, or Antigravity MCP client configuration:

```json
{
  "mcpServers": {
    "sec-edgar-telemetry": {
      "url": "https://mcp.apify.com?tools=HadayaLab/sec-edgar-redflag-mcp",
      "headers": {
        "Authorization": "Bearer <APIFY_TOKEN>"
      }
    }
  }
}
```

Once connected, an MCP client can audit up to `25` public companies in a single tool call—for example: *"Pull SEC EDGAR 10-K cash flow, debt ratios, share dilution, and 90-day Item 1.05 cyber 8-K counts for AAPL and NVDA."*

## Execute Batch SEC Telemetry Audits via Input Schema, Python, and REST

The Actor accepts two explicit input parameters:

| Parameter | Type | Required | Constraints & Default | Description |
| :--- | :--- | :--- | :--- | :--- |
| `tickers_or_ciks` | `array<string>` | Yes | `1` to `25` items | US stock exchange tickers (e.g., `"AAPL"`, `"NVDA"`) or 10-digit CIK strings (e.g., `"0000320193"`). Case-insensitive; leading CIK zeros optional. |
| `include_markdown_brief` | `boolean` | No | Default: `true` | Populates `markdown_brief` with a compact `~120-token` Markdown summary per resolved issuer alongside structured JSON fields. |

### Sample Input JSON

```json
{
  "tickers_or_ciks": [
    "AAPL",
    "NVDA",
    "0000789019"
  ],
  "include_markdown_brief": true
}
```

### Python SDK Execution (`apify-client`)

```python
import os
from apify_client import ApifyClient

client = ApifyClient(os.environ["APIFY_TOKEN"])

run = client.actor("HadayaLab/sec-edgar-redflag-mcp").call(
    run_input={
        "tickers_or_ciks": ["AAPL", "NVDA"],
        "include_markdown_brief": True,
    }
)

for card in client.dataset(run["defaultDatasetId"]).iterate_items():
    print(f"{card['ticker']} ({card['cik']}): OCF/NI = {card['ocf_to_net_income_ratio']}")
```

### Synchronous REST API Execution (`curl`)

```bash
curl -X POST "https://api.apify.com/v2/acts/hadayalab~sec-edgar-redflag-mcp/run-sync-get-dataset-items" \
  -H "Authorization: Bearer <APIFY_TOKEN>" \
  -H "Content-Type: application/json" \
  -d '{
    "tickers_or_ciks": ["AAPL", "NVDA"],
    "include_markdown_brief": true
  }'
```

## Separate Empirical SEC Filing Facts From Derived Accounting Ratios

To prevent analytical ambiguity in downstream AI reasoning, every output record strictly separates **measured empirical facts** (extracted verbatim from SEC EDGAR submissions and audited XBRL tags) from **mathematical derivations** (computed deterministically by the Actor).

### 1. Empirical Measured & Extracted Fields (16 Fields)

| Output Field | Type | Empirical Source & Definition |
| :--- | :--- | :--- |
| `ticker` | `string` | Normalized uppercase ticker symbol (or input identifier if unresolved). |
| `cik` | `string \| null` | Zero-padded 10-digit SEC Central Index Key (`null` when `found: false`). |
| `found` | `boolean` | `true` when resolved in SEC EDGAR registry; `false` for unknown identifiers. |
| `entity_name` | `string \| null` | Legal registrant name recorded in SEC `submissions` metadata. |
| `latest_10k_date` | `string \| null` | Filing date (`YYYY-MM-DD`) of the most recent annual Form 10-K (or 20-F/40-F fallback). |
| `fiscal_period_end` | `string \| null` | Fiscal year-end date (`YYYY-MM-DD`) corresponding to the extracted annual XBRL facts. |
| `net_income_usd` | `number \| null` | Annual net income (loss) in USD from audited XBRL disclosures. |
| `operating_cash_flow_usd` | `number \| null` | Annual net cash provided by (used in) operating activities in USD. |
| `capex_usd` | `number \| null` | Annual payments to acquire property, plant, and equipment in USD. |
| `cash_and_equivalents_usd` | `number \| null` | Period-end cash and cash equivalents at carrying value in USD. |
| `long_term_debt_usd` | `number \| null` | Period-end non-current long-term debt in USD. |
| `recent_form4_30d_count` | `integer` | Count of Form 4 insider ownership filings submitted within the trailing 30 calendar days. |
| `recent_8k_90d_count` | `integer` | Count of Form 8-K current report filings submitted within the trailing 90 calendar days. |
| `recent_8k_item105_cyber_90d_count` | `integer` | Count of Form 8-K filings containing Item `1.05` (Material Cybersecurity Incidents) within 90 days. |
| `source_authority` | `string` | Provenance identifier (`"US SEC EDGAR (data.sec.gov)"`). |
| `compliance_notice` | `string` | Mandatory regulatory non-advisory disclosure attached to every telemetry record. |

### 2. Mathematical Derivations & Formatted Synthesis (4 Fields)

| Output Field | Type | Exact Formula & Null-Safety Rule |
| :--- | :--- | :--- |
| `ocf_to_net_income_ratio` | `number \| null` | `round(operating_cash_flow_usd / net_income_usd, 4)`. Returns `null` if `net_income_usd` is `0` or missing. Values `< 1.0` indicate accrual earnings exceed operating cash generation. |
| `cash_to_long_term_debt_ratio` | `number \| null` | `round(cash_and_equivalents_usd / long_term_debt_usd, 4)`. Returns `null` if `long_term_debt_usd` is `0` or missing. Measures immediate cash coverage against non-current debt. |
| `share_dilution_yoy_pct` | `number \| null` | `round(((shares_current - shares_prior_year) / shares_prior_year) * 100, 2)`. Positive values indicate net share issuance (dilution); negative values indicate net share buybacks. |
| `markdown_brief` | `string \| null` | Compact Markdown telemetry card combining empirical facts and derived ratios (`null` if `include_markdown_brief: false`). |

### Sample Output JSON (`AAPL` and `NVDA`)

```json
[
  {
    "ticker": "AAPL",
    "cik": "0000320193",
    "found": true,
    "entity_name": "Apple Inc.",
    "latest_10k_date": "2024-11-01",
    "fiscal_period_end": "2024-09-28",
    "net_income_usd": 93736000000,
    "operating_cash_flow_usd": 118254000000,
    "capex_usd": 9447000000,
    "cash_and_equivalents_usd": 29943000000,
    "long_term_debt_usd": 85750000000,
    "ocf_to_net_income_ratio": 1.2616,
    "cash_to_long_term_debt_ratio": 0.3492,
    "share_dilution_yoy_pct": -2.84,
    "recent_form4_30d_count": 4,
    "recent_8k_90d_count": 3,
    "recent_8k_item105_cyber_90d_count": 0,
    "source_authority": "US SEC EDGAR (data.sec.gov)",
    "compliance_notice": "Objective historical SEC EDGAR filing telemetry only. Zero BUY/SELL signals. Not investment, legal, or tax advice.",
    "markdown_brief": "### AAPL — Apple Inc. (CIK: 0000320193)\n- **Latest 10-K**: 2024-11-01 (Fiscal Period End: 2024-09-28)\n- **Empirical Facts (USD)**: Net Income $93,736,000,000 | Operating Cash Flow $118,254,000,000 | CapEx $9,447,000,000 | Cash $29,943,000,000 | Long-Term Debt $85,750,000,000\n- **Derived Ratios**: OCF/Net Income `1.2616` | Cash/LT Debt `0.3492` | YoY Share Dilution `-2.84%`\n- **Recent Filings**: Form 4 (30d): `4` | Form 8-K (90d): `3` | Item 1.05 Cyber 8-K (90d): `0`"
  },
  {
    "ticker": "NVDA",
    "cik": "0001045810",
    "found": true,
    "entity_name": "NVIDIA CORP",
    "latest_10k_date": "2025-02-26",
    "fiscal_period_end": "2025-01-26",
    "net_income_usd": 72880000000,
    "operating_cash_flow_usd": 64089000000,
    "capex_usd": 3236000000,
    "cash_and_equivalents_usd": 8589000000,
    "long_term_debt_usd": 8463000000,
    "ocf_to_net_income_ratio": 0.8794,
    "cash_to_long_term_debt_ratio": 1.0149,
    "share_dilution_yoy_pct": -0.41,
    "recent_form4_30d_count": 9,
    "recent_8k_90d_count": 2,
    "recent_8k_item105_cyber_90d_count": 0,
    "source_authority": "US SEC EDGAR (data.sec.gov)",
    "compliance_notice": "Objective historical SEC EDGAR filing telemetry only. Zero BUY/SELL signals. Not investment, legal, or tax advice.",
    "markdown_brief": "### NVDA — NVIDIA CORP (CIK: 0001045810)\n- **Latest 10-K**: 2025-02-26 (Fiscal Period End: 2025-01-26)\n- **Empirical Facts (USD)**: Net Income $72,880,000,000 | Operating Cash Flow $64,089,000,000 | CapEx $3,236,000,000 | Cash $8,589,000,000 | Long-Term Debt $8,463,000,000\n- **Derived Ratios**: OCF/Net Income `0.8794` | Cash/LT Debt `1.0149` | YoY Share Dilution `-0.41%`\n- **Recent Filings**: Form 4 (30d): `9` | Form 8-K (90d): `2` | Item 1.05 Cyber 8-K (90d): `0`"
  }
]
```

## Enforce Official Zero-Auth SEC EDGAR Provenance and Rate Limits

`sec-edgar-redflag-mcp` queries three authoritative, zero-authentication public US Securities and Exchange Commission endpoints directly without third-party data aggregators:

1. **Issuer Registry**: `https://www.sec.gov/files/company_tickers.json` — Maps exchange tickers to canonical 10-digit zero-padded CIKs.
2. **Submission History**: `https://data.sec.gov/submissions/CIK{cik}.json` — Supplies registrant entity metadata, latest 10-K filing dates, 30-day Form 4 counts, 90-day Form 8-K counts, and 90-day Item `1.05` cybersecurity incident counts.
3. **Audited XBRL Company Facts**: `https://data.sec.gov/api/xbrl/companyfacts/CIK{cik}.json` — Supplies audited annual monetary values and common share counts reported in US-GAAP/IFRS taxonomies.

All outbound HTTP requests declare a compliant SEC EDGAR `User-Agent` header and pass through an internal rate limiter capped strictly at `<= 10 req/s` in accordance with SEC Fair Access guidelines.

## Apply Forensic Financial Statement Methodology With Companion Guides

For analysts, engineers, and prompt architects designing automated accounting checks around the metrics returned by this Actor, HadayaLab publishes two companion educational reference books available in Amazon Kindle and Paperback editions:

* ***How to Read SEC Filings Before Stocks Crash*** (`ASIN: B0H6P8BWFB`) — Explains how to interpret divergences between net income and operating cash flow (`ocf_to_net_income_ratio`), share count expansion (`share_dilution_yoy_pct`), Form 4 insider filing clusters, and material Form 8-K disclosures (including Item 1.05 cybersecurity filings).
* ***The Visual Financial Statement Matchup Book*** (`ASIN: B0HTK7PMHR`) — Illustrates side-by-side structural comparisons of income statements, balance sheets (`cash_to_long_term_debt_ratio`), and capital expenditure intensity (`capex_usd`) across competing public issuers.

## Maintain Strict Non-Advisory Compliance Across Automated Workflows

* **Objective Historical Telemetry Only**: All monetary figures, share counts, and filing counts originate from historical public disclosures filed with the US Securities and Exchange Commission (`data.sec.gov`).
* **Zero Trading Signals**: This Actor outputs zero `BUY`, `SELL`, `HOLD`, or price-target recommendations and assigns no subjective risk scores.
* **Not Professional Advice**: Output data is provided strictly for informational, educational, and software engineering workflows. Nothing produced by `sec-edgar-redflag-mcp` constitutes investment, financial, legal, accounting, or tax advice. Verify critical figures directly against primary Form 10-K, Form 8-K, and Form 4 filings prior to making financial decisions.
