# Experimental Results

This document records **only** functionality that has been experimentally tested and observed in a real Windows 11 home-LAN environment during `v0.1.0` / `v0.1.1` development. It does not claim production readiness.

## December 12, 2026 Validation Summary (`v0.1.1`)

| Test Area | Observed Result |
| :--- | :--- |
| **Offline unit test suite** | **30 / 30** offline unit tests passed (mocked network snapshots, ICMP probes, DNS lookups, and DuckDNS HTTP responses). |
| **Multi-device EUI-64 verification** | **6 registered EUI-64 devices** (including an NVR) successfully verified on Windows 11 via PowerShell `NetTCPIP` and NDP `Reachable` checks. |
| **DuckDNS publishing & `AAAA` check** | DuckDNS `AAAA` update succeeded (`ipv6=` parameter) and post-update `AAAA` resolution verification succeeded. |
| **Continuous monitoring (`--watch`)** | **4 monitoring cycles** completed with **24 successful device verifications** and **75% redundant DNS requests avoided** via the in-memory reconciliation cache. |
| **Wrong-network safeguard** | Wrong-network detection succeeded in dry-run mode (cycle skipped when the expected router gateway was absent). |
| **Missing-token validation** | Running `--apply` without `DUCKDNS_TOKEN` exited with code **`2`** (`argparse` configuration/environment error). |
| **Invalid-token handling** | Running `--apply` with an invalid token returned exit code **`1`** without observed credential leakage in terminal output. |
| **Restored valid-token operation** | Running `--apply` after restoring a valid `DUCKDNS_TOKEN` returned exit code **`0`**. |
| **Router restart & prefix-change recovery** | Automatic router restart and IPv6 prefix-change recovery succeeded in `--watch` mode without restarting the updater. |
| **Network unavailability** | DNS writes were safely skipped during temporary network unavailability. |

## Earlier Prototype Baseline (`v0.1.0`)

- Verified automatic preferred `/64` prefix detection, link-local neighbor inspection, Modified EUI-64 reconstruction, and NDP 3-attempt retry verification on Windows.
- Verified controlled external IPv6 reachability to a target device using a **manually configured** router firewall exception.

## Honest Limitations & Untested Scenarios

- **Single home network:** All live tests were conducted on one residential home network; behavior across different ISPs, routers, and multi-prefix LANs is untested.
- **No resource benchmarks:** CPU, memory, and power consumption have not been formally benchmarked.
- **Long-term stability untested:** Multi-hour or multi-day continuous `--watch` soak testing has not been performed.
- **External accessibility & firewall sync unverified:** External service accessibility and automatic router firewall synchronization are unverified/not implemented (`v0.1.1` only updates DNS `AAAA` records).
- **Universal device compatibility not established:** Only pre-registered Modified EUI-64-compatible devices are supported; devices using randomized/privacy IPv6 addresses (RFC 8981) are not discovered.
- **Unimplemented platforms:** Linux/OpenWrt backends, ESP32 firmware, ONVIF/ISAPI integrations, and IPv6-to-IPv4 proxying are not implemented or tested.
