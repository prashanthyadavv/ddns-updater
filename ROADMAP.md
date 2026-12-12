# Roadmap

This roadmap tracks the evolution of **Adaptive DDNS Updater** (`ddns-updater`) from its validated Windows prototype (`v0.1.1`) toward a cross-platform connectivity manager.

| Status | Meaning |
| :--- | :--- |
| **Completed** | Implemented and verified in the current codebase |
| **Partially Validated** | Working in controlled tests; needs broader edge-case testing |
| **Planned** | On the roadmap; not yet implemented |

---

## v0.1.1 — Current Working Prototype (`Completed` / `Partially Validated`)

- [x] Windows `NetTCPIP` snapshot collection (`Get-NetAdapter`, `Get-NetIPAddress`, `Get-NetRoute`, `Get-NetNeighbor`).
- [x] Expected link-local gateway verification (`::/0` check).
- [x] Single preferred on-link global `/64` prefix selection.
- [x] Modified EUI-64 IPv6 address reconstruction and MAC normalization.
- [x] Active ICMPv6 probing with NDP `Reachable` verification and retry loop.
- [x] Explicit opt-in DuckDNS `AAAA` updates (`ipv6=` parameter) using stdlib `urllib`.
- [x] Offline unit test suite with mocked network snapshots and HTTP responses.
- [~] Live prefix-change recovery and multi-hour `--watch` stability (partially validated).

## v0.1.2 — Reliability & Monitoring (`Planned`)

- [ ] Structured logging and backoff during transient network outages in `--watch` mode.
- [ ] External connectivity monitoring hooks.

## v0.2.0 — Cross-Platform Discovery & Integrations (`Planned`)

- [ ] Linux and OpenWrt discovery backends (`ip -6 addr`, `ip -6 route`, `ip -6 neigh`).
- [ ] Advanced IPv4 and IPv6 device discovery.
- [ ] ONVIF and ISAPI device discovery integrations for cameras/NVRs.

## v0.3.0 — Multiple DNS Providers (`Planned`)

- [ ] Pluggable DNS provider interface beyond DuckDNS (e.g., Cloudflare, Dynu, custom webhooks).

## v0.4.0 — Router Firewall Synchronization & Dashboard (`Planned`)

- [ ] Explicit, authorized router firewall rule synchronization (e.g., OpenWrt).
- [ ] Lightweight local configuration dashboard.
- [ ] Strict policy: newly discovered devices are **never** exposed automatically.

## v0.5.0 — Embedded & Legacy Connectivity (`Planned`)

- [ ] ESP32 embedded firmware for low-resource, always-on LAN monitoring.
- [ ] Optional IPv6-to-IPv4 proxying for legacy IPv4-only clients.

## v1.0.0 — Stable Release (`Planned`)

- [ ] Cross-platform compatibility, security audit, and long-running soak validation.
