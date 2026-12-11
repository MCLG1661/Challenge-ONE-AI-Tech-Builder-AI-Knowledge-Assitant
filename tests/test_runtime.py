import json
import tempfile
import threading
import unittest
from pathlib import Path
from urllib.request import urlopen, Request
from wsgiref.simple_server import make_server
from prime_knowledge.runtime import build_app
from prime_knowledge.auth import TokenAuth
from prime_knowledge.governance import Governance

class RuntimeTests(unittest.TestCase):
    def test_http_roundtrip(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)
            Governance(p/"access.db").bootstrap("A","alice")
            token=TokenAuth(p/"auth.db").issue("alice")
            app=build_app(p,lambda q,t:[.9]*len(t),
                lambda p:json.dumps({"answer":"policy","citations":[1]}),.5)
            with make_server("127.0.0.1",0,app) as server:
                thread=threading.Thread(target=server.serve_forever,daemon=True)
                thread.start()
                try:
                    base="http://127.0.0.1:"+str(server.server_port)
                    with urlopen(base,timeout=5) as response:
                        self.assertIn("Prime Knowledge Intelligence",response.read().decode())
                        self.assertEqual(response.headers["Cache-Control"],"no-store")
                    def post(path,data):
                        req=Request(base+path,json.dumps(data).encode(),
                            {"Authorization":"Bearer "+token,"Content-Type":"application/json"})
                        with urlopen(req,timeout=5) as response:
                            return json.load(response)
                    self.assertIn("id",post("/documents",{"project":"A","name":"manual","chunks":["policy"]}))
                    self.assertEqual(post("/ask",{"project":"A","question":"policy?"})["status"],"answered")
                finally:
                    server.shutdown()
                    thread.join(timeout=5)
