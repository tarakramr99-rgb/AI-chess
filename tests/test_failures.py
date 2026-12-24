"""Everything that can go wrong with an AI service, a key or a player's input: python3 -m unittest tests.test_failures"""
import http.server
import json
import os
import socket
import sys
import tempfile
import threading
import time
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
TMP = tempfile.TemporaryDirectory()
os.environ.setdefault("AICHESS_DATA", TMP.name)
os.environ.setdefault("AICHESS_CONFIG", os.path.join(TMP.name, "settings.json"))
from aichess import providers, server, settings, store  # noqa: E402
from aichess.backend import BackendError, Live, Mock  # noqa: E402
from aichess.game import IllegalMove  # noqa: E402

KEY = "my-very-own-key-123456"
SCHEMA = {"type": "object", "properties": {"ok": {"type": "boolean"}}, "required": ["ok"]}
WAYS = {  # what the service does -> words the player must read
    "401": "paste a new key", "402": "Add credit", "403": "paste a new key", "404": "Check the model name", "413": "too much text", "429": "too many requests",
    "500": "not your fault", "529": "not your fault", "504": "Timed out", "400": "didn't accept", "badkey": "paste a new key", "poor": "Add credit", "302": "another address", "418": "didn't accept",
    "slow": "Timed out", "hangup": "can't be reached", "html": "unreadable", "empty": "unreadable", "list": "unreadable", "null": "unreadable", "odd": "unexpected reply",
    "chat": "usable answer", "wrong": "usable answer", "deep": "usable answer", "cut": "can't be reached|unreadable"}


class Service(http.server.BaseHTTPRequestHandler):
    way = "fine"

    def log_message(self, *a):
        pass

    def do_POST(self):
        self.rfile.read(int(self.headers["Content-Length"]))
        w, code, extra = self.way, 200, 0
        texts = {"chat": "Sure! I would love to help.", "wrong": '{"ok": "maybe"}', "deep": '{"a":' * 50_000}
        if w == "hangup":
            return self.connection.shutdown(socket.SHUT_RDWR)
        if w == "slow":
            time.sleep(1.2)
        if w.isdigit():
            code, body = int(w), json.dumps({"error": {"message": "no %s here" % KEY}})
        elif w == "badkey":  # as Gemini says it
            code, body = 400, json.dumps([{"error": {"code": 400, "message": "Please pass a valid API key"}}])
        elif w == "poor":  # as Anthropic says it
            code, body = 400, json.dumps({"error": {"message": "Your credit balance is too low"}})
        elif w in ("html", "empty", "list", "null"):
            body = {"html": "<html>Sign in to the hotel Wi-Fi</html>", "empty": "", "list": "[]", "null": "null"}[w]
        elif w == "odd":
            body = json.dumps({"content": [None], "choices": [{"message": None}], "usage": 5})
        else:
            t = texts.get(w, '{"ok": true}')
            body = json.dumps({"content": [{"type": "text", "text": t}], "choices": [{"message": {"content": t}}]})
            body, extra = (body[:-20], 20) if w == "cut" else (body, 0)
        try:
            self.send_response(code)
            if code == 302:
                self.send_header("Location", "https://example.com/")
            self.send_header("Content-Length", str(len(body.encode()) + extra))
            self.end_headers()
            self.wfile.write(body.encode())
        except OSError:
            pass


