# Troubleshooting Guide

## `Expected home router not detected; no DNS changes made`

- **Cause:** The `expected_gateway` in your config does not match the active IPv6 default route (`::/0`) on the selected adapter.
- **Fix:**
  1. Confirm you are connected to your home network (not a mobile hotspot or VPN).
  2. Run `Get-NetRoute -AddressFamily IPv6 -DestinationPrefix "::/0" | Select-Object InterfaceAlias, NextHop` in PowerShell.
  3. Update `expected_gateway` (without any `%zone` suffix) and `interface` in `config.local.json`.

## `Expected exactly one preferred on-link global /64; found 0`

- **Cause:** Your adapter does not currently have a global unicast (`2000::/3`) `/64` address in `Preferred` state.
- **Fix:** Check that IPv6 is enabled on your router and Windows adapter (`Get-NetIPAddress -AddressFamily IPv6`).

## `Expected exactly one preferred on-link global /64; found 2`

- **Cause:** Your network has multiple active global `/64` prefixes (for example, during an ISP renumbering event or multi-homed setup).
- **Fix:** The updater intentionally aborts rather than guessing. Wait for the old prefix to transition to `Deprecated`, or disconnect the secondary IPv6 uplink.

## `Device: <addr> | NOT VERIFIED; skipped`

- **Possible Causes:**
  1. The device is powered off or disconnected from the LAN.
  2. The device uses **randomized / privacy IPv6 addresses** instead of Modified EUI-64.
  3. The device's MAC address in `config.local.json` has a typo.
- **Fix:** Check `Get-NetNeighbor -AddressFamily IPv6` to see what IPv6 address the device is actually using on the LAN.

## `DuckDNS response: KO`

- **Cause:** DuckDNS rejected the request. Usually this means `DUCKDNS_TOKEN` is incorrect, has trailing spaces, or does not own the configured `duckdns_domain`.
- **Fix:** Re-copy your token from `duckdns.org` and verify `duckdns_domain` matches your subdomain.

## `Set DUCKDNS_TOKEN in the current environment first`

- **Cause:** You ran `--apply` without setting `DUCKDNS_TOKEN` in the current PowerShell session.
- **Fix:**
  ```powershell
  $env:DUCKDNS_TOKEN = Read-Host 'DuckDNS token'
  python ddns_updater.py --apply
  ```
