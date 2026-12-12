# Security Policy

## Supported Versions

Adaptive DDNS Updater is currently in early prototype development (`v0.1.x`). Security fixes are applied to the `main` branch.

| Version | Supported |
| :--- | :--- |
| `0.1.x` | Yes (best-effort prototype support) |
| `< 0.1.0` | No |

## Core Security Principles

1. **No Hardcoded Secrets:** API tokens (`DUCKDNS_TOKEN`) are read exclusively from environment variables and are never stored in `config.json` or `config.local.json`.
2. **Credential Redaction:** `ddns_updater.py` never prints request URLs, query parameters, or tokens to stdout or stderr—even when HTTP or network errors occur.
3. **Explicit Write Authorization:** Both `--apply` on the CLI and `"publish": true` per device are required before any DNS write is sent.
4. **Network Context Safeguard:** The `expected_gateway` check prevents updates when the host is connected to an unfamiliar network.
5. **Firewall Responsibility:** Publishing an `AAAA` record makes an IPv6 address discoverable by name; it does **not** open firewall ports. Keep your router's inbound IPv6 firewall enabled.

## Reporting a Vulnerability

If you discover a security vulnerability, please **do not** open a public GitHub issue.

Instead, report it privately via **GitHub Private Vulnerability Reporting** on the repository's **Security** tab (if enabled), or contact the repository maintainer (`@prashanthyadavv`) directly.

Please include:

1. A clear description of the vulnerability and its potential impact.
2. Steps to reproduce (using sanitized/fictional addresses and tokens).
3. Any suggested fix or mitigation, if available.
