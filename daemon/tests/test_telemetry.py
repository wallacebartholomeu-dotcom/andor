"""Unit tests for lightweight /proc telemetry parsers and Local+Zulu clock."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
import unittest

from andor_daemon.telemetry import (
    format_rate,
    parse_nmcli_active_vpn,
    parse_proc_diskstats,
    parse_proc_meminfo,
    parse_proc_net_dev,
    parse_proc_net_tcp_listening_port,
    parse_proc_stat_cpu,
    read_clock,
    read_disk_usage,
)


class TestTelemetryParsers(unittest.TestCase):
    def test_parse_proc_net_dev_excludes_loopback(self) -> None:
        sample = (
            "Inter-|   Receive                                                |  Transmit\n"
            " face |bytes    packets errs drop fifo frame compressed multicast|bytes    packets\n"
            "    lo: 1000 10 0 0 0 0 0 0 1000 10\n"
            "  eno1: 50000 50 0 0 0 0 0 0 12000 20\n"
        )
        parsed = parse_proc_net_dev(sample)
        self.assertNotIn("lo", parsed)
        self.assertEqual(parsed["eno1"], (50000, 12000))

    def test_parse_proc_stat_cpu(self) -> None:
        sample = "cpu  100 10 50 800 40 0 0 0 0 0\ncpu0 50 5 25 400 20 0 0 0 0 0\n"
        idle, total = parse_proc_stat_cpu(sample)
        self.assertEqual(idle, 840)
        self.assertEqual(total, 1000)

    def test_parse_proc_meminfo(self) -> None:
        sample = "MemTotal:       8388608 kB\nMemFree:        1048576 kB\nMemAvailable:   4194304 kB\n"
        mem = parse_proc_meminfo(sample)
        self.assertEqual(mem["total_gb"], 8.0)
        self.assertEqual(mem["used_gb"], 4.0)
        self.assertEqual(mem["used_pct"], 50.0)

    def test_format_rate_and_zulu_clock(self) -> None:
        self.assertEqual(format_rate(512), "512B")
        self.assertEqual(format_rate(2048), "2K")
        self.assertEqual(format_rate(2.5 * 1024 * 1024), "2.5M")

        brt = timezone(timedelta(hours=-3))
        dt = datetime(2026, 12, 2, 10, 15, 30, tzinfo=brt)
        clk = read_clock(dt)
        self.assertEqual(clk["zulu"], "13:15Z")

    def test_read_disk_usage_root_and_invalid_path(self) -> None:
        root_dsk = read_disk_usage("/")
        self.assertEqual(root_dsk["mount"], "/")
        self.assertGreater(float(root_dsk["total_gb"]), 0.0)
        self.assertGreaterEqual(float(root_dsk["used_pct"]), 0.0)
        self.assertLessEqual(float(root_dsk["used_pct"]), 100.0)

        missing = read_disk_usage("/nonexistent/andor/mount")
        self.assertEqual(missing["total_gb"], 0.0)
        self.assertEqual(missing["used_pct"], 0.0)

    def test_parse_nmcli_active_vpn(self) -> None:
        sample = (
            "Casa_5G:802-11-wireless\n"
            "lo:loopback\n"
            "VPN_FAB:vpn\n"
            "wg-home:wireguard\n"
        )
        self.assertEqual(parse_nmcli_active_vpn(sample), ["VPN_FAB", "wg-home"])
        self.assertEqual(parse_nmcli_active_vpn("Casa_5G:802-11-wireless\n"), [])

    def test_parse_proc_diskstats_counts_whole_disks_only(self) -> None:
        sample = (
            "   7       0 loop0 100 0 200 0 0 0 0 0 0 0 0\n"
            " 259       0 nvme0n1 1000 0 4000 0 500 0 2000 0 0 1250 0\n"
            " 259       1 nvme0n1p1 200 0 500 0 100 0 300 0 0 300 0\n"
            " 259       2 nvme0n1p2 800 0 3500 0 400 0 1700 0 0 950 0\n"
        )
        r_sec, w_sec, io_ms = parse_proc_diskstats(sample)
        self.assertEqual((r_sec, w_sec, io_ms), (4000, 2000, 1250))

    def test_parse_proc_net_tcp_listening_port(self) -> None:
        sample = (
            "  sl  local_address rem_address   st tx_queue rx_queue\n"
            "   0: 00000000:0016 00000000:0000 0A 00000000:00000000\n"
            "   1: 0100007F:1F90 00000000:0000 01 00000000:00000000\n"
        )
        self.assertTrue(parse_proc_net_tcp_listening_port(sample, 22))
        self.assertFalse(parse_proc_net_tcp_listening_port(sample, 8080))
        self.assertFalse(parse_proc_net_tcp_listening_port(sample, 443))


if __name__ == "__main__":
    unittest.main()
