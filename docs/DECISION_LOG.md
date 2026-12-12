# Architectural Decision Log

## 1. Manage Connectivity, Not Application Traffic

- **Decision:** Update DNS records (and eventually manage authorized firewall rules), rather than acting as a reverse proxy or VPN relay by default.
- **Reasoning:** Proxying video streams or IoT telemetry adds latency, bandwidth bottlenecks, and security liability. Direct end-to-end IPv6 connectivity is faster and simpler.

## 2. Python Standard Library Only (`urllib` over `requests`)

- **Decision:** Use `urllib.request.urlopen` and `ssl.create_default_context()` instead of third-party HTTP libraries (`requests`, `httpx`).
- **Reasoning:** Beginners can clone and run `ddns_updater.py` with Python 3.11+ without creating virtual environments or installing external packages. It also eliminates third-party supply-chain surface.

## 3. Dry-Run by Default (`--apply` Required for DNS Writes)

- **Decision:** Running `python ddns_updater.py` never writes to DNS unless `--apply` is explicitly passed AND `"publish": true` is set per device.
- **Reasoning:** Prevents accidental DNS mutations during initial setup, testing, or device discovery.

## 4. Expected Link-Local Gateway Check

- **Decision:** Require `expected_gateway` (a link-local `fe80::` address) to be present in `::/0` before any prefix selection.
- **Reasoning:** If the updater runs on a portable Windows machine that connects to a different Wi-Fi network or mobile hotspot, it will safely skip the cycle instead of failing unpredictably.

## 5. Require Fresh `Reachable` NDP State

- **Decision:** Only accept `State == "Reachable"` with a matching MAC address in the neighbor table.
- **Reasoning:** Cached `Stale` entries can linger long after a device is powered off or unplugged. Probing + checking `Reachable` confirms live layer-2/layer-3 presence on the LAN.

## 6. Abort on Multiple Preferred Global `/64` Prefixes

- **Decision:** If `select_prefix()` finds `0` or `>1` preferred on-link global `/64` prefixes, it aborts the cycle.
- **Reasoning:** Guessing between multiple prefixes risks publishing unreachable addresses. Explicit failure is safer than silent misconfiguration.
