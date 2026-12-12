# Roadmap

This roadmap tracks the evolution of **Adaptive DDNS Updater** (`ddns-updater`) from its validated Windows prototype toward a cross-platform connectivity manager.

| Status | Meaning |
| :--- | :--- |
| **Completed** | Implemented and verified in the current codebase |
| **Partially Validated** | Working in controlled tests; needs broader edge-case testing |
| **Planned** | On the roadmap; not yet implemented |

---

## v0.1.1 — Initial Prototype (`Completed`)

- [x] Windows `NetTCPIP` snapshot collection, gateway check, `/64` prefix selection, Modified EUI-64 reconstruction, NDP retry verification, and DuckDNS `AAAA` updates.
- [x] Offline unit test suite with mocked network snapshots and HTTP responses.

## v0.1.2 — Reliability & Security Hardening (`Completed`)

- [x] Meaningful non-zero process exit codes on failed DNS updates.
- [x] Secret redaction for `URLError` reasons and unexpected HTTP response bodies.
- [x] Pre-write interface, gateway, and prefix revalidation immediately before DNS updates.
- [x] Bounded exponential backoff for transient errors/rate limits and separate handling for authentication errors.
- [x] Route-priority metric check in gateway validation and stricter globally routable IPv6 filtering.
- [x] Optional post-update `AAAA` DNS resolution verification (`--verify-dns`).
- [~] Multi-hour `--watch` stability and live prefix-change recovery (partially validated; requires live testing).

## v0.2.0 — Automatic Device Discovery & Registration (`Planned`)

- [ ] Automatic LAN device discovery and interactive registration into `config.local.json`.
- [ ] ONVIF and ISAPI device discovery integrations for cameras/NVRs.

## v0.3.0 — Linux & OpenWrt Support (`Planned`)

- [ ] Linux and OpenWrt discovery backends (`ip -6 addr`, `ip -6 route`, `ip -6 neigh`).

## v0.4.0 — Multiple DNS Providers (`Planned`)

- [ ] Pluggable DNS provider interface beyond DuckDNS (e.g., Cloudflare, Dynu, custom webhooks).

## v0.5.0 — Router Firewall Management (`Planned`)

- [ ] Explicit, authorized router firewall rule synchronization (e.g., OpenWrt).
- [ ] Strict policy: newly discovered devices are **never** exposed automatically.

## v0.6.0 — ESP32 Firmware (`Planned`)

- [ ] Embedded ESP32 firmware for low-resource, always-on LAN monitoring.

## v0.7.0 — Local Configuration Dashboard (`Planned`)

- [ ] Lightweight local configuration dashboard.

## v0.8.0 — Legacy IPv4 Device Support (`Planned`)

- [ ] Optional IPv6-to-IPv4 proxying and legacy IPv4 device support.

## v1.0.0 — Stable, Tested Release (`Planned`)

- [ ] Cross-platform compatibility, security audit, and long-running soak validation.
