"""Adaptive DDNS Updater (v0.1.2): Lightweight Windows LAN IPv6 DDNS prototype.

One updater. Multiple devices. Minimal resources.
Requires Python 3.11+ recommended (3.9+ compatible) and Windows PowerShell
NetTCPIP (zero third-party runtime packages).
"""

from __future__ import annotations

import argparse
import ipaddress
import json
import os
import re
import socket
import ssl
import subprocess
import sys
import time
from pathlib import Path
from typing import Any
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import urlopen

__version__ = "0.1.2"

GLOBAL_UNICAST_RANGE = ipaddress.IPv6Network("2000::/3")
DOCUMENTATION_PREFIX = ipaddress.IPv6Network("2001:db8::/32")
DUCKDNS_UPDATE_URL = "https://www.duckdns.org/update"
RECONCILE_INTERVAL_SECONDS = 3600
NDP_RETRY_ATTEMPTS = 3
NDP_RETRY_DELAY_SECONDS = 3
BASE_BACKOFF_SECONDS = 30
MAX_BACKOFF_SECONDS = 900

_SUBDOMAIN_RE = re.compile(r"^[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?$")
_CACHED_NEIGHBOR_STATES = ("Reachable", "Stale", "Delay", "Probe", "Permanent")

_WINDOWS_SNAPSHOT_SCRIPT = r"""
$ErrorActionPreference = 'Stop'
$adapter = Get-NetAdapter -Name $env:DDNS_INTERFACE -ErrorAction Stop
if (@($adapter).Count -ne 1 -or $adapter.Status -ne 'Up') {
    throw 'Selected interface unavailable'
}
$ifIndex = $adapter.ifIndex
[Console]::OutputEncoding = [System.Text.Encoding]::UTF8
$addresses = @(
    Get-NetIPAddress -InterfaceIndex $ifIndex -AddressFamily IPv6 |
    Select-Object IPAddress, PrefixLength, @{n='State';e={$_.AddressState.ToString()}}
)
$routes = @(
    Get-NetRoute -InterfaceIndex $ifIndex -AddressFamily IPv6 |
    Select-Object DestinationPrefix, NextHop, RouteMetric, InterfaceMetric
)
$neighbors = @(
    Get-NetNeighbor -InterfaceIndex $ifIndex -AddressFamily IPv6 |
    Select-Object IPAddress, LinkLayerAddress, @{n='State';e={$_.State.ToString()}}
)
@{addresses=$addresses; routes=$routes; neighbors=$neighbors} | ConvertTo-Json -Depth 5 -Compress
"""


def normalize_mac(value: str) -> str:
    """Normalize a unicast MAC address to 12 uppercase hex characters.

    Raises:
        ValueError: If the value is not a valid non-zero unicast MAC address.
    """
    cleaned = str(value).replace("-", "").replace(":", "").strip().upper()
    if (
        not re.fullmatch(r"[0-9A-F]{12}", cleaned)
        or int(cleaned, 16) == 0
        or (int(cleaned[:2], 16) & 1)
    ):
        raise ValueError("Invalid unicast MAC address")
    return cleaned


def parse_ipv6(value: str) -> ipaddress.IPv6Address:
    """Parse an IPv6 address string, stripping any zone ID (e.g. ``%12``)."""
    return ipaddress.IPv6Address(str(value).split("%", maxsplit=1)[0].strip())


def is_routable_global_ipv6(
    addr: ipaddress.IPv6Address,
    *,
    allow_documentation: bool = False,
) -> bool:
    """Return True if ``addr`` is a globally routable IPv6 unicast address.

    Excludes link-local, loopback, multicast, unspecified, IPv4-mapped,
    6to4, Teredo, and special-purpose ranges. Documentation addresses
    (``2001:db8::/32``) are rejected unless ``allow_documentation=True`` for
    offline test fixtures.
    """
    if addr not in GLOBAL_UNICAST_RANGE:
        return False
    if (
        addr.is_multicast
        or addr.is_link_local
        or addr.is_loopback
        or addr.is_unspecified
        or addr.is_site_local
        or addr.ipv4_mapped is not None
        or addr.sixtofour is not None
        or addr.teredo is not None
    ):
        return False
    if addr in DOCUMENTATION_PREFIX:
        return allow_documentation
    return addr.is_global


