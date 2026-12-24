"""Model connections, against a pretend service on this computer. No real service is called."""
import json
import os
import stat
import sys
import tempfile
import threading
import unittest
from unittest import mock
from http.server import BaseHTTPRequestHandler, HTTPServer

TMP = tempfile.TemporaryDirectory()
os.environ.setdefault("AICHESS_DATA", TMP.name)
os.environ["AICHESS_CONFIG"] = os.path.join(TMP.name, "conf", "settings.json")
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from aichess import providers, settings  # noqa: E402
from aichess.backend import Live  # noqa: E402

SCHEMA = {"type": "object", "properties": {"n": {"type": "number", "maximum": 10}, "w": {"type": "string", "enum": ["a", "b"]}},
          "required": ["n", "w"]}
GOOD = '{"n": 3, "w": "a"}'


class Pretend(BaseHTTPRequestHandler):
    script, seen = [], []

    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        self.seen.append((self.path, dict(self.headers), body))
        code, text = self.script.pop(0)
        if self.path.endswith("/messages"):
            out = {"content": [{"type": "text", "text": text}], "stop_reason": "end_turn"}
        else:
            out = {"choices": [{"message": {"content": text}}]}
        self.send_response(code)
        if code == 307:
            self.send_header("Location", "http://localhost:1/steal")
        self.end_headers()
        self.wfile.write(json.dumps(out if code == 200 else {"error": {"message": text}}).encode())

    def log_message(self, *a):
        pass


