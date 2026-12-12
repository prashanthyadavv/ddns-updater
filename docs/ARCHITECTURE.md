# System Architecture

Adaptive DDNS Updater (`ddns_updater.py`) is structured as a single, zero-dependency Python module with clear logical boundaries between **network discovery**, **configuration validation**, **cycle orchestration**, and **DDNS updates**.

## Data Flow

```mermaid
sequenceDiagram
    participant CLI as main()
    participant CFG as load_config()
    participant RUN as run_cycle()
    participant NET as PowerShell NetTCPIP
    participant DNS as update_duckdns()

    CLI->>CFG: load_config(path)
    CFG-->>CLI: validated config
    loop Every interval_seconds (if --watch)
        CLI->>RUN: run_cycle(config, apply, token, cache)
        RUN->>NET: get_interface_snapshot(interface)
        NET-->>RUN: addresses, routes, neighbors
        RUN->>NET: select_prefix(snapshot, expected_gateway)
        RUN->>RUN: eui64_address(prefix, mac)
        loop Up to 3 attempts
            RUN->>NET: probe_neighbor(address)
            RUN->>NET: get_interface_snapshot(interface)
            RUN->>RUN: is_neighbor_verified(snapshot, addr, mac)
        end
        alt Verified & publish=true & --apply
            RUN->>DNS: update_duckdns(domain, address, token)
            DNS-->>RUN: OK / False
        end
    end
```

## Safety Gates

1. **Gateway & Route-Priority Gate:** Aborts the cycle if `expected_gateway` is not an active, highest-priority default route (`::/0`).
2. **Prefix Uniqueness & Routability Gate:** Filters for globally routable unicast `/64` prefixes (excluding special-purpose ranges) and aborts if zero or multiple preferred on-link prefixes exist.
3. **NDP Freshness Gate:** Retries up to 3 times (`NDP_RETRY_ATTEMPTS = 3`) with a 3-second wait (`NDP_RETRY_DELAY_SECONDS = 3`) and requires `State == "Reachable"` with a matching MAC address.
4. **Mid-Cycle & Pre-Write Stability Gates:** Re-checks the prefix after probing and again immediately before each DuckDNS write; if the prefix or gateway changed, aborts without writing stale DNS records.
5. **Opt-In Write Gate:** Requires both `"publish": true` per device and `--apply` on the CLI.
6. **Hourly Reconciliation & Backoff:** Stores `(address, monotonic_timestamp)` per subdomain in memory (skipping unchanged requests within 3,600s) and applies bounded exponential backoff (`30s`–`900s`) for transient failures while stopping on authentication errors.

## Related Documents

- [docs/DECISION_LOG.md](DECISION_LOG.md) — Why the updater uses stdlib `urllib`, PowerShell `NetTCPIP`, and opt-in publishing.
- [docs/CONFIGURATION.md](CONFIGURATION.md) — Every configuration parameter and environment variable.
