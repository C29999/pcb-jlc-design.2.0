"""Offline protocol/transport tests; no JLC business calls or EDA operations."""
import contextlib
import io
import json
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import Mock, patch
from urllib.error import HTTPError, URLError

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import jlc_open as jlc


class Reply(io.BytesIO):
    def __init__(self, data, code=200, headers=None):
        super().__init__(data)
        self.code = code
        self.headers = headers or {}


class JlcOpenTests(unittest.TestCase):
    def setUp(self):
        self.creds = jlc.Credentials("test-app", "test-access", "test-secret")

    def test_official_published_signature_vector(self):
        # Public documentation example, NOT a user's credential.
        body = b'{"goodsId":100,"quantity":52,"createdTime":"2024-03-21 10:03:20"}'
        actual = jlc.sign("POST", "/order/v1/createOrder", 1625208260,
                          "IZHEJYNIHYZIE8S0LLC0VWTPJVRRTO50", body,
                          "z0BWlikshimuyiwBsH1i2qwnzMb3j3kA")
        self.assertEqual(actual, "sygwKhKBkLwHVv0c7D+a/A7JTEJjGH/kLugFKh16918=")

    def test_exact_utf8_body_is_sent_and_signed(self):
        body = '{ "名称": "LED", "n": 4 }\r\n'.encode()
        opener = Mock()
        opener.open.return_value = Reply(b'{"code":0,"data":[]}')
        with patch.object(jlc, "sign", wraps=jlc.sign) as signer:
            result = jlc.post_read("orders-by-serial", body, self.creds, 0, opener=opener)
        req = opener.open.call_args.args[0]
        self.assertEqual(req.data, body)
        self.assertEqual(signer.call_args.args[4], body)
        self.assertTrue(req.full_url.startswith(jlc.ORIGIN + "/pcb/"))
        self.assertEqual(req.get_method(), "POST")
        self.assertTrue(result["ok"])

    def test_business_code_and_shape_are_not_inferred_from_http(self):
        for payload, status in [({"code":9}, "business_failed"), ({"code":"0"}, "business_failed"),
                                ({"code":False}, "business_failed"), ({}, "unrecognized_response"),
                                ([], "unrecognized_response"),
                                ({"code":0,"success":False}, "inconsistent_response")]:
            with self.subTest(payload=payload):
                opener = Mock()
                opener.open.return_value = Reply(json.dumps(payload).encode())
                result = jlc.post_read("order-price", b'{}', self.creds, 0, opener=opener)
                self.assertEqual(result["status"], status)
                self.assertFalse(result["ok"])

    def test_rate_limit_and_http_errors_are_not_retried(self):
        for code, expected in [(429,"rate_limited"), (401,"authentication_failed"),
                               (403,"permission_denied"), (500,"http_error"), (302,"redirect_blocked")]:
            opener = Mock()
            opener.open.side_effect = HTTPError(jlc.ORIGIN, code, "error", {"Retry-After":"60", "J-Trace-ID":"trace"}, io.BytesIO(b'{}'))
            result = jlc.post_read("order-price", b'{}', self.creds, 0, opener=opener)
            self.assertEqual(result["status"], expected)
            self.assertEqual(result["trace_id"], "trace")
            self.assertEqual(result["attempts"], 1)
            opener.open.assert_called_once()

    def test_redirect_handler_never_forwards_authorization(self):
        handler = jlc.NoRedirect()
        req = jlc.request.Request(jlc.ORIGIN, headers={"Authorization":"secret"})
        self.assertIsNone(handler.redirect_request(req, None, 307, "redirect", {}, "https://example.com"))

    def test_transport_errors_do_not_leak_exception_text(self):
        opener = Mock()
        opener.open.side_effect = URLError("debug " + self.creds.secret_key)
        result = jlc.post_read("order-price", b'{}', self.creds, 0, opener=opener)
        self.assertEqual(result["status"], "transport_error")
        self.assertNotIn(self.creds.secret_key, json.dumps(result))
        opener.open.assert_called_once()

    def test_response_credentials_and_headers_are_redacted(self):
        opener = Mock()
        opener.open.return_value = Reply(json.dumps({"code":0,"data":{
            "accessKey":self.creds.access_key, "note":self.creds.secret_key,
            "headers":{"Authorization":"JOP appid=x,signature=opaque"}}}).encode())
        result = jlc.post_read("order-price", b'{}', self.creds, 0, opener=opener)
        self.assertNotIn("opaque", json.dumps(result))
        for value in self.creds.values():
            self.assertNotIn(value, json.dumps(result))

    def test_unreviewed_endpoint_never_sends_request(self):
        opener = Mock()
        with self.assertRaises(ValueError):
            jlc.post_read("/order/v1/createOrder", b'{}', self.creds, 0, opener=opener)
        opener.open.assert_not_called()

    def test_invalid_json_is_rejected_before_network(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d)/"body.json"
            for data in [b'[]', b'{"a":1,"a":2}', b'{"a":NaN}', b'\xef\xbb\xbf{}', b'\xff']:
                p.write_bytes(data)
                with self.assertRaises(ValueError):
                    jlc.body_bytes(p)
            p.write_bytes(b'{ "a":1 }\n')
            self.assertEqual(jlc.body_bytes(p), p.read_bytes())

    def test_credentials_all_or_none_and_header_injection_rejected(self):
        with self.assertRaises(ValueError):
            jlc.load_credentials(environ={jlc.ENV_NAMES[0]:"123"})
        with self.assertRaises(ValueError):
            jlc.Credentials('x"\r\n', 'key', 'secret')
        creds, source = jlc.load_credentials(environ=dict(zip(jlc.ENV_NAMES, self.creds.values())))
        self.assertEqual(creds.values(), self.creds.values())
        self.assertEqual(source, "environment")
        self.assertNotIn(self.creds.secret_key, repr(creds))

    def test_doctor_does_not_claim_connection_or_use_network(self):
        with patch.object(jlc, "load_credentials", return_value=(self.creds, "environment")), \
             patch.object(jlc.request, "build_opener") as opener, contextlib.redirect_stdout(io.StringIO()) as out:
            self.assertEqual(jlc.main(["doctor"]), 0)
        self.assertEqual(json.loads(out.getvalue())["status"], "configured_not_connected")
        opener.assert_not_called()

    def test_invalid_or_oversized_response_is_not_success(self):
        for raw, expected in [(b'<html>debug</html>', 'unrecognized_response'),
                              (b'x' * (jlc.MAX_BYTES + 1), 'response_too_large')]:
            opener = Mock()
            opener.open.return_value = Reply(raw)
            result = jlc.post_read('order-price', b'{}', self.creds, 0, opener=opener)
            self.assertEqual(result['status'], expected)
            self.assertNotIn('response', result)

    @unittest.skipUnless(os.name == "nt", "Windows user-bound DPAPI")
    def test_dpapi_roundtrip_and_no_overwrite(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d)/"credentials.dpapi"
            jlc.save_credentials(self.creds, p)
            self.assertNotIn(self.creds.secret_key.encode(), p.read_bytes())
            loaded, source = jlc.load_credentials(p, environ={})
            self.assertEqual(loaded.values(), self.creds.values())
            self.assertEqual(source, "windows_dpapi")
            with self.assertRaises(FileExistsError):
                jlc.save_credentials(self.creds, p)


if __name__ == "__main__":
    unittest.main()
