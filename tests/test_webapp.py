import http.client
import http.server
import json
import sqlite3
import tempfile
import threading
import unittest
from pathlib import Path
from unittest.mock import patch

from shiyi.agent import Memory
from shiyi import webapp


class QuietHandler(webapp.Handler):
    def log_message(self, *args):
        pass


class OriginTests(unittest.TestCase):
    def test_accepts_loopback_names(self):
        for host in ("127.0.0.1:18731", "localhost:18731"):
            self.assertTrue(webapp.same_origin({"Host": host, "Origin": "http://" + host}, 18731))

    def test_rejects_foreign_origin(self):
        for headers in (
            {"Host": "127.0.0.1:18731", "Origin": "http://evil.example"},
            {"Host": "evil.example:18731", "Origin": "http://evil.example:18731"},
            {"Host": "127.0.0.1:18731", "Origin": "http://127.0.0.1:18732"},
            {},
        ):
            with self.subTest(headers=headers):
                self.assertFalse(webapp.same_origin(headers, 18731))


class HandlerTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.path = Path(self.tmp.name) / "web.sqlite3"
        mem = Memory(self.path)
        mem.db.execute(
            "CREATE TABLE IF NOT EXISTS web_turns(chat INTEGER,question TEXT,reply TEXT,trace TEXT,ts INTEGER)")
        mem.db.commit()
        mem.db.close()
        self.server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), QuietHandler)
        self.server.path = self.path
        self.server.encoder = None
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()

    def tearDown(self):
        self.server.shutdown()
        self.server.server_close()
        self.thread.join(timeout=2)
        self.tmp.cleanup()

    def post(self, host):
        conn = http.client.HTTPConnection("127.0.0.1", self.server.server_port, timeout=5)
        try:
            conn.request("POST", "/api", json.dumps({"op": "state"}),
                         {"Content-Type": "application/json", "Host": host,
                          "Origin": "http://" + host})
            res = conn.getresponse()
            return res.status, res.read()
        finally:
            conn.close()

    def test_state_via_localhost(self):
        host = f"localhost:{self.server.server_port}"
        code, body = self.post(host)
        self.assertEqual(code, 200)
        self.assertIn("memory", json.loads(body))

    def test_sqlite_error_returns_503(self):
        host = f"127.0.0.1:{self.server.server_port}"
        with patch.object(webapp, "dispatch", side_effect=sqlite3.OperationalError("database is locked")):
            code, body = self.post(host)
        self.assertEqual(code, 503)
        self.assertIn("数据库", json.loads(body)["error"])
