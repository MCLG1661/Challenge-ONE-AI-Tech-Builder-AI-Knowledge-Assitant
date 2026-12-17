import io
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from prime_knowledge.auth import TokenAuth
from prime_knowledge.api import create_app
from prime_knowledge.governance import Governance, GovernedService
from prime_knowledge.store import DocumentStore
from prime_knowledge.memory import OperationalMemory
from prime_knowledge.service import KnowledgeService

class ApiTests(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        p=Path(tmp.name)
        self.auth=TokenAuth(p/"auth.db")
        self.token=self.auth.issue("alice")
        self.other=self.auth.issue("bob")
        g=Governance(p/"access.db")
        g.bootstrap("A","alice")
        self.docs=DocumentStore(p/"docs.db")
        service=KnowledgeService(self.docs,OperationalMemory(p/"mem.db"),
            lambda q,t:[.9]*len(t),lambda p:json.dumps({"answer":"ok","citations":[1]}))
        self.app=create_app(self.auth,GovernedService(g,service),min_score=.5,max_body=512)

    def call(self,path,data,token=None):
        raw=json.dumps(data).encode()
        env={"REQUEST_METHOD":"POST","PATH_INFO":path,"CONTENT_TYPE":"application/json",
             "CONTENT_LENGTH":str(len(raw)),"wsgi.input":io.BytesIO(raw)}
        if token:
            env["HTTP_AUTHORIZATION"]="Bearer "+token
        status=[]
        body=b"".join(self.app(env,lambda s,h:status.append(s)))
        return int(status[0].split()[0]),json.loads(body)

    def test_missing_and_invalid_token(self):
        for token in (None,"invalid"):
            self.assertEqual(self.call("/ask",{},token)[0],401)

    def test_cross_project_and_spoof(self):
        data={"project":"A","question":"secret"}
        self.assertEqual(self.call("/ask",data,self.other)[0],403)
        self.assertEqual(self.call("/ask",dict(data,actor="alice"),self.other)[0],400)

    def test_end_to_end(self):
        self.assertEqual(self.call("/documents",{"project":"A","name":"manual","chunks":["policy"]},self.token)[0],200)
        self.assertEqual(self.call("/memory",{"project":"A","kind":"decision","content":"approved","source":"ADR"},self.token)[0],200)
        status,result=self.call("/ask",{"project":"A","question":"policy?"},self.token)
        self.assertEqual(status,200)
        self.assertEqual(result["status"],"answered")
        self.assertEqual(len(result["sources"]),1)

    def test_revoke_and_expire(self):
        self.auth.revoke(self.token)
        self.assertEqual(self.call("/ask",{},self.token)[0],401)
        with patch("prime_knowledge.auth.time.time",return_value=100):
            token=self.auth.issue("alice",ttl=1)
        with patch("prime_knowledge.auth.time.time",return_value=101):
            self.assertEqual(self.call("/ask",{},token)[0],401)

    def test_bounds_and_invalid_data(self):
        self.assertEqual(self.call("/documents",{"project":"A","name":"x","chunks":"bad"},self.token)[0],400)
        self.assertEqual(self.call("/ask",{"project":"A","question":"x"*600},self.token)[0],413)
        self.assertEqual(self.docs.snapshot("A"),[])

    def test_native_upload(self):
        import base64
        data={"project":"A","name":"manual.txt","file":base64.b64encode(b"policy").decode()}
        self.assertEqual(self.call("/upload",data,self.other)[0],403)
        self.assertEqual(self.docs.snapshot("A"),[])
        self.assertEqual(self.call("/upload",data,self.token)[0],200)
        self.assertEqual(self.docs.snapshot("A")[0]["text"],"policy")
        self.assertEqual(self.call("/upload",dict(data,file="!!!"),self.token)[0],400)

    def test_rate_limit(self):
        for _ in range(30):
            self.assertEqual(self.call("/ask",{},self.token)[0],400)
        self.assertEqual(self.call("/ask",{},self.token)[0],429)
        self.assertEqual(self.call("/ask",{},self.other)[0],400)