def eui64_address(
    prefix: ipaddress.IPv6Network, hardware_mac: str
) -> ipaddress.IPv6Address:
    """Reconstruct a Modified EUI-64 IPv6 address from a /64 prefix and MAC."""
    raw = bytes.fromhex(normalize_mac(hardware_mac))
    interface_id = bytes([raw[0] ^ 0x02]) + raw[1:3] + b"\xff\xfe" + raw[3:]
    return ipaddress.IPv6Address(
        int(prefix.network_address) | int.from_bytes(interface_id, "big")
    )


def get_interface_snapshot(interface: str) -> dict[str, Any]:
    """Capture IPv6 addresses, routes, and neighbor table for a Windows adapter."""
    env = dict(os.environ, DDNS_INTERFACE=interface)
    result = subprocess.run(
        [
            "powershell.exe",
            "-NoProfile",
            "-NonInteractive",
            "-Command",
            _WINDOWS_SNAPSHOT_SCRIPT,
        ],
        env=env,
        capture_output=True,
        timeout=25,
        encoding="utf-8",
        errors="replace",
        check=False,
    )
    if result.returncode != 0:
        raise RuntimeError(
            "Could not read selected Windows interface; check adapter status and PowerShell"
        )
    return json.loads(result.stdout.lstrip("\ufeff"))


def _route_priority_metric(route: dict[str, Any]) -> int:
    """Compute effective route metric when metric fields are present."""
    route_metric = route.get("RouteMetric")
    iface_metric = route.get("InterfaceMetric")
    total = 0
    if isinstance(route_metric, int) and not isinstance(route_metric, bool):
        total += route_metric
    if isinstance(iface_metric, int) and not isinstance(iface_metric, bool):
        total += iface_metric
    return total


def select_prefix(
    snapshot: dict[str, Any],
    expected_gateway: str,
    *,
    allow_documentation: bool = False,
) -> ipaddress.IPv6Network:
    """Select the single preferred on-link global /64 IPv6 prefix.

    Verifies that ``expected_gateway`` is an active, highest-priority default
    route (``::/0``). This is an accidental-network safeguard, not cryptographic
    router authentication.
    """
    expected_gw_addr = parse_ipv6(expected_gateway)
    if not expected_gw_addr.is_link_local:
        raise RuntimeError("expected_gateway must be a link-local address")

    default_routes = [
        (parse_ipv6(route["NextHop"]), _route_priority_metric(route))
        for route in snapshot["routes"]
        if route["DestinationPrefix"] == "::/0"
    ]
    matching_metrics = [
        metric for gw, metric in default_routes if gw == expected_gw_addr
    ]
    if not matching_metrics:
        raise RuntimeError(
            "Expected home router not detected; no DNS changes made"
        )

    best_overall_metric = min(metric for _, metric in default_routes)
    if min(matching_metrics) > best_overall_metric:
        raise RuntimeError(
            "Expected home router is not the highest-priority IPv6 gateway; "
            "no DNS changes made"
        )

    onlink_prefixes = {
        ipaddress.IPv6Network(route["DestinationPrefix"], strict=False)
        for route in snapshot["routes"]
        if route["NextHop"] == "::"
    }

    choices: set[ipaddress.IPv6Network] = set()
    for entry in snapshot["addresses"]:
        addr = parse_ipv6(entry["IPAddress"])
        if (
            is_routable_global_ipv6(
                addr, allow_documentation=allow_documentation
            )
            and entry["PrefixLength"] == 64
            and entry["State"] == "Preferred"
        ):
            prefix = ipaddress.IPv6Network((addr, 64), strict=False)
            if prefix in onlink_prefixes:
                choices.add(prefix)

    if len(choices) != 1:
        raise RuntimeError(
            f"Expected exactly one preferred on-link global /64; "
            f"found {len(choices)}. Skipping updates."
        )
    return next(iter(choices))


def is_neighbor_verified(
    snapshot: dict[str, Any],
    address: ipaddress.IPv6Address,
    hardware_mac: str,
) -> bool:
    """Return True if ``address`` is ``Reachable`` in NDP with matching MAC."""
    expected_mac = normalize_mac(hardware_mac)
    for neighbor in snapshot["neighbors"]:
        try:
            if (
                parse_ipv6(neighbor["IPAddress"]) == address
                and normalize_mac(neighbor["LinkLayerAddress"]) == expected_mac
                and neighbor["State"] == "Reachable"
            ):
                return True
        except (ValueError, TypeError, KeyError):
            continue
    return False


