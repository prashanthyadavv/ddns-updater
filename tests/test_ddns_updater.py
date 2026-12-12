"""Offline unit tests for Adaptive DDNS Updater.

All network snapshots, ICMP probes, and DuckDNS HTTP calls are mocked so
the test suite runs deterministically without real devices or credentials.
"""

from __future__ import annotations

import io
import ipaddress
import json
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest.mock import MagicMock, patch
from urllib.error import HTTPError, URLError

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

import ddns_updater  # noqa: E402


class TestNetworkPrimitives(unittest.TestCase):
    """Tests for MAC normalization, EUI-64 reconstruction, and prefix selection."""

    def setUp(self) -> None:
        self.prefix = ipaddress.IPv6Network("2001:db8:abcd:0001::/64")
        self.gateway = "fe80::1"
        self.mac = "02-00-00-00-00-01"
        self.expected_addr = ipaddress.IPv6Address(
            "2001:db8:abcd:0001:0000:00ff:fe00:0001"
        )
        self.snapshot = {
            "addresses": [
                {
                    "IPAddress": "2001:db8:abcd:0001::100",
                    "PrefixLength": 64,
                    "State": "Preferred",
                }
            ],
            "routes": [
                {"DestinationPrefix": "::/0", "NextHop": self.gateway},
                {"DestinationPrefix": str(self.prefix), "NextHop": "::"},
            ],
            "neighbors": [
                {
                    "IPAddress": str(self.expected_addr),
                    "LinkLayerAddress": self.mac,
                    "State": "Reachable",
                }
            ],
        }

    def test_normalize_mac_formats(self) -> None:
        self.assertEqual(
            ddns_updater.normalize_mac("02-00-00-00-00-01"), "020000000001"
        )
        self.assertEqual(
            ddns_updater.normalize_mac("02:00:00:00:00:01"), "020000000001"
        )
        self.assertEqual(
            ddns_updater.normalize_mac("020000000001"), "020000000001"
        )

    def test_normalize_mac_rejects_invalid(self) -> None:
        for bad in (
            "00:00:00:00:00:00",
            "01:00:00:00:00:01",
            "ZZ:00:00:00:00:01",
            "1234",
        ):
            with self.subTest(mac=bad):
                with self.assertRaises(ValueError):
                    ddns_updater.normalize_mac(bad)

    def test_parse_ipv6_strips_zone_id(self) -> None:
        self.assertEqual(
            ddns_updater.parse_ipv6("fe80::1%12"),
            ipaddress.IPv6Address("fe80::1"),
        )

    def test_eui64_reconstruction(self) -> None:
        self.assertEqual(
            ddns_updater.eui64_address(self.prefix, self.mac),
            self.expected_addr,
        )

    def test_select_prefix_valid(self) -> None:
        self.assertEqual(
            ddns_updater.select_prefix(self.snapshot, self.gateway),
            self.prefix,
        )

    def test_select_prefix_wrong_gateway(self) -> None:
        with self.assertRaises(RuntimeError):
            ddns_updater.select_prefix(self.snapshot, "fe80::2")

    def test_select_prefix_deprecated_ignored(self) -> None:
        self.snapshot["addresses"][0]["State"] = "Deprecated"
        with self.assertRaises(RuntimeError):
            ddns_updater.select_prefix(self.snapshot, self.gateway)

    def test_select_prefix_multiple_prefixes_aborts(self) -> None:
        self.snapshot["addresses"].append(
            {
                "IPAddress": "2001:db8:abcd:0002::100",
                "PrefixLength": 64,
                "State": "Preferred",
            }
        )
        self.snapshot["routes"].append(
            {"DestinationPrefix": "2001:db8:abcd:0002::/64", "NextHop": "::"}
        )
        with self.assertRaises(RuntimeError):
            ddns_updater.select_prefix(self.snapshot, self.gateway)

    def test_neighbor_verification(self) -> None:
        self.assertTrue(
            ddns_updater.is_neighbor_verified(
                self.snapshot, self.expected_addr, self.mac
            )
        )
        self.assertFalse(
            ddns_updater.is_neighbor_verified(
                self.snapshot, self.expected_addr, "02-00-00-00-00-02"
            )
        )
        self.snapshot["neighbors"][0]["State"] = "Stale"
        self.assertFalse(
            ddns_updater.is_neighbor_verified(
                self.snapshot, self.expected_addr, self.mac
            )
        )


