"""Sharing with the project, end to end against the real worker code when Node.js is available."""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
import unittest
from unittest import mock

TMP = tempfile.TemporaryDirectory()
os.environ.setdefault("AICHESS_DATA", TMP.name)
os.environ["AICHESS_CONFIG"] = os.path.join(TMP.name, "c", "settings.json")
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [os.path.join(HERE, ".."), HERE]
import share  # noqa: E402
from aichess import cloud, settings  # noqa: E402

SERVER = """
import http from 'node:http';import fs from 'node:fs';import {DatabaseSync} from 'node:sqlite';
import w from %s;const db=new DatabaseSync(':memory:');db.exec(fs.readFileSync(%s,'utf8'));
const DB={prepare:q=>({bind:(...v)=>{const s=db.prepare(q);return{first:async()=>s.get(...v)??null,all:async()=>({results:s.all(...v)}),run:async()=>s.run(...v)}}})};
const srv=http.createServer(async(q,r)=>{const c=[];for await(const x of q)c.push(x);const a=await w.fetch(new Request('http://x'+q.url,{method:q.method,headers:q.headers,body:c.length?Buffer.concat(c):undefined}),{DB,OWNER_TOKEN:'t'.repeat(40)});r.writeHead(a.status);r.end(await a.text())});
srv.listen(0,'127.0.0.1',()=>console.log(srv.address().port));
"""
G = {"id": "20261224-120000-abcd", "problem": "titanic", "player": "player-1", "judge": "human",
     "moves": [{"piece": "pawn", "n": 1}], "result": {"outcome": "checkmate"}}


@unittest.skipUnless(shutil.which("node"), "needs Node.js")
class Cloud(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        src = SERVER % tuple(json.dumps(os.path.join(HERE, "..", "collector", f)) for f in ("worker.js", "schema.sql"))
        f = os.path.join(TMP.name, "s.mjs")
        with open(f, "w") as h:
            h.write(src)
        cls.p = subprocess.Popen(["node", f], stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True)
        cls.url = "http://localhost:" + cls.p.stdout.readline().strip()

    @classmethod
    def tearDownClass(cls):
        cls.p.kill()
        cls.p.wait()
        cls.p.stdout.close()

    def offer(self, url):
        with mock.patch.object(cloud, "collector", lambda: {"url": url, "contact": ""}), \
                mock.patch.object(share, "bundle", lambda ids, own=False: {"format": 1, "games": [dict(G)]}):
            cloud.offer(G["id"])
            for _ in range(50):
                time.sleep(.05)
                v = cloud.view()
                if v["sent"] or v["error"] or not v["on"]:
                    break
            with cloud.BUSY:
                return cloud.view()

    def test_whole_path(self):
        self.assertFalse(cloud.view()["asked"])
        self.assertEqual(self.offer(self.url)["sent"], 0)  # never without a yes
        cloud.choose(False)
        self.assertEqual(self.offer(self.url)["sent"], 0)
        cloud.choose(True)
        v = self.offer("http://localhost:1")  # collector down: the game waits
        self.assertEqual((v["waiting"], v["sent"], bool(v["error"])), (1, 0, True))
        v = self.offer(self.url)
        self.assertEqual((v["waiting"], v["sent"], v["error"]), (0, 1, None))
        with mock.patch.object(cloud, "collector", lambda: {"url": self.url, "contact": ""}), \
                mock.patch.object(share, "ROOT", TMP.name), mock.patch.object(share, "valid", lambda g: True), \
                mock.patch.dict(os.environ, AICHESS_OWNER_TOKEN="t" * 40), mock.patch("builtins.print"):
            share.pull()
            self.assertEqual(os.listdir(os.path.join(TMP.name, "inbox")), [G["id"] + ".json"])
            self.assertEqual((cloud.delete_all(), cloud.view()["sent"]), (0, 0))
        self.assertNotIn("secret", json.dumps(cloud.view()))


if __name__ == "__main__":
    unittest.main()
