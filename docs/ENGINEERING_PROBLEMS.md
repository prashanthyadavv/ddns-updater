# Engineering Problems & Status

This document tracks real engineering challenges encountered during development and their current status.

| Problem | Status | Summary |
| :--- | :--- | :--- |
| **Stale Windows NDP entries** | Mitigated (`v0.1.1`) | Windows `Get-NetNeighbor` may leave entries in `Stale` or `Delay` right after a probe. The updater retries unverified targets up to 3 times with a 3-second wait and never accepts `Stale` as proof. |
| **Multiple or deprecated `/64` prefixes** | Safe-aborted (`v0.1.1`) | During ISP prefix transitions, an interface can temporarily hold both a `Deprecated` and a `Preferred` prefix, or multiple `Preferred` prefixes. The updater filters for `Preferred` + on-link and aborts if `len(choices) != 1`. |
| **Accidental hotspot / VPN updates** | Mitigated (`v0.1.1`) | Running a DDNS updater on a laptop that joins a mobile hotspot could publish wrong addresses. The updater verifies `expected_gateway` in `::/0` before every cycle. |
| **Randomized / Privacy IPv6 addresses** | Open (`v0.2.0`) | Devices using RFC 8981 privacy extensions do not use EUI-64, so MAC-only reconstruction cannot predict their global address. |
| **ICMPv6 echo blocked by device firewalls** | Handled (`v0.1.1`) | A device may drop ICMPv6 echo (`ping`) packets while still answering NDP Neighbor Solicitation. The updater ignores `ping.exe` exit codes and checks the NDP `Reachable` state instead. |
| **Router firewall synchronization** | Planned (`v0.4.0`) | Updating DNS alone does not allow inbound connections if the router's IPv6 firewall blocks traffic to the new prefix. Currently requires a manual router rule. |
| **Third-party dependency fragility** | Resolved (`v0.1.1`) | Replaced `requests` with stdlib `urllib.request.urlopen` to keep installation zero-dependency. |
| **Token exposure in error messages** | Resolved (`v0.1.2`) | `HTTPError`, `URLError.reason`, and unvalidated HTTP bodies are never printed verbatim; `update_duckdns_status()` logs only status codes or exception class names. |
| **Prefix change before DNS write** | Mitigated (`v0.1.2`) | `run_cycle()` revalidates interface, gateway, and prefix immediately before each DuckDNS write. |
| **Silent DNS failure exit codes & retries** | Resolved (`v0.1.2`) | Single-shot runs exit `1` on failed DNS writes; `--watch` uses bounded exponential backoff for transient errors and exits on auth failures. |
