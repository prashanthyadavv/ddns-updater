# Getting Started

This guide walks a beginner through setting up **Adaptive DDNS Updater** on Windows 10 or Windows 11 from scratch.

## 1. Check Prerequisites

Open PowerShell and confirm Python 3.11+ (recommended) is installed:

```powershell
python --version
```

Confirm your machine has an active IPv6 default route:

```powershell
Get-NetRoute -AddressFamily IPv6 -DestinationPrefix "::/0" | Select-Object InterfaceAlias, NextHop
```

Note two values from that output:
- **`InterfaceAlias`** (for example, `Wi-Fi` or `Ethernet`).
- **`NextHop`** (your router's link-local IPv6 address, starting with `fe80::`).

## 2. Clone and Prepare Configuration

```powershell
git clone https://github.com/prashanthyadavv/ddns-updater.git
cd ddns-updater
Copy-Item config.example.json config.local.json
```

`config.local.json` is listed in `.gitignore`, so your personal MAC addresses and gateway will never be tracked by Git.

## 3. Find Device MAC Addresses

To register a device (such as an NVR, printer, or home server), find its hardware MAC address from your router's client list or from Windows' neighbor cache:

```powershell
Get-NetNeighbor -AddressFamily IPv6 | Where-Object { $_.State -ne 'Unreachable' } | Select-Object IPAddress, LinkLayerAddress, State
```

Edit `config.local.json` with your `interface`, `expected_gateway`, and `devices`. Keep `"publish": false` on all devices while testing.

## 4. Run Your First Dry Run

```powershell
python ddns_updater.py
```

A dry run inspects your adapter, computes EUI-64 candidate addresses, probes the local LAN, and prints whether each device is `VERIFIED (local NDP)`. **No DNS requests are sent.**

## 5. Enable DuckDNS Updates (Optional)

1. Create a test subdomain at [duckdns.org](https://www.duckdns.org/).
2. Set `"duckdns_domain"` and `"publish": true` for **one** test device in `config.local.json`.
3. Supply your token via an environment variable in PowerShell and run with `--apply`:

```powershell
$env:DUCKDNS_TOKEN = Read-Host 'DuckDNS token'
python ddns_updater.py --apply
Remove-Item Env:DUCKDNS_TOKEN
```

4. Verify the record:

```powershell
Resolve-DnsName your-test-subdomain.duckdns.org -Type AAAA
```

## Next Steps

- Review [docs/CONFIGURATION.md](CONFIGURATION.md) for all configuration options.
- Review [SECURITY.md](../SECURITY.md) before exposing any service remotely.
- If a device shows `NOT VERIFIED; skipped`, check [docs/TROUBLESHOOTING.md](TROUBLESHOOTING.md).
