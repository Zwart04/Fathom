"""Regression checks for the local API and endpoint credentials (no internet)."""
import http.client
import threading
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import app


class LocalApiTest(unittest.TestCase):
    def serve(self, handler):
        server = ThreadingHTTPServer(('127.0.0.1', 0), handler)
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        self.addCleanup(server.server_close)
        self.addCleanup(thread.join)
        self.addCleanup(server.shutdown)
        return server.server_port

    def test_history_only_accepts_local_json(self):
        port = self.serve(app.Handler)
        for headers, body, expected in [
            ({'Origin': f'http://127.0.0.1:{port}'}, '{}', 200),
            ({'Origin': 'https://example.org'}, '{}', 403),
            ({'Host': 'example.org'}, '{}', 403),
            ({'Content-Type': 'text/plain'}, '{}', 415),
            ({}, '[]', 400),
            ({}, ' ' * 65537, 400),
        ]:
            with self.subTest(expected=expected, headers=headers):
                conn = http.client.HTTPConnection('127.0.0.1', port, timeout=3)
                try:
                    conn.request('POST', '/api/history', body, {'Content-Type': 'application/json', **headers})
                    self.assertEqual(conn.getresponse().status, expected)
                finally:
                    conn.close()

    def test_endpoint_redirect_does_not_receive_key(self):
        destinations = []

        class Redirect(BaseHTTPRequestHandler):
            def do_GET(self):
                if self.path == '/':
                    self.send_response(302)
                    self.send_header('Location', '/other')
                else:
                    destinations.append(self.headers.get('x-api-key'))
                    self.send_response(200)
                self.end_headers()

        port = self.serve(Redirect)
        status, _, _ = app.http_call(f'http://127.0.0.1:{port}/', headers={'x-api-key': 'fixture'})
        self.assertEqual(status, 302)
        self.assertEqual(destinations, [])


if __name__ == '__main__':
    unittest.main()
