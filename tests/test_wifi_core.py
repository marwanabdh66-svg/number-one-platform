import unittest
from wifi_core import parse_wifi_qr


class WifiQrTests(unittest.TestCase):
    def test_parse_wpa_payload(self):
        result = parse_wifi_qr("WIFI:T:WPA;S:HomeNet;P:secret123;H:false;;")
        self.assertEqual(result["ssid"], "HomeNet")
        self.assertEqual(result["password"], "secret123")
        self.assertEqual(result["security"], "WPA")
        self.assertFalse(result["hidden"])

    def test_parse_escaped_semicolon(self):
        result = parse_wifi_qr(r"WIFI:T:WPA;S:Office\;Guest;P:abc\;123;;")
        self.assertEqual(result["ssid"], "Office;Guest")
        self.assertEqual(result["password"], "abc;123")

    def test_parse_open_network(self):
        result = parse_wifi_qr("WIFI:T:nopass;S:PublicWifi;;")
        self.assertEqual(result["password"], "")
        self.assertEqual(result["security"], "nopass")

    def test_reject_invalid_prefix(self):
        with self.assertRaises(ValueError):
            parse_wifi_qr("not a wifi qr")

    def test_reject_missing_ssid(self):
        with self.assertRaises(ValueError):
            parse_wifi_qr("WIFI:T:WPA;P:password;;")


if __name__ == "__main__":
    unittest.main()