def list_link_local_neighbors(
    snapshot: dict[str, Any],
) -> list[tuple[str, str, str]]:
    """Return cached link-local neighbor entries as ``(mac, ip, state)`` tuples."""
    entries: list[tuple[str, str, str]] = []
    for neighbor in snapshot["neighbors"]:
        try:
            addr = parse_ipv6(neighbor["IPAddress"])
            if (
                addr.is_link_local
                and neighbor["State"] in _CACHED_NEIGHBOR_STATES
            ):
                entries.append(
                    (
                        normalize_mac(neighbor["LinkLayerAddress"]),
                        str(neighbor["IPAddress"]),
                        str(neighbor["State"]),
                    )
                )
        except (ValueError, TypeError, KeyError):
            continue
    return entries


def probe_neighbor(address: ipaddress.IPv6Address) -> None:
    """Trigger NDP resolution by sending a single ICMPv6 echo request.

    ICMP echo replies may be blocked by a device's firewall; a fresh
    ``Reachable`` entry in the OS NDP neighbor table is the acceptance criterion.
    """
    try:
        subprocess.run(
            ["ping.exe", "-6", "-n", "1", "-w", "1000", str(address)],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            timeout=4,
            check=False,
        )
    except subprocess.TimeoutExpired:
        pass


def update_duckdns_status(
    domain: str,
    address: ipaddress.IPv6Address,
    token: str,
    timeout: int = 10,
) -> str:
    """Update a DuckDNS AAAA record and return a status classification.

    Returns one of ``"ok"``, ``"auth_error"``, ``"rate_limited"``, or
    ``"transient_error"``. Never logs or prints the API token, request URL,
    raw exception details, or unvalidated response bodies.
    """
    query = urlencode(
        {
            "domains": domain.strip(),
            "token": token.strip(),
            "ipv6": str(address),
        }
    )
    url = f"{DUCKDNS_UPDATE_URL}?{query}"
    context = ssl.create_default_context()

    try:
        with urlopen(url, timeout=timeout, context=context) as response:
            status = getattr(response, "status", 200)
            body = response.read().decode("utf-8", errors="replace").strip()
            print(f"    HTTP status: {status}")
            if body == "OK":
                print("    DuckDNS response: OK")
                return "ok"
            if body == "KO":
                print("    DuckDNS response: KO (check token or domain)")
                return "auth_error"
            print("    DuckDNS returned an unexpected response")
            return "transient_error"
    except HTTPError as exc:
        print(f"    HTTP error: {exc.code}")
        if exc.code in (401, 403):
            return "auth_error"
        if exc.code == 429:
            return "rate_limited"
        return "transient_error"
    except TimeoutError:
        print("    DuckDNS connection timed out")
        return "transient_error"
    except URLError as exc:
        if isinstance(exc.reason, TimeoutError):
            print("    DuckDNS connection timed out")
        else:
            reason_type = type(exc.reason).__name__
            print(f"    DuckDNS connection failed ({reason_type})")
        return "transient_error"
    except OSError as exc:
        print(f"    DuckDNS connection failed ({type(exc).__name__})")
        return "transient_error"


def update_duckdns(
    domain: str,
    address: ipaddress.IPv6Address,
    token: str,
    timeout: int = 10,
) -> bool:
    """Update a DuckDNS AAAA record and return ``True`` on ``OK``."""
    return (
        update_duckdns_status(domain, address, token, timeout=timeout) == "ok"
    )


def verify_dns_aaaa(
    domain: str, expected_address: ipaddress.IPv6Address
) -> bool:
    """Resolve ``<domain>.duckdns.org`` AAAA records and check for a match."""
    fqdn = f"{domain}.duckdns.org"
    try:
        results = socket.getaddrinfo(fqdn, None, socket.AF_INET6)
    except OSError:
        return False
    resolved = {parse_ipv6(entry[4][0]) for entry in results}
    return expected_address in resolved


def compute_backoff_seconds(consecutive_failures: int) -> int:
    """Return bounded exponential backoff delay in seconds."""
    if consecutive_failures <= 0:
        return 0
    delay = BASE_BACKOFF_SECONDS * (2 ** (consecutive_failures - 1))
    return min(MAX_BACKOFF_SECONDS, delay)


def resolve_default_config(base_dir: Path) -> Path:
    """Return ``config.local.json`` if present, otherwise ``config.json``."""
    local_config = base_dir / "config.local.json"
    if local_config.exists():
        return local_config
    return base_dir / "config.json"


