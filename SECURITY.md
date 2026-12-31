# Security Policy

## Supported Versions

| Branch | Supported |
| :--- | :--- |
| `main` (Python 3.11–3.13) | Yes |

## Security Boundary (`apify-mcp-actors`)

All Actors in this repository perform **read-only, zero-auth queries against public APIs** (SEC EDGAR, Hyperliquid public `info`, Polymarket Gamma, Kalshi public endpoints) and accept zero user private keys, wallet seeds, or exchange credentials.

## Reporting a Vulnerability

Please **do not** report undisclosed vulnerabilities (e.g., SSRF, injection, dependency risks, or parser crashes) in public GitHub issues.

Send details to **`contact@hadayalab.com`** including:
- Affected Actor directory and commit hash
- Reproduction payload or test case (with no private credentials)
- Observed impact

We acknowledge security reports within **1–2 business days (UTC+9)**.

## Canonical References

- **RFC 9116 `security.txt`**: <https://hadayalab.com/.well-known/security.txt>
- **Repository Index**: <https://hadayalab.com/open-source/>
