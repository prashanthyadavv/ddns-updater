# Contributing to Adaptive DDNS Updater

Thank you for considering contributing to **Adaptive DDNS Updater** (`ddns-updater`)! Bug reports, documentation improvements, tests, and platform adapters are all welcome.

## Development Philosophy

- **Minimal resources & zero unnecessary dependencies:** Core Python code should stick to the Python standard library (Python 3.11+ recommended, tested in CI on 3.11–3.13).
- **Safety first:** Never auto-publish newly discovered devices or bypass gateway/NDP verification checks.
- **Manage connectivity, not traffic:** Keep focus on discovery, verification, DNS updates, and eventually authorized firewall rules—without proxying application traffic unnecessarily.

## Local Setup & Testing

1. Fork and clone the repository:

   ```powershell
   git clone https://github.com/<your-username>/ddns-updater.git
   cd ddns-updater
   ```

2. Run the offline unit test suite (no real network devices or DuckDNS tokens required):

   ```powershell
   python -m unittest discover -s tests -v
   ```

3. Check syntax and linting (if `ruff` is installed):

   ```powershell
   python -m compileall -q ddns_updater.py tests
   ruff check ddns_updater.py tests
   ```

## Privacy & Security Rules for Contributors

Before committing or opening a pull request, verify that you have **not** included:

- Real MAC addresses from your home or office network.
- Real public IPv6 prefixes or ISP-assigned addresses.
- Real DuckDNS subdomains or API tokens.
- Local configuration files (`config.json`, `config.local.json`, `.env`).

Use RFC 3849 documentation IPv6 prefixes (`2001:db8::/32`) and locally administered fictional MAC addresses (`02-00-00-00-00-01`) in all tests and examples.

## Pull Request Process

1. Create a feature branch from `main` (e.g., `git checkout -b fix/ndp-retry-message`).
2. Keep changes focused and add or update unit tests for any code changes.
3. Ensure all offline tests pass (`python -m unittest discover -s tests -v`).
4. Use clear, conventional commit messages (e.g., `feat:`, `fix:`, `docs:`, `test:`, `refactor:`).