def load_config(path: Path) -> dict[str, Any]:
    """Load and validate a JSON configuration file."""
    raw = json.loads(path.read_text(encoding="utf-8-sig"))
    if not isinstance(raw, dict):
        raise TypeError("Configuration root must be a JSON object")

    interface = raw.get("interface")
    if not isinstance(interface, str) or not interface.strip():
        raise ValueError("Configure a non-empty network interface name")

    gateway = raw.get("expected_gateway")
    if not isinstance(gateway, str) or not parse_ipv6(gateway).is_link_local:
        raise ValueError(
            "expected_gateway must be a valid link-local IPv6 address"
        )

    interval = raw.get("interval_seconds")
    if (
        isinstance(interval, bool)
        or not isinstance(interval, int)
        or interval < 30
    ):
        raise ValueError("interval_seconds must be an integer >= 30")

    devices = raw.get("devices")
    if not isinstance(devices, list) or not devices:
        raise ValueError("Register at least one device in 'devices'")

    seen_names: set[str] = set()
    seen_domains: set[str] = set()

    for device in devices:
        if not isinstance(device, dict):
            raise TypeError("Each device entry must be a JSON object")

        name = device.get("name")
        if not isinstance(name, str) or not name.strip() or name in seen_names:
            raise ValueError("Device names must be non-empty and unique")
        seen_names.add(name)

        device["mac"] = normalize_mac(device["mac"])

        raw_domain = device.get("duckdns_domain", "")
        if not isinstance(raw_domain, str):
            raise TypeError("duckdns_domain must be a string")
        domain = raw_domain.strip().lower().removesuffix(".duckdns.org")

        if domain and (
            not _SUBDOMAIN_RE.fullmatch(domain) or domain in seen_domains
        ):
            raise ValueError("Invalid or duplicate DuckDNS subdomain")
        if domain:
            seen_domains.add(domain)
        device["duckdns_domain"] = domain

        publish = device.get("publish", False)
        if not isinstance(publish, bool):
            raise TypeError("publish must be true or false")
        if publish and not domain:
            raise ValueError("Publishing device needs a DuckDNS subdomain")
        device["publish"] = publish

    return raw


def run_cycle(
    config: dict[str, Any],
    apply: bool,
    token: str,
    cache: dict[str, tuple[ipaddress.IPv6Address, float]],
    *,
    verify_dns: bool = False,
    allow_documentation: bool = False,
    status_out: dict[str, str] | None = None,
) -> bool:
    """Execute one prefix-detection, NDP-verification, and DDNS update cycle.

    Returns ``True`` if all requested DNS updates succeeded (or none were
    required), and ``False`` if any requested DNS update failed.
    """
    initial = get_interface_snapshot(config["interface"])
    prefix = select_prefix(
        initial,
        config["expected_gateway"],
        allow_documentation=allow_documentation,
    )
    print(f"[{time.strftime('%H:%M:%S')}] Prefix: {prefix}")

    print("  Cached link-local neighbors (not a complete inventory):")
    for hw_mac, addr_str, state in list_link_local_neighbors(initial):
        print(f"    {hw_mac}  {addr_str}  {state}")

    targets = [
        (device, eui64_address(prefix, device["mac"]))
        for device in config["devices"]
    ]

    # Windows NDP may take several seconds to refresh a stale entry.
    # Retry only unverified targets; never accept cached stale entries as proof.
    final = initial
    pending = targets
    for attempt in range(NDP_RETRY_ATTEMPTS):
        for _, address in pending:
            probe_neighbor(address)

        final = get_interface_snapshot(config["interface"])
        if (
            select_prefix(
                final,
                config["expected_gateway"],
                allow_documentation=allow_documentation,
            )
            != prefix
        ):
            raise RuntimeError(
                "Prefix changed during discovery; retry next cycle"
            )

        pending = [
            (device, addr)
            for device, addr in targets
            if not is_neighbor_verified(final, addr, device["mac"])
        ]
        if not pending:
            break
        if attempt < NDP_RETRY_ATTEMPTS - 1:
            print(
                f"  Waiting for NDP refresh: {len(pending)} unverified device(s)"
            )
            time.sleep(NDP_RETRY_DELAY_SECONDS)

    all_ok = True
    for device, address in targets:
        if not is_neighbor_verified(final, address, device["mac"]):
            print(f"  {device['name']}: {address} | NOT VERIFIED; skipped")
            continue

        print(f"  {device['name']}: {address} | VERIFIED (local NDP)")
        domain = device["duckdns_domain"]
        if not device.get("publish") or not domain:
            print("    DNS publishing disabled for this device")
            continue

        if not apply:
            print(f"    DRY RUN: would update {domain}.duckdns.org")
            continue

        previous = cache.get(domain)
        now = time.monotonic()
        if (
            previous
            and previous[0] == address
            and now - previous[1] < RECONCILE_INTERVAL_SECONDS
        ):
            print("    Unchanged; skip DNS request")
            continue

        # Revalidate interface, gateway, and prefix immediately before DNS write.
        latest = get_interface_snapshot(config["interface"])
        if (
            select_prefix(
                latest,
                config["expected_gateway"],
                allow_documentation=allow_documentation,
            )
            != prefix
        ):
            raise RuntimeError(
                "Network prefix changed before DNS write; aborting updates"
            )

        status = update_duckdns_status(domain, address, token)
        if status_out is not None:
            status_out[domain] = status

        if status == "ok":
            cache[domain] = (address, now)
            print(f"    DuckDNS accepted update: {domain}.duckdns.org")
            if verify_dns:
                if verify_dns_aaaa(domain, address):
                    print(
                        f"    DNS AAAA verified: {domain}.duckdns.org -> {address}"
                    )
                else:
                    print(
                        f"    DNS AAAA check pending propagation for {domain}.duckdns.org"
                    )
        else:
            all_ok = False
            if status == "auth_error":
                print(
                    "    DuckDNS authentication/domain error; check DUCKDNS_TOKEN and config",
                    file=sys.stderr,
                )
            else:
                print(
                    "    DuckDNS update failed; retry next cycle",
                    file=sys.stderr,
                )

    return all_ok


