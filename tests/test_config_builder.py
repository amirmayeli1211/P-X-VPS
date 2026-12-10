from __future__ import annotations

import unittest
from urllib.parse import parse_qs, urlsplit

from config_builder import build_client_config, build_xray_config

UUID = "123e4567-e89b-42d3-a456-426614174000"
PUBLIC_KEY = "a" * 43
PRIVATE_KEY = "b" * 43
SHORT_ID = "0123456789abcdef"


class ClientConfigTests(unittest.TestCase):
    def test_domain_uri_uses_tls_websocket_and_domain(self) -> None:
        result = build_client_config(mode="domain", host="vpn.example.org", client_uuid=UUID)
        parsed = urlsplit(result["uri"])
        query = parse_qs(parsed.query)
        self.assertEqual(parsed.hostname, "vpn.example.org")
        self.assertEqual(parsed.port, 443)
        self.assertEqual(query["security"], ["tls"])
        self.assertEqual(query["sni"], ["vpn.example.org"])
        self.assertEqual(query["type"], ["ws"])
        self.assertEqual(query["path"], ["/ws"])

    def test_ip_uri_uses_ip_as_address_and_reality(self) -> None:
        result = build_client_config(
            mode="ip",
            host="203.0.113.10",
            client_uuid=UUID,
            reality_public_key=PUBLIC_KEY,
            reality_short_id=SHORT_ID,
            reality_server_name="www.microsoft.com",
        )
        parsed = urlsplit(result["uri"])
        query = parse_qs(parsed.query)
        self.assertEqual(parsed.hostname, "203.0.113.10")
        self.assertEqual(parsed.port, 443)
        self.assertEqual(query["security"], ["reality"])
        self.assertEqual(query["sni"], ["www.microsoft.com"])
        self.assertEqual(query["pbk"], [PUBLIC_KEY])
        self.assertEqual(query["sid"], [SHORT_ID])
        self.assertEqual(query["flow"], ["xtls-rprx-vision"])
        self.assertEqual(query["type"], ["tcp"])

    def test_ip_xray_config_binds_443_and_uses_matching_reality_values(self) -> None:
        config = build_xray_config(
            mode="ip",
            host="203.0.113.10",
            client_uuid=UUID,
            reality_private_key=PRIVATE_KEY,
            reality_short_id=SHORT_ID,
            reality_server_name="www.microsoft.com",
        )
        inbound = config["inbounds"][0]
        self.assertEqual(inbound["port"], 443)
        self.assertEqual(inbound["listen"], "0.0.0.0")
        self.assertEqual(inbound["settings"]["users"][0]["flow"], "xtls-rprx-vision")
        reality = inbound["streamSettings"]["realitySettings"]
        self.assertEqual(reality["privateKey"], PRIVATE_KEY)
        self.assertEqual(reality["shortIds"], [SHORT_ID])
        self.assertEqual(reality["serverNames"], ["www.microsoft.com"])

    def test_domain_xray_config_listens_only_on_loopback(self) -> None:
        config = build_xray_config(mode="domain", host="vpn.example.org", client_uuid=UUID)
        inbound = config["inbounds"][0]
        self.assertEqual(inbound["listen"], "127.0.0.1")
        self.assertEqual(inbound["port"], 10000)
        self.assertEqual(inbound["streamSettings"]["method"], "websocket")
        self.assertEqual(inbound["streamSettings"]["wsSettings"]["path"], "/ws")

    def test_rejects_odd_reality_short_id(self) -> None:
        with self.assertRaises(ValueError):
            build_client_config(
                mode="ip",
                host="203.0.113.10",
                client_uuid=UUID,
                reality_public_key=PUBLIC_KEY,
                reality_short_id="abc",
            )

    def test_rejects_unknown_mode(self) -> None:
        with self.assertRaises(ValueError):
            build_client_config(mode="unknown", host="example.org", client_uuid=UUID)

    def test_custom_ip_port_is_used_in_uri_and_client_payload(self) -> None:
        result = build_client_config(
            mode="ip",
            host="nl-ams03.altare.global",
            client_uuid=UUID,
            port=26630,
            reality_public_key=PUBLIC_KEY,
            reality_short_id=SHORT_ID,
        )
        self.assertEqual(result["port"], 26630)
        self.assertEqual(urlsplit(result["uri"]).port, 26630)

    def test_custom_ip_port_is_used_by_xray(self) -> None:
        config = build_xray_config(
            mode="ip",
            host="203.0.113.10",
            client_uuid=UUID,
            port=26630,
            reality_private_key=PRIVATE_KEY,
            reality_short_id=SHORT_ID,
        )
        self.assertEqual(config["inbounds"][0]["port"], 26630)

    def test_domain_mode_rejects_nonstandard_public_port(self) -> None:
        with self.assertRaises(ValueError):
            build_client_config(mode="domain", host="vpn.example.org", client_uuid=UUID, port=26630)

    def test_rejects_out_of_range_vless_port(self) -> None:
        with self.assertRaises(ValueError):
            build_client_config(mode="ip", host="203.0.113.10", client_uuid=UUID, port=70000)


if __name__ == "__main__":
    unittest.main()
