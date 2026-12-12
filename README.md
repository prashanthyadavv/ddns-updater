# Adaptive DDNS Updater

> **One updater. Multiple devices. Minimal resources.**

[![Tests](https://github.com/prashanthyadavv/ddns-updater/actions/workflows/tests.yml/badge.svg)](https://github.com/prashanthyadavv/ddns-updater/actions/workflows/tests.yml)
![Python 3.11+](https://img.shields.io/badge/python-3.11%2B-blue)
![Dependencies: None](https://img.shields.io/badge/dependencies-none%20(stdlib%20only)-brightgreen)
![Status: v0.1.2 Prototype](https://img.shields.io/badge/status-v0.1.2%20prototype-orange)

---

## What Is Adaptive DDNS Updater?

**Adaptive DDNS Updater** is a lightweight, hardware-independent Dynamic DNS (DDNS) tool for home and IoT networks. In `v0.1.1`, it runs on Windows to detect your router's active IPv6 `/64` prefix, verify **registered Modified EUI-64-compatible devices** via local Neighbor Discovery (NDP), and update their DuckDNS `AAAA` records—without routing or proxying your application traffic.

> **Scope of `v0.1.1`:** This prototype verifies **pre-registered, EUI-64-compatible devices on Windows** rather than performing universal automatic device discovery across all LAN hosts.

## What Problem Does It Solve?

Many residential ISPs place IPv4 connections behind **CGNAT (Carrier-Grade NAT)**—breaking traditional IPv4 port forwarding—while assigning a **dynamic IPv6 `/64` prefix** that changes whenever your router reboots or your ISP renews the lease.

Appliances such as **CCTV NVRs, IP cameras, printers, and embedded controllers** often cannot run a DDNS client themselves. When your ISP changes your IPv6 prefix, their global IPv6 addresses change silently and remote access stops working.

## How Does It Work?

```mermaid
flowchart LR
    A[Read Local Adapter<br/>Addresses, Routes, NDP] --> B{Expected Router<br/>Gateway Present?}
    B -- No --> C[Abort Cycle<br/>No DNS Changes]
    B -- Yes --> D{Single Preferred<br/>Global /64 Prefix?}
    D -- No --> C
    D -- Yes --> E[Reconstruct EUI-64 IPv6<br/>for Registered MACs]
    E --> F[Probe & Verify in<br/>NDP Neighbor Table]
    F --> G{Reachable +<br/>MAC Matches?}
    G -- No --> H[Skip Device]
    G -- Yes --> I{--apply &<br/>publish: true?}
    I -- No --> J[Dry Run Log Only]
    I -- Yes --> K[Update DuckDNS<br/>AAAA Record]
```

1. **Gateway Check:** Confirms the expected home router (`expected_gateway`) is the active default IPv6 route (`::/0`), preventing accidental updates on mobile hotspots or unfamiliar networks.
2. **Prefix Detection:** Finds the single preferred, on-link global `/64` IPv6 prefix on the selected adapter.
3. **EUI-64 Reconstruction:** Combines that `/64` prefix with each registered device's MAC address using Modified EUI-64.
4. **NDP Verification:** Probes unverified targets and confirms a fresh `Reachable` Neighbor Discovery Protocol (NDP) entry matching both IPv6 address and MAC address (with retries for stale Windows NDP entries).
5. **Explicit DNS Update:** Only devices with `"publish": true`—and only when `--apply` is passed—trigger a DuckDNS `AAAA` update.

## Real-World Use Cases

- **CCTV & NVRs:** Keep a stable hostname (`your-nvr.duckdns.org`) pointing to your NVR's current IPv6 address across ISP prefix changes, paired with an explicit router firewall rule.
- **Home Servers & NAS:** Maintain DNS records for headless servers without installing vendor-specific DDNS tools.
- **Network Printers & Lab Gear:** Track local EUI-64 devices and verify they are online before publishing DNS.
- **IoT & Embedded Nodes:** Monitor low-resource devices that cannot run their own TLS/DDNS clients.

## Currently Validated Features (`v0.1.2`)

- Automatic preferred global `/64` IPv6 prefix detection on Windows (`NetTCPIP` PowerShell module), filtering out non-public special-purpose ranges.
- Expected link-local gateway and route-priority verification (`::/0` check; accidental-network safeguard, not cryptographic authentication).
- IPv6 neighbor-table discovery and MAC-based address verification.
- Modified EUI-64 IPv6 address reconstruction.
- NDP verification retry mechanism (3 attempts with 3-second wait).
- Pre-write interface, gateway, and prefix revalidation immediately before DNS updates.
- Successful verification of six registered network devices, including an NVR (`v0.1.1`).
- DuckDNS `AAAA` integration (`ipv6=` parameter) with hourly in-memory reconciliation caching, bounded exponential backoff for transient errors/rate limits, and non-zero exit codes on update failure.
- Optional post-update DNS `AAAA` resolution check (`--verify-dns`).
- Safe-by-default **Dry Run** mode and explicit `--apply` DNS write mode.
- Zero third-party Python runtime dependencies.

> See [docs/EXPERIMENTAL_RESULTS.md](docs/EXPERIMENTAL_RESULTS.md) for details on what has been experimentally tested.

## Future Plans (Not Yet Implemented)

- Advanced IPv4 and IPv6 device discovery across Linux and OpenWrt.
- Multiple DNS providers beyond DuckDNS.
- Automatic router firewall synchronization.
- Local configuration dashboard.
- OpenWrt deployment and ESP32 embedded firmware.
- Optional IPv6-to-IPv4 proxying for legacy clients.
- External connectivity monitoring and ONVIF / ISAPI device integrations.

See [ROADMAP.md](ROADMAP.md) for the milestone breakdown.

## Prerequisites

- **Windows 10 or Windows 11** (with PowerShell 5.1+ and the built-in `NetTCPIP` module).
- **Python 3.11 or newer** recommended (`python --version`; tested in CI on Python 3.11, 3.12, and 3.13).
- A **DuckDNS** account and subdomain (only if you plan to publish DNS records).
- Native IPv6 connectivity on your local router/ISP.

## Installation

1. **Clone the repository:**

   ```powershell
   git clone https://github.com/prashanthyadavv/ddns-updater.git
   cd ddns-updater
   ```

2. **Create your local configuration:**

   ```powershell
   Copy-Item config.example.json config.local.json
   ```

No `pip install` is required—the updater uses only the Python standard library.

## Quick-Start Guide

1. **Find your Windows adapter name and router link-local gateway:**

   ```powershell
   Get-NetRoute -AddressFamily IPv6 -DestinationPrefix "::/0" | Select-Object InterfaceAlias, NextHop
   ```

2. **Edit `config.local.json`** with your adapter name (e.g., `Wi-Fi`), your router's link-local `NextHop` (e.g., `fe80::1`), and your device MAC addresses. Leave `"publish": false` while testing.

3. **Run a safe dry run (no internet writes):**

   ```powershell
   python ddns_updater.py
   ```

4. **Confirm your devices show `VERIFIED (local NDP)`** in the terminal output.

## Configuration Example

See [`config.example.json`](config.example.json) and [docs/CONFIGURATION.md](docs/CONFIGURATION.md) for every field.

```json
{
  "interface": "Wi-Fi",
  "expected_gateway": "fe80::1",
  "interval_seconds": 60,
  "devices": [
    {
      "name": "lab-host-01",
      "mac": "02-00-00-00-00-01",
      "duckdns_domain": "",
      "publish": false
    },
    {
      "name": "nvr-lab-01",
      "mac": "02-00-00-00-00-02",
      "duckdns_domain": "your-test-subdomain",
      "publish": false
    }
  ]
}
```

## DuckDNS Setup

1. Create a test subdomain at [duckdns.org](https://www.duckdns.org/).
2. In `config.local.json`, set `"duckdns_domain": "your-test-subdomain"` and `"publish": true` **only** for the device you want to publish.
3. Supply your token via `DUCKDNS_TOKEN` in PowerShell (never save tokens in JSON config files) and run with `--apply`:

   ```powershell
   $env:DUCKDNS_TOKEN = Read-Host 'DuckDNS token'
   python ddns_updater.py --apply
   Remove-Item Env:DUCKDNS_TOKEN
   ```

4. Verify the published `AAAA` record:

   ```powershell
   Resolve-DnsName your-test-subdomain.duckdns.org -Type AAAA
   ```

> **DuckDNS IPv4 (`A` record) note:** `ddns_updater.py` sends `ipv6=` and omits `ip=`. Per the DuckDNS API specification, omitting `ip=` causes DuckDNS to auto-detect your updater host's outbound IPv4 address and update the subdomain's `A` record alongside `AAAA`. Use a dedicated subdomain for IPv6-only targets if you do not want an existing `A` record modified.

## Available Commands

| Command | Description |
| :--- | :--- |
| `python ddns_updater.py` | Run one discovery and verification cycle in **dry-run** mode |
| `python ddns_updater.py --apply` | Run one cycle and update DuckDNS for `"publish": true` devices |
| `python ddns_updater.py --apply --verify-dns` | Update DuckDNS and verify `AAAA` resolution afterward |
| `python ddns_updater.py --watch` | Continuously monitor in dry-run mode until `Ctrl+C` |
| `python ddns_updater.py --watch --apply` | Continuously monitor and update DuckDNS when addresses change |
| `python ddns_updater.py --config path\to\file.json` | Use a specific configuration file |
| `python ddns_updater.py --version` | Print the updater version |

## Expected Terminal Output

With the default `config.example.json` (where `"publish": false` on both devices), running `python ddns_updater.py` produces:

```text
Adaptive DDNS Updater 0.1.2 | DRY RUN (no DNS writes)
[21:15:04] Prefix: 2001:db8:abcd:1::/64
  Cached link-local neighbors (not a complete inventory):
    020000000001  fe80::ff:fe00:1  Reachable
  lab-host-01: 2001:db8:abcd:1:0:ff:fe00:1 | VERIFIED (local NDP)
    DNS publishing disabled for this device
  nvr-lab-01: 2001:db8:abcd:1:0:ff:fe00:2 | VERIFIED (local NDP)
    DNS publishing disabled for this device
```

Once you set `"publish": true` on `nvr-lab-01` (with `"duckdns_domain": "your-test-subdomain"`), a dry run prints:

```text
  nvr-lab-01: 2001:db8:abcd:1:0:ff:fe00:2 | VERIFIED (local NDP)
    DRY RUN: would update your-test-subdomain.duckdns.org
```

## Firewall & Reachability Limitations

- **Local verification ≠ external reachability:** `VERIFIED (local NDP)` only confirms that the device responded on your local LAN with a matching MAC address. It does **not** test whether the device is reachable from the internet.
- **Router IPv6 firewall:** Updating a DNS `AAAA` record does **not** open ports on your router. Most home routers block unsolicited inbound IPv6 traffic by default; external access requires a manually configured router firewall exception (automatic firewall synchronization is planned for a future release).
- **EUI-64 & Windows-only (`v0.1.1`):** Universal automatic device discovery is not implemented. Devices using randomized/privacy IPv6 addresses (RFC 8981) cannot be reconstructed from MAC addresses alone.

## Troubleshooting

- **`Expected home router not detected`**: `expected_gateway` does not match the active `::/0` route. Check `Get-NetRoute -AddressFamily IPv6` or disconnect from VPN/hotspot.
- **`NOT VERIFIED; skipped`**: The device may be powered off, using randomized/privacy IPv6 addresses instead of EUI-64, or slow to respond to NDP.
- **`DuckDNS response: KO`**: Check that `DUCKDNS_TOKEN` is set without extra whitespace and matches the account owning `duckdns_domain`.

See [docs/TROUBLESHOOTING.md](docs/TROUBLESHOOTING.md) for more details.

## Documentation

| Document | Purpose |
| :--- | :--- |
| [docs/GETTING_STARTED.md](docs/GETTING_STARTED.md) | Step-by-step beginner setup guide |
| [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) | System design and data flow |
| [docs/CONFIGURATION.md](docs/CONFIGURATION.md) | Reference for every configuration parameter |
| [docs/EXPERIMENTAL_RESULTS.md](docs/EXPERIMENTAL_RESULTS.md) | Validated lab results and observed limitations |
| [docs/ENGINEERING_PROBLEMS.md](docs/ENGINEERING_PROBLEMS.md) | Known engineering challenges and their status |
| [docs/DECISION_LOG.md](docs/DECISION_LOG.md) | Key architectural decisions and trade-offs |
| [docs/TROUBLESHOOTING.md](docs/TROUBLESHOOTING.md) | Common errors and fixes |

## Contributing, Security & License

- **Contributing:** See [CONTRIBUTING.md](CONTRIBUTING.md).
- **Security Policy:** See [SECURITY.md](SECURITY.md).
- **Previous Standalone Project:** Built on lessons from [ipv6-ddns-updater](https://github.com/prashanthyadavv/ipv6-ddns-updater).
- **License:** Not yet selected by the repository maintainer (MIT recommended; see [ROADMAP.md](ROADMAP.md)).
