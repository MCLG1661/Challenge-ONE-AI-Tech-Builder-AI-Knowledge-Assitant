import hashlib
import unittest
from unittest.mock import Mock

from saas.auth_client import ApiError
from saas.originals_client import checked_path, persist_original, delete_with_original
from saas.generation_client import guarded_generate

A="00000000-0000-0000-0000-000000000011"
D="00000000-0000-0000-0000-000000000012"
P=A+"/"+D+"/00000000-0000-0000-0000-000000000013"
G="a"*64

class OriginalsTests(unittest.TestCase):
    def setUp(self):
        self.client=Mock()
        self.client.original_reserve.return_value={"path":P,"state":"reserved"}
        self.client.download_original.return_value=b"hello"
        self.digest=hashlib.sha256(b"hello").hexdigest()

    def test_path_scope(self):
        with self.assertRaises(ApiError):
            checked_path(P,D,A)
        with self.assertRaises(ApiError):
            checked_path(P+"/../x",A,D)

    def test_hash_verified_before_confirmation(self):
        self.assertTrue(persist_original(self.client,"token",A,D,b"hello",self.digest))
        self.assertEqual([c[0] for c in self.client.method_calls],
                         ["original_reserve","upload_original","download_original","original_confirm"])

    def test_no_confirm_on_wrong_download(self):
        self.client.download_original.return_value=b"other"
        with self.assertRaises(ApiError):
            persist_original(self.client,"token",A,D,b"hello",self.digest)
        self.client.original_confirm.assert_not_called()

    def test_uncertain_upload_reconciled_by_hash(self):
        self.client.upload_original.side_effect=ApiError()
        self.assertTrue(persist_original(self.client,"token",A,D,b"hello",self.digest))

    def test_stored_original_is_never_overwritten(self):
        self.client.original_reserve.return_value={"path":P,"state":"stored"}
        self.assertTrue(persist_original(self.client,"token",A,D,b"hello",self.digest))
        self.client.upload_original.assert_not_called()

    def test_delete_cannot_bypass_confirmation(self):
        self.client.original_begin_delete.return_value=P
        self.client.original_complete_delete.side_effect=ApiError()
        with self.assertRaises(ApiError):
            delete_with_original(self.client,"token",A,D)
        self.client.delete_document.assert_not_called()

class GenerationTests(unittest.TestCase):
    def setUp(self):
        self.client=Mock()
        self.client.generation_reserve.return_value={"question":"database question",
                   "chunks":[[D,"name.txt",0,"database source",None]]}
        self.provider=Mock(return_value="Answer [1]")

    def call(self, consent=True, gate=G, key="test-only"):
        return guarded_generate(self.client,"token",A,D,gate,key,consent,self.provider,True)

    def test_without_consent_no_reservation_or_provider(self):
        with self.assertRaises(ApiError): self.call(consent=False)
        self.client.generation_reserve.assert_not_called()
        self.provider.assert_not_called()

    def test_missing_server_secret_no_provider(self):
        with self.assertRaises(ApiError): self.call(gate="")
        self.provider.assert_not_called()

    def test_denied_reservation_no_provider(self):
        self.client.generation_reserve.side_effect=ApiError()
        with self.assertRaises(ApiError): self.call()
        self.provider.assert_not_called()

    def test_provider_gets_only_reserved_database_sources(self):
        self.assertEqual(self.call(),"Answer [1]")
        self.provider.assert_called_once_with("test-only","database question",
                    [[D,"name.txt",0,"database source",None]],True)
        self.client.generation_finish.assert_called_once_with("token",A,D,G,"Answer [1]")

    def test_invalid_reference_is_failed_attempt(self):
        self.provider.return_value="Answer [2]"
        with self.assertRaises(ApiError): self.call()
        self.client.generation_finish.assert_called_once_with("token",A,D,G,None,failed=True)

    def test_provider_failure_is_failed_attempt(self):
        self.provider.side_effect=RuntimeError("must not leak")
        with self.assertRaises(ApiError): self.call()
        self.client.generation_finish.assert_called_once_with("token",A,D,G,None,failed=True)

    def test_completion_denial_never_returns_answer(self):
        self.client.generation_finish.side_effect=ApiError()
        with self.assertRaises(ApiError): self.call()