class TestConfigValidation(unittest.TestCase):
    """Tests for JSON configuration loading and validation."""

    def _write_config(self, tmp: Path, data: object) -> Path:
        path = tmp / "config.json"
        path.write_text(json.dumps(data), encoding="utf-8")
        return path

    def test_valid_config_normalizes_fields(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            path = self._write_config(
                Path(tmpdir),
                {
                    "interface": "Wi-Fi",
                    "expected_gateway": "fe80::1",
                    "interval_seconds": 60,
                    "devices": [
                        {
                            "name": "lab-nvr",
                            "mac": "02:00:00:00:00:02",
                            "duckdns_domain": "My-Test.duckdns.org",
                            "publish": True,
                        }
                    ],
                },
            )
            cfg = ddns_updater.load_config(path)
            self.assertEqual(cfg["devices"][0]["mac"], "020000000002")
            self.assertEqual(cfg["devices"][0]["duckdns_domain"], "my-test")

    def test_publish_without_domain_raises(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            path = self._write_config(
                Path(tmpdir),
                {
                    "interface": "Wi-Fi",
                    "expected_gateway": "fe80::1",
                    "interval_seconds": 60,
                    "devices": [
                        {
                            "name": "lab-nvr",
                            "mac": "02:00:00:00:00:02",
                            "duckdns_domain": "",
                            "publish": True,
                        }
                    ],
                },
            )
            with self.assertRaises(ValueError):
                ddns_updater.load_config(path)

    def test_interval_too_small_or_bool_raises(self) -> None:
        for bad_interval in (10, True):
            with self.subTest(interval=bad_interval):
                with tempfile.TemporaryDirectory() as tmpdir:
                    path = self._write_config(
                        Path(tmpdir),
                        {
                            "interface": "Wi-Fi",
                            "expected_gateway": "fe80::1",
                            "interval_seconds": bad_interval,
                            "devices": [
                                {
                                    "name": "lab-host",
                                    "mac": "02:00:00:00:00:01",
                                }
                            ],
                        },
                    )
                    with self.assertRaises(ValueError):
                        ddns_updater.load_config(path)

    def test_resolve_default_config_prefers_local(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            root = Path(tmpdir)
            self.assertEqual(
                ddns_updater.resolve_default_config(root), root / "config.json"
            )
            (root / "config.local.json").write_text("{}", encoding="utf-8")
            self.assertEqual(
                ddns_updater.resolve_default_config(root),
                root / "config.local.json",
            )


class TestDuckDNSClient(unittest.TestCase):
    """Tests for DuckDNS HTTP response and error handling."""

    def setUp(self) -> None:
        self.addr = ipaddress.IPv6Address("2001:db8:abcd:0001::ff:fe00:1")

    @patch("ddns_updater.urlopen")
    def test_explicit_ipv6_ok(self, mock_urlopen: MagicMock) -> None:
        response = MagicMock()
        response.status = 200
        response.read.return_value = b"OK"
        mock_urlopen.return_value.__enter__.return_value = response

        output = io.StringIO()
        with redirect_stdout(output):
            result = ddns_updater.update_duckdns(
                "test-sub", self.addr, "secret-token-123"
            )

        self.assertTrue(result)
        url = mock_urlopen.call_args.args[0]
        self.assertIn("ipv6=", url)
        self.assertNotIn("&ip=", url)
        self.assertNotIn("secret-token-123", output.getvalue())

    @patch("ddns_updater.urlopen")
    def test_ko_response_returns_false(self, mock_urlopen: MagicMock) -> None:
        response = MagicMock()
        response.status = 200
        response.read.return_value = b"KO"
        mock_urlopen.return_value.__enter__.return_value = response

        self.assertFalse(
            ddns_updater.update_duckdns("test-sub", self.addr, "bad-token")
        )

    @patch("ddns_updater.urlopen")
    def test_http_error_returns_false_without_leaking_token(
        self, mock_urlopen: MagicMock
    ) -> None:
        mock_urlopen.side_effect = HTTPError(
            url="https://www.duckdns.org/update?token=secret-token-123",
            code=500,
            msg="Server Error",
            hdrs=None,  # type: ignore[arg-type]
            fp=None,
        )
        output = io.StringIO()
        with redirect_stdout(output):
            result = ddns_updater.update_duckdns(
                "test-sub", self.addr, "secret-token-123"
            )

        self.assertFalse(result)
        self.assertNotIn("secret-token-123", output.getvalue())

    @patch("ddns_updater.urlopen")
    def test_url_error_and_timeout_return_false(
        self, mock_urlopen: MagicMock
    ) -> None:
        mock_urlopen.side_effect = URLError("DNS lookup failed")
        self.assertFalse(
            ddns_updater.update_duckdns("test-sub", self.addr, "dummy")
        )

        mock_urlopen.side_effect = TimeoutError("timed out")
        self.assertFalse(
            ddns_updater.update_duckdns("test-sub", self.addr, "dummy")
        )


class TestCycleOrchestration(unittest.TestCase):
    """Tests for dry-run, caching, and NDP retry behavior."""

    def setUp(self) -> None:
        self.prefix = ipaddress.IPv6Network("2001:db8:abcd:0001::/64")
        self.gateway = "fe80::1"
        self.mac = "02-00-00-00-00-01"
        self.addr = ddns_updater.eui64_address(self.prefix, self.mac)
        self.reachable_snapshot = {
            "addresses": [
                {
                    "IPAddress": "2001:db8:abcd:0001::100",
                    "PrefixLength": 64,
                    "State": "Preferred",
                }
            ],
            "routes": [
                {"DestinationPrefix": "::/0", "NextHop": self.gateway},
                {"DestinationPrefix": str(self.prefix), "NextHop": "::"},
            ],
            "neighbors": [
                {
                    "IPAddress": str(self.addr),
                    "LinkLayerAddress": self.mac,
                    "State": "Reachable",
                }
            ],
        }
        self.stale_snapshot = {
            "addresses": self.reachable_snapshot["addresses"],
            "routes": self.reachable_snapshot["routes"],
            "neighbors": [
                {
                    "IPAddress": str(self.addr),
                    "LinkLayerAddress": self.mac,
                    "State": "Stale",
                }
            ],
        }
        self.config = {
            "interface": "Wi-Fi",
            "expected_gateway": self.gateway,
            "interval_seconds": 60,
            "devices": [
                {
                    "name": "lab-host",
                    "mac": ddns_updater.normalize_mac(self.mac),
                    "duckdns_domain": "lab-host",
                    "publish": True,
                }
            ],
        }

    @patch("ddns_updater.update_duckdns")
    @patch("ddns_updater.probe_neighbor")
    @patch("ddns_updater.get_interface_snapshot")
    def test_dry_run_skips_dns_write(
        self,
        mock_snapshot: MagicMock,
        mock_probe: MagicMock,
        mock_update: MagicMock,
    ) -> None:
        mock_snapshot.return_value = self.reachable_snapshot
        ddns_updater.run_cycle(
            self.config, apply=False, token="dummy", cache={}
        )
        mock_update.assert_not_called()

    @patch("ddns_updater.update_duckdns", return_value=True)
    @patch("ddns_updater.probe_neighbor")
    @patch("ddns_updater.get_interface_snapshot")
    def test_unchanged_address_uses_cache(
        self,
        mock_snapshot: MagicMock,
        mock_probe: MagicMock,
        mock_update: MagicMock,
    ) -> None:
        mock_snapshot.return_value = self.reachable_snapshot
        cache: dict[str, tuple[ipaddress.IPv6Address, float]] = {}
        ddns_updater.run_cycle(
            self.config, apply=True, token="dummy", cache=cache
        )
        ddns_updater.run_cycle(
            self.config, apply=True, token="dummy", cache=cache
        )
        self.assertEqual(mock_update.call_count, 1)

    @patch("ddns_updater.time.sleep")
    @patch("ddns_updater.update_duckdns", return_value=True)
    @patch("ddns_updater.probe_neighbor")
    @patch("ddns_updater.get_interface_snapshot")
    def test_ndp_retry_recovers_on_second_attempt(
        self,
        mock_snapshot: MagicMock,
        mock_probe: MagicMock,
        mock_update: MagicMock,
        mock_sleep: MagicMock,
    ) -> None:
        mock_snapshot.side_effect = [
            self.stale_snapshot,
            self.stale_snapshot,
            self.reachable_snapshot,
        ]
        ddns_updater.run_cycle(
            self.config, apply=True, token="dummy", cache={}
        )
        mock_sleep.assert_called_once()
        mock_update.assert_called_once_with("lab-host", self.addr, "dummy")


if __name__ == "__main__":
    unittest.main()