class Models(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.srv = HTTPServer(("127.0.0.1", 0), Pretend)
        threading.Thread(target=cls.srv.serve_forever, daemon=True).start()
        cls.url = "http://localhost:%d/v1" % cls.srv.server_port

    @classmethod
    def tearDownClass(cls):
        cls.srv.shutdown()
        cls.srv.server_close()

    def ask(self, *script, kind="openai", key="k-123"):
        Pretend.script[:], Pretend.seen[:] = list(script), []
        c = {"id": "other", "name": "Pretend", "kind": kind, "url": self.url, "key": key}
        return providers.ask(c, "m", "sys", "hello", SCHEMA)[0]

    def test_openai_style(self):
        self.assertEqual(self.ask((200, GOOD)), {"n": 3, "w": "a"})
        path, head, body = Pretend.seen[0]
        self.assertEqual((path, head["Authorization"]), ("/v1/chat/completions", "Bearer k-123"))
        s = body["response_format"]["json_schema"]["schema"]
        self.assertEqual((s["additionalProperties"], "maximum" in s["properties"]["n"]), (False, False))

    def test_anthropic_style(self):
        self.assertEqual(self.ask((200, GOOD), kind="anthropic")["w"], "a")
        path, head, body = Pretend.seen[0]
        self.assertEqual((path, {k.lower(): v for k, v in head.items()}["x-api-key"]), ("/v1/messages", "k-123"))
        self.assertEqual(body["output_config"]["format"]["type"], "json_schema")

    def test_small_model_habits(self):
        self.assertEqual(self.ask((400, "no schemas"), (200, "<think>{}</think>Sure!\n```json\n%s\n```" % GOOD))["n"], 3)
        self.assertNotIn("response_format", Pretend.seen[1][2])
        self.assertEqual(self.ask((200, '{"n": 3, "w": "z"}'), (200, GOOD))["w"], "a")  # one retry
        with self.assertRaises(providers.ProviderError):
            self.ask((200, "no idea"), (200, "still no idea"))

    def test_errors_never_show_the_key(self):
        for code in (401, 307, 500):
            with self.assertRaises(providers.ProviderError) as e:
                self.ask((code, "bad"))
            self.assertNotIn("k-123", str(e.exception))
            self.assertEqual(len(Pretend.seen), 1)

    def test_settings_are_private(self):
        settings.set_connection("other", "https://example.com/v1/", "secret-key")
        self.assertEqual(stat.S_IMODE(os.stat(settings.FILE).st_mode), 0o600)
        self.assertNotIn("secret-key", json.dumps(settings.view()))
        self.assertEqual(settings.connection("other")["key"], "secret-key")
        settings.set_connection("other", "https://elsewhere.com/v1")
        self.assertEqual(settings.connection("other")["key"], "")  # a key never follows to a new address
        for bad in ("http://example.com/v1", "file:///etc/passwd", "https://u:p@x.com"):
            self.assertRaises(ValueError, settings.set_connection, "other", bad)

    def test_codex(self):
        """A stand-in for the real program, which prints events and writes its last message to a file."""
        with tempfile.TemporaryDirectory() as t:
            fake = os.path.join(t, "codex")
            with open(fake, "w") as f:
                f.write("""#!%s
import json, os, sys
a = sys.argv
if a[1:] == ["login", "status"]: sys.exit(0)
json.dump({"args": a, "in": sys.stdin.read(), "schema": json.load(open(a[a.index("--output-schema") + 1]))}, open(os.path.join(os.path.dirname(a[0]), "seen"), "w"))
print(json.dumps({"type": "item.completed", "item": {"type": os.environ.get("FAKE_ITEM", "agent_message")}}))
open(a[a.index("--output-last-message") + 1], "w").write('%s')
""" % (sys.executable, GOOD))
            os.chmod(fake, 0o755)
            c = {"id": "codex", "name": "Codex", "kind": "codex", "url": "", "key": ""}
            with mock.patch.dict(os.environ, {"PATH": t + ":" + os.environ["PATH"]}):
                providers._codex_ready.cache_clear()
                self.assertTrue(providers.codex_ready())
                self.assertEqual(providers.ask(c, "default", "sys", "hello", SCHEMA)[0], {"n": 3, "w": "a"})
                with open(os.path.join(t, "seen")) as f:
                    seen = json.load(f)
                self.assertEqual((seen["in"], "--model" in seen["args"], seen["schema"]["additionalProperties"]), ("RULES\nsys\n\nEND OF THE RULES\n\nhello", False, False))
                self.assertIn("features.shell_tool=false", seen["args"])
                with mock.patch.dict(os.environ, {"FAKE_ITEM": "command_execution"}), self.assertRaisesRegex(providers.ProviderError, "by itself"):
                    providers.ask(c, "x", "sys", "hello", SCHEMA)
            providers._codex_ready.cache_clear()
        self.assertEqual(settings.label({"connection": "codex", "model": "default"}), "codex:default")  # never mistaken for a Claude model

    def test_roles(self):
        settings.set_roles({"pawn": {"connection": "ollama", "model": "llama3.1"}})
        b = Live()
        self.assertEqual((b.models["pawn"], b.models["player"]), ("ollama:llama3.1", "claude-opus-5-6"))
        self.assertNotIn("http", json.dumps(b.setup))
        settings.reset_roles()
        self.assertRaises(ValueError, settings.set_roles, {"pawn": {"connection": "ollama", "model": "--flag"}})


class Usage(unittest.TestCase):
    """What the calls used is read from every service's own words, and ends up in the game."""
    def test_each_service(self):
        c = {"id": "x", "name": "x", "kind": "openai", "url": "http://x", "key": "k", "env": None}
        a = {"content": [{"type": "text", "text": GOOD}], "usage": {"input_tokens": 5, "cache_read_input_tokens": 80, "cache_creation_input_tokens": 15, "output_tokens": 7}}
        o = {"choices": [{"message": {"content": GOOD}}], "usage": {"prompt_tokens": 100, "completion_tokens": 7, "prompt_tokens_details": {"cached_tokens": 80}}}
        none = {"choices": [{"message": {"content": GOOD}}]}
        for kind, body, want in (("anthropic", a, (100, 7, 80)), ("openai", o, (100, 7, 80)), ("openai", none, (0, 0, 0))):
            with mock.patch.object(providers, "send", lambda *_: (200, json.dumps(body).encode())):
                u = providers.ask(dict(c, kind=kind), "m", "s", "p", SCHEMA)[1]
            self.assertEqual((u["read"], u["wrote"], u["cached"], u["tries"]), want + (1,), kind)

    def test_a_game_adds_up(self):
        from aichess.backend import Mock
        from aichess.game import Game

        class Counted(Mock):
            def ask(self, role, *a, **k):
                return super().ask(role, *a, **k)[0], {"read": 100, "wrote": 10, "cached": 50, "usd": .01, "window": 1000, "tries": 1}
        g = Game.new(Counted(0, 1), judge="computer", sync=True)
        g.go()
        while g.s["status"].startswith("awaiting"):
            {"awaiting_answer": lambda: g.answer("x"), "awaiting_approval": lambda: g.approve(True), "awaiting_rating": lambda: g.rate("clear")}[g.s["status"]]()
        self.assertEqual(g.s["status"], "checkmate")
        u = g.s["use"]
        calls = sum(x["calls"] for x in u["roles"].values())
        self.assertEqual(sum(u["moves"].values()), 110 * calls)
        self.assertEqual(u["context"], {"read": 100, "window": 1000})
        self.assertAlmostEqual(g.s["cost"], .01 * calls, 4)
        self.assertEqual(g.s["result"]["tokens"], 110 * (calls - u["roles"]["advisor"]["calls"]))
        self.assertEqual(g.s["result"]["tips"], [])


if __name__ == "__main__":
    unittest.main()