class Failures(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Service)
        threading.Thread(target=cls.srv.serve_forever, daemon=True).start()
        cls.url = "http://127.0.0.1:%d" % cls.srv.server_port

    @classmethod
    def tearDownClass(cls):
        cls.srv.shutdown()
        cls.srv.server_close()

    def setUp(self):
        self.saved, settings.FILE = settings.FILE, os.path.join(TMP.name, "failures-%d.json" % time.monotonic_ns())
        self.back, server.BACKEND = server.BACKEND, Mock()

    def tearDown(self):
        settings.FILE, server.BACKEND, Service.way = self.saved, self.back, "fine"

    def test_every_failure_is_explained(self):
        old, providers.TIMEOUT = providers.TIMEOUT, .6
        try:
            for kind in ("anthropic", "openai"):
                c = {"id": "other", "kind": kind, "name": "The service", "url": self.url, "key": KEY}
                Service.way = "fine"
                self.assertEqual(providers.ask(c, "m", "s", "p", SCHEMA)[0], {"ok": True})
                for way, words in WAYS.items():
                    with self.subTest(kind=kind, way=way):
                        Service.way = way
                        with self.assertRaises(providers.ProviderError) as e:
                            providers.ask(c, "m", "s", "p", SCHEMA)
                        self.assertRegex(str(e.exception), words)
                        self.assertNotIn(KEY, str(e.exception))
                        self.assertLess(len(str(e.exception)), 600)
            c["url"] = "http://127.0.0.1:9"  # nothing listens there
            self.assertRaisesRegex(providers.ProviderError, "Is it running", providers.ask, c, "m", "s", "p", SCHEMA)
        finally:
            providers.TIMEOUT = old

    def test_a_game_survives_a_failure(self):
        """The key is refused, the player repairs the setup, and the same game goes on."""
        settings.set_connection("other", url=self.url, key=KEY)
        settings.set_roles({r: {"connection": "other", "model": "m"} for r in settings.ROLES})
        Service.way, server.BACKEND = "401", Live()
        s = server.act("/api/new", {"problem": "titanic", "player": "Kim", "level": "beginner"})
        end = time.time() + 20
        while server.get(s["id"]).s["status"] == "thinking" and time.time() < end:
            time.sleep(.05)
        g = server.get(s["id"])
        self.assertEqual(g.s["status"], "error")
        self.assertIn("paste a new key", g.s["error"])
        for d, _, files in os.walk(os.environ["AICHESS_DATA"]):
            for n in files:
                with open(os.path.join(d, n), "rb") as f:
                    self.assertNotIn(KEY.encode(), f.read() if not n.startswith("failures-") else b"")
        settings.set_roles({r: {"connection": "other", "model": "better"} for r in settings.ROLES})
        server.act("/api/retry", {"id": s["id"]})
        while server.get(s["id"]).s["status"] == "thinking" and time.time() < end:
            time.sleep(.05)
        self.assertEqual(server.get(s["id"]).backend.setup["player"]["model"], "better", "a new line-up counts for the next try")

    def test_pasted_keys_are_tidied_and_checked(self):
        for text in (' "sk-ant-abc123def" ', "Bearer sk-ant-abc123def", "ANTHROPIC_API_KEY=sk-ant-abc123def", "export ANTHROPIC_API_KEY='sk-ant-abc123def'\n"):
            settings.set_connection("anthropic", key=text)
            self.assertEqual(settings.connection("anthropic")["key"], "sk-ant-abc123def")
        for cid, key in (("openai", "sk-ant-abc123def"), ("anthropic", "AIzaSyabc"), ("gemini", "sk-or-v1-abc"), ("openai", "my key is abc"), ("openai", "ключ"), ("openai", "x" * 501)):
            self.assertRaises(ValueError, settings.set_connection, cid, key=key)
        self.assertRaisesRegex(ValueError, "https", settings.set_connection, "other", url="http://example.com/v1")
        self.assertRaisesRegex(ValueError, "field for the key", settings.set_connection, "other", url="https://example.com/sk-ant-" + "a1B2" * 8)
        self.assertRaisesRegex(ValueError, "not a model name", server.act, "/api/setup/roles", {"roles": {"player": {"connection": "anthropic", "model": "sk-ant-" + "a1B2" * 8}}})
        self.assertNotIn("abc123def", json.dumps(server.setup()))

    def test_a_saved_key_typed_anywhere_is_removed(self):
        settings.set_connection("other", url="https://example.com/v1", key=KEY)
        s = server.act("/api/new", {"problem": "titanic", "player": KEY, "level": "beginner"})
        self.assertNotIn(KEY, json.dumps(s))

    def test_damaged_files_are_put_aside(self):
        p = store.path("odd.json")
        for text in ("", "[1, 2]", "3", '{"a": ', "null"):
            with open(p, "w") as f:
                f.write(text)
            self.assertIsNone(store.read(p, None))
            self.assertFalse(os.path.exists(p))
        old = settings.FILE
        try:
            settings.FILE = store.path("odd-settings.json")
            for text in ("[1, 2]", '{"connections": 3, "roles": {"player": 1}, "sharing": []}'):
                with open(settings.FILE, "w") as f:
                    f.write(text)
                self.assertEqual(settings.load(), {"connections": {}, "roles": {}, "sharing": {}})
                self.assertTrue(settings.view())
        finally:
            settings.FILE = old

    def test_no_input_breaks_the_server(self):
        """Wrong, huge, empty and strange values for every action: always a clear message, never a crash."""
        s = server.act("/api/new", {"problem": "titanic", "player": "Kim", "level": "beginner"})
        strange = [None, "", " ", "\0", "\ud800", "😀" * 50, "x" * 100_000, "../../etc", "<img src=x onerror=alert(1)>", "'; DROP TABLE games;--", "$(rm -rf ~)", "%s%n", -1, 10 ** 30, 1.5, float("inf"), True, [], {}, [[]], {"a": None}]
        fields = ("text", "answer", "comment", "option", "ok", "met", "move", "rating", "player", "level", "problem", "model", "why", "roles", "on", "url", "key", "rules", "prompts",
                  "wish", "source", "goal", "points", "checks", "question", "helped", "wasted", "games", "minutes", "cost", "parallel", "models", "stop", "next_piece", "piece", "custom", "title", "tools", "protected")
        paths = ("answer", "approve", "rate", "confused", "rewind", "retry", "stop", "recap", "teach", "feedback", "hint", "direct", "new", "rules", "plan", "project", "state",
                 "setup/connection", "setup/roles", "setup/sharing", "setup/test", "setup/recommended", "nothing")
        bad, old = [], server.project.plan
        for p in paths:
            for v in strange:
                body = {k: v for k in fields}
                for b in (dict(body, id=s["id"]), dict(body, id=v)):
                    if p == "setup/test":
                        b["id"] = v
                    try:
                        json.dumps(server.act("/api/" + p, b))
                    except (ValueError, IllegalMove, BackendError, KeyError if p == "nothing" else ValueError):
                        pass
                    except Exception as e:
                        bad.append((p, repr(v)[:30], repr(e)[:120]))
        self.assertEqual(server.project.plan, old)
        self.maxDiff = None
        self.assertEqual(sorted({(p, e) for p, v, e in bad}), [])
        self.assertEqual(server.act("/api/new", {"problem": "titanic", "player": "Kim", "level": "beginner"})["problem"], "titanic", "the game still works")


if __name__ == "__main__":
    unittest.main()
