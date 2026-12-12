"""Adaptive DDNS Updater (v0.1.1): Lightweight Windows LAN IPv6 DDNS prototype.

One updater. Multiple devices. Minimal resources.
Requires Python 3.9+ and Windows PowerShell NetTCPIP (zero third-party packages).
"""

from __future__ import annotations

import argparse
import ipaddress
import json
import os
import re
import ssl
import subprocess
import sys
import time
from pathlib import Path
from typing import Any
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import urlopen

__version__ = "0.1.1"

GLOBAL_UNICAST_RANGE = ipaddress.IPv6Network("2000::/3")
DUCKDNS_UPDATE_URL = "https://www.duckdns.org/update"
RECONCILE_INTERVAL_SECONDS = 3600
NDP_RETRY_ATTEMPTS = 3
NDP_RETRY_DELAY_SECONDS = 3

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
    Select-Object DestinationPrefix, NextHop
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


def select_prefix(
    snapshot: dict[str, Any], expected_gateway: str
) -> ipaddress.IPv6Network:
    """Select the single preferred on-link global /64 IPv6 prefix.

    Verifies that ``expected_gateway`` is present as a default route (``::/0``)
    before selecting a prefix, preventing accidental updates on untrusted networks.
    """
    gateways = {
        parse_ipv6(route["NextHop"])
        for route in snapshot["routes"]
        if route["DestinationPrefix"] == "::/0"
    }
    if parse_ipv6(expected_gateway) not in gateways:
        raise RuntimeError(
            "Expected home router not detected; no DNS changes made"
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
            addr in GLOBAL_UNICAST_RANGE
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


def update_duckdns(
    domain: str,
    address: ipaddress.IPv6Address,
    token: str,
    timeout: int = 10,
) -> bool:
    """Update a DuckDNS AAAA record using the explicit ``ipv6`` parameter.

    Never logs or prints the API token or full request URL.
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
            print(f"    DuckDNS response: {body}")
            return body == "OK"
    except HTTPError as exc:
        print(f"    HTTP error: {exc.code}")
    except TimeoutError:
        print("    DuckDNS connection timed out")
    except URLError as exc:
        if isinstance(exc.reason, TimeoutError):
            print("    DuckDNS connection timed out")
        else:
            print(f"    DuckDNS connection failed: {exc.reason}")
    except OSError:
        print("    DuckDNS connection failed due to a network error")

    return False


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
            raise ValueError("duckdns_domain must be a string")
        domain = raw_domain.strip().lower()
        if domain.endswith(".duckdns.org"):
            domain = domain[: -len(".duckdns.org")]

        if domain and (
            not _SUBDOMAIN_RE.fullmatch(domain) or domain in seen_domains
        ):
            raise ValueError("Invalid or duplicate DuckDNS subdomain")
        if domain:
            seen_domains.add(domain)
        device["duckdns_domain"] = domain

        publish = device.get("publish", False)
        if not isinstance(publish, bool):
            raise ValueError("publish must be true or false")
        if publish and not domain:
            raise ValueError("Publishing device needs a DuckDNS subdomain")
        device["publish"] = publish

    return raw


def run_cycle(
    config: dict[str, Any],
    apply: bool,
    token: str,
    cache: dict[str, tuple[ipaddress.IPv6Address, float]],
) -> None:
    """Execute one prefix-detection, NDP-verification, and DDNS update cycle."""
    initial = get_interface_snapshot(config["interface"])
    prefix = select_prefix(initial, config["expected_gateway"])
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
        if select_prefix(final, config["expected_gateway"]) != prefix:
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

        if update_duckdns(domain, address, token):
            cache[domain] = (address, now)
            print(f"    DuckDNS accepted update: {domain}.duckdns.org")
        else:
            print(
                "    DuckDNS update failed; retry next cycle",
                file=sys.stderr,
            )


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
        "--version",
        action="version",
        version=f"Adaptive DDNS Updater {__version__}",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    """CLI entrypoint returning a process exit code."""
    base_dir = Path(__file__).resolve().parent
    parser = build_parser(resolve_default_config(base_dir))
    args = parser.parse_args(argv)

    if os.name != "nt":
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
    try:
        while True:
            try:
                run_cycle(config, args.apply, token, cache)
            except (
                RuntimeError,
                OSError,
                ValueError,
                subprocess.TimeoutExpired,
            ) as exc:
                print(f"Cycle skipped: {exc}", file=sys.stderr)
                if not args.watch:
                    return 1
            if not args.watch:
                break
            time.sleep(config["interval_seconds"])
    except KeyboardInterrupt:
        print("\nStopped.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
