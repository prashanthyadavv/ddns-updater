# Changelog

All notable changes to **Adaptive DDNS Updater** (`ddns-updater`) will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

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
