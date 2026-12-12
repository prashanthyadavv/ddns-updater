# Changelog

All notable changes to **Adaptive DDNS Updater** (`ddns-updater`) will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [0.1.2] — 2026-12-12

### Added
- Pre-write revalidation of interface, gateway, and IPv6 prefix immediately before sending DuckDNS updates.
- Bounded exponential backoff (`30s` up to `900s`) for transient network errors and HTTP `429` rate limits in `--watch` mode.
- Distinct handling of DuckDNS authentication/domain errors (`KO`, HTTP `401`/`403`), stopping `--watch` with exit code `1` instead of retrying invalid credentials indefinitely.
- Optional `--verify-dns` flag to resolve `AAAA` records after a successful DuckDNS update.
- Route-priority metric check (`RouteMetric` + `InterfaceMetric`) in `select_prefix()`.
- Stricter globally routable IPv6 validation (`is_routable_global_ipv6()`), rejecting Teredo, 6to4, special-purpose, and documentation prefixes in production while allowing documentation fixtures in offline tests.
- Regression tests covering exit codes, secret redaction, pre-write prefix changes, backoff, auth classification, route priority, DNS verification, and IPv6 filtering.

### Changed
- `run_cycle()` now returns `bool` and `main()` exits with code `1` when requested DNS updates fail in single-shot mode.
- Updated `.env.example` to clarify that `DUCKDNS_TOKEN` is read from process environment variables and `.env` files are not auto-loaded.

### Security
- Redacted raw `URLError.reason` exception text and unvalidated HTTP response bodies from DuckDNS client output so tokens or URLs cannot leak via error paths.

## [0.1.1] — 2026-12-12

### Added
- Clean repository structure (`ddns_updater.py`, `tests/test_ddns_updater.py`, `docs/`, `.github/workflows/tests.yml`).
- `--version` CLI flag and `resolve_default_config()` preferring `config.local.json` over `config.json`.
- Sanitized `config.example.json` and `.env.example` using RFC 3849 / RFC 7042 documentation addresses.
- Expanded offline unit test suite covering MAC normalization, EUI-64 reconstruction, prefix selection, config validation, NDP retry behavior, and mocked DuckDNS responses.

### Changed
- Replaced `requests` with Python standard library `urllib.request.urlopen` so the updater has zero third-party runtime dependencies.
- Hardened DuckDNS error handling so API tokens and full request URLs are never printed to stdout/stderr.

### Fixed
- Fixed `test_explicit_ipv6` mock target mismatch where `urlopen` was previously patched while `requests.get` was called.
