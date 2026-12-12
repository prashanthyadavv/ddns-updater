# Experimental Results

This document records **only** functionality that has been experimentally tested and observed in a real Windows home-LAN environment during `v0.1.0` / `v0.1.1` development.

## Validated Capabilities

1. **Automatic IPv6 Prefix Detection (Windows):**
   - Successfully queried `Get-NetAdapter`, `Get-NetIPAddress`, `Get-NetRoute`, and `Get-NetNeighbor` via PowerShell `NetTCPIP`.
   - Correctly identified the single preferred on-link global `/64` prefix and verified the router's link-local `::/0` gateway.
2. **IPv6 Neighbor-Table Discovery & MAC Verification:**
   - Successfully inspected cached link-local neighbors and verified MAC-to-IPv6 bindings against the Windows NDP table.
3. **Modified EUI-64 Reconstruction & NDP Retry Mechanism:**
   - Reconstructed EUI-64 global IPv6 addresses from registered MACs and verified `Reachable` NDP state using ICMPv6 probing with the 3-attempt retry loop.
4. **Multi-Device Verification (6 Registered Devices):**
   - Successfully verified **six** registered LAN devices, including a **network video recorder (NVR)**, in local NDP checks.
5. **DuckDNS Update:**
   - Successfully updated a DuckDNS `AAAA` record using the explicit `ipv6=` parameter after resolving an API token configuration error (`DUCKDNS_TOKEN` environment variable).
6. **Controlled External IPv6 Connectivity:**
   - Verified external IPv6 reachability to a target device through a **manually configured** router firewall exception.

## Observed Limitations & Untested Scenarios

- **Automatic firewall synchronization** is **not** implemented; the external connectivity test relied on a manual router rule.
- **Universal device discovery** (especially for devices using randomized/privacy IPv6 addresses instead of EUI-64) is **not** implemented.
- **ESP32 firmware**, **Linux/OpenWrt backends**, **ONVIF/ISAPI integrations**, and **IPv6-to-IPv4 proxying** are **not** implemented or tested.
- **Live ISP prefix-change recovery** during long-running `--watch` sessions and **multi-prefix LANs** require further live testing.
