# Changelog

All notable changes to **Adaptive DDNS Updater** (`ddns-updater`) will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [0.1.1] — 2026-12-12

### Added
- Clean repository structure (`ddns_updater.py`, `tests/test_ddns_updater.py`, `docs/`, `.github/workflows/tests.yml`).
- `--version` CLI flag and `resolve_default_config()` preferring `config.local.json` over `config.json`.
- Sanitized `config.example.json` and `.env.example` using RFC 3849 / RFC 7042 documentation addresses (clarifying that `.env` files are not auto-loaded).
- Pre-write revalidation of interface, gateway, and IPv6 prefix immediately before sending DuckDNS updates.
- Bounded exponential backoff (`30s` up to `900s`) for transient network errors and HTTP `429` rate limits in `--watch` mode, plus distinct handling of DuckDNS authentication/domain errors (`KO`, HTTP `401`/`403`).
- Optional `--verify-dns` flag to resolve `AAAA` records after a successful DuckDNS update.
- Route-priority metric check (`RouteMetric` + `InterfaceMetric`) in `select_prefix()` and stricter globally routable IPv6 validation (`is_routable_global_ipv6()`).
- Expanded offline unit test suite (30 tests) covering MAC normalization, EUI-64 reconstruction, prefix selection, config validation, NDP retry behavior, pre-write revalidation, backoff, exit codes, and mocked DuckDNS responses.

### Changed
- Replaced `requests` with Python standard library `urllib.request.urlopen` so the updater has zero third-party runtime dependencies.
- `run_cycle()` now returns `bool` and `main()` exits with code `1` when requested DNS updates fail in single-shot mode.

### Security
- Redacted raw `URLError.reason` exception text, unvalidated HTTP response bodies, and request URLs from DuckDNS client output so tokens cannot leak via error paths.

### Fixed
- Fixed `test_explicit_ipv6` mock target mismatch and avoided mutating `os.name` globally in tests so `pathlib` works on Linux CI runners.