def build_parser(default_config: Path) -> argparse.ArgumentParser:
    """Construct the CLI argument parser."""
    parser = argparse.ArgumentParser(
        prog="ddns_updater.py",
        description=(
            f"Adaptive DDNS Updater {__version__}: "
            "Lightweight Windows LAN IPv6 DDNS prototype."
        ),
    )
    parser.add_argument(
        "--config",
        type=Path,
        default=default_config,
        help="Path to JSON config file (defaults to config.local.json or config.json)",
    )
    parser.add_argument(
        "--apply",
        action="store_true",
        help="Allow DNS writes for explicitly enabled devices",
    )
    parser.add_argument(
        "--watch",
        action="store_true",
        help="Repeat discovery and update cycles until Ctrl+C",
    )
    parser.add_argument(
        "--verify-dns",
        action="store_true",
        help="Resolve AAAA records after a successful DuckDNS update",
    )
    parser.add_argument(
        "--version",
        action="version",
        version=f"Adaptive DDNS Updater {__version__}",
    )
    return parser


def is_windows() -> bool:
    """Return True when running on Windows."""
    return os.name == "nt"


def main(argv: list[str] | None = None) -> int:
    """CLI entrypoint returning a process exit code."""
    base_dir = Path(__file__).resolve().parent
    parser = build_parser(resolve_default_config(base_dir))
    args = parser.parse_args(argv)

    if not is_windows():
        parser.error(
            "This prototype requires Windows with the NetTCPIP PowerShell module"
        )

    try:
        config = load_config(args.config)
    except (OSError, ValueError, KeyError, TypeError) as exc:
        parser.error(f"Configuration error: {exc}")

    token = os.environ.get("DUCKDNS_TOKEN", "").strip()
    if args.apply and not token:
        parser.error("Set DUCKDNS_TOKEN in the current environment first")

    mode = "DNS WRITE MODE" if args.apply else "DRY RUN (no DNS writes)"
    print(f"Adaptive DDNS Updater {__version__} | {mode}")

    cache: dict[str, tuple[ipaddress.IPv6Address, float]] = {}
    consecutive_failures = 0

    try:
        while True:
            statuses: dict[str, str] = {}
            try:
                ok = run_cycle(
                    config,
                    args.apply,
                    token,
                    cache,
                    verify_dns=args.verify_dns,
                    status_out=statuses,
                )
            except (
                RuntimeError,
                OSError,
                ValueError,
                subprocess.TimeoutExpired,
            ) as exc:
                print(f"Cycle skipped: {exc}", file=sys.stderr)
                ok = False

            if not args.watch:
                return 0 if ok else 1

            if "auth_error" in statuses.values():
                print(
                    "Stopping watch loop due to DuckDNS authentication/domain error.",
                    file=sys.stderr,
                )
                return 1

            if ok:
                consecutive_failures = 0
                sleep_seconds = config["interval_seconds"]
            else:
                consecutive_failures += 1
                backoff = compute_backoff_seconds(consecutive_failures)
                sleep_seconds = max(config["interval_seconds"], backoff)
                print(
                    f"Backoff active: waiting {sleep_seconds}s before next cycle",
                    file=sys.stderr,
                )

            time.sleep(sleep_seconds)
    except KeyboardInterrupt:
        print("\nStopped.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
