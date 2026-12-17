import hashlib
import unittest
from saas.auth_client import ApiError
from saas.workspace_client import prepare_upload, local_query


class File:
    name = "example.pdf"
    def getvalue(self):
        return b"synthetic file"


class Client:
    def __init__(self):
        self.events = []
        self.allowed = True
        self.records = [{"chunk_id":"chunk-a","document_id":"doc-a","sha256":"a"*64,
                         "name":"file.pdf","ordinal":1,"page":3,"content":"synthetic evidence"}]
    def reserve(self, token, account, request, question):
        self.events.append(("reserve",token,account,request,question))
        return self.allowed
    def library(self, token, account):
        self.events.append(("library",token,account))
        return self.records
    def finish(self, token, account, request, ids, failed=False):
        self.events.append(("finish",token,account,request,ids,failed))
        return [{"chunk_id":cid} for cid in ids]


class WorkspaceTests(unittest.TestCase):
    def test_prepare_uses_fresh_document_rows(self):
        f = File()
        digest = hashlib.sha256(f.getvalue()).hexdigest()
        def add(files, rows):
            self.assertEqual(rows, [])
            self.assertEqual(files, [f])
            return [(digest,f.name,1,"excerpt",2)]
        self.assertEqual(prepare_upload(f,add),(f.name,digest,len(f.getvalue()),[{"content":"excerpt","page":2}]))

    def test_reject_path_and_unsupported_file(self):
        for value in ("../evil.pdf","bad.exe","evil\\file.pdf"):
            f=File()
            f.name=value
            with self.assertRaises(ValueError):
                prepare_upload(f,lambda *_: self.fail())

    def test_reject_mismatched_parser_hash(self):
        with self.assertRaises(ValueError):
            prepare_upload(File(),lambda *_:[("fake","example.pdf",1,"excerpt",None)])

    def test_reserve_before_retrieval_and_no_shared_vectors(self):
        c=Client()
        def retrieve(question, rows, vectors):
            self.assertEqual(c.events[0][0],"reserve")
            self.assertEqual(c.events[1][0],"library")
            self.assertIsNone(vectors)
            return rows,None,True
        selected, semantic=local_query(c,"token","A","query",retrieve,"req")
        self.assertTrue(semantic)
        self.assertEqual(selected,c.records)
        self.assertEqual(c.events[-1],("finish","token","A","req",["chunk-a"],False))

    def test_denied_reservation_never_reads_library(self):
        c=Client(); c.allowed=False
        with self.assertRaises(ApiError):
            local_query(c,"token","A","query",lambda *_: self.fail(),"req")
        self.assertEqual([e[0] for e in c.events],["reserve"])

    def test_foreign_retrieval_result_rejected(self):
        c=Client()
        with self.assertRaises(ApiError):
            local_query(c,"token","A","query",lambda *_: ([("other","file",1,"text",None)],None,True),"req")
        self.assertEqual(c.events[-1],("finish","token","A","req",[],True))

    def test_failure_records_charged_attempt(self):
        c=Client()
        def fail(*_):
            raise RuntimeError("private error")
        with self.assertRaises(ApiError) as err:
            local_query(c,"token","A","query",fail,"req")
        self.assertNotIn("private error",str(err.exception))
        self.assertEqual(c.events[-1],("finish","token","A","req",[],True))

    def test_stale_grant_at_finish_does_not_return_results(self):
        class Blocked(Client):
            def finish(self,*args,**kwargs):
                raise ApiError(403)
        with self.assertRaises(ApiError):
            local_query(Blocked(),"token","A","query",lambda q,rows,v:(rows,None,True),"req")

    def test_no_sources_is_still_accounted(self):
        c=Client()
        selected, semantic=local_query(c,"token","A","query",lambda *_:([],None,False),"req")
        self.assertEqual(selected,[])
        self.assertFalse(semantic)
        self.assertEqual(c.events[-1],("finish","token","A","req",[],False))
