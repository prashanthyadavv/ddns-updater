# Configuration Reference

Adaptive DDNS Updater reads a JSON configuration file (`config.local.json` if present, otherwise `config.json`, or a custom path via `--config`). Start from [`config.example.json`](../config.example.json).

## Top-Level Parameters

| Key | Type | Required | Description |
| :--- | :--- | :--- | :--- |
| `interface` | `string` | Yes | Exact Windows network adapter name (e.g., `"Wi-Fi"` or `"Ethernet"`). Must be non-empty and `Up`. |
| `expected_gateway` | `string` | Yes | Link-local IPv6 address (`fe80::/10`) of your expected home router. Used to prevent updates on untrusted networks. |
| `interval_seconds` | `integer` | Yes | Polling interval in seconds when `--watch` is enabled. Must be an integer `>= 30` (booleans are rejected). |
| `devices` | `array` | Yes | Non-empty list of registered device objects. |

## Device Entry Parameters

Each object inside `"devices"` supports:

| Key | Type | Required | Default | Description |
| :--- | :--- | :--- | :--- | :--- |
| `name` | `string` | Yes | — | Unique, non-empty human-readable label for the device (e.g., `"nvr-lab-01"`). |
| `mac` | `string` | Yes | — | Device unicast MAC address (`02-00-00-00-00-01`, `02:00:00:00:00:01`, or `020000000001`). Zero and multicast MACs are rejected. |
| `duckdns_domain` | `string` | No | `""` | DuckDNS subdomain (either `"my-host"` or `"my-host.duckdns.org"`—the suffix is stripped automatically). Must be unique across devices. |
| `publish` | `boolean` | No | `false` | Set to `true` to allow DNS updates for this device when `--apply` is passed. Requires a non-empty `duckdns_domain`. |

## Environment Variables

| Variable | Required When | Description |
| :--- | :--- | :--- |
| `DUCKDNS_TOKEN` | `--apply` is used | Your DuckDNS account API token. Read from the process environment; never stored in JSON config files or printed in logs. |

See [`.env.example`](../.env.example) for an example.
