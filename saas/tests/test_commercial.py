import unittest
from unittest.mock import Mock
from saas.commercial_client import CommercialClient
from saas.auth_client import ApiError
from saas.generation_client import valid_reference_groups,generation_config_issue

class CommercialTests(unittest.TestCase):
    def setUp(self):
        self.client=CommercialClient("https://example.supabase.co","sb_publishable_test")
        self.client._rpc=Mock()
    def test_status_shapes(self):
        self.client._rpc.return_value={"enabled":False,"price_cents":None}
        self.assertFalse(self.client.commercial_status("jwt")["enabled"])
        self.client._rpc.return_value={"enabled":"false"}
        with self.assertRaises(ApiError): self.client.commercial_status("jwt")
    def test_billing_rpc_narrow(self):
        self.client._rpc.return_value=True
        self.assertTrue(self.client.activate_paid("jwt","account","pay_test",9900))
        self.client._rpc.assert_called_once_with("jwt","ka_admin_activate_paid",{"aid":"account","ref":"pay_test","amount_cents":9900})
    def test_invalid_export_shape_fails_closed(self):
        self.client._rpc.return_value={}
        with self.assertRaises(ApiError): self.client.privacy_export("jwt","queries",0)
    def test_clear_history_requires_numeric_count(self):
        self.client._rpc.return_value=True
        with self.assertRaises(ApiError): self.client.privacy_clear_history("jwt")

    def test_grouped_references_are_bounded(self):
        self.assertTrue(valid_reference_groups("Texto [1, 4]",4))
        self.assertFalse(valid_reference_groups("Texto [1] [2, 9]",4))
        self.assertFalse(valid_reference_groups("Texto [1] [9-10]",4))
    def test_config_diagnostic_redacted(self):
        self.assertEqual(generation_config_issue(False,"",""),"disabled")
        self.assertEqual(generation_config_issue(True,"bad","secret"),"gate")
        self.assertEqual(generation_config_issue(True,"a"*64,"COLE_A_CHAVE"),"key")
        self.assertIsNone(generation_config_issue(True,"a"*64,"test-only"))
