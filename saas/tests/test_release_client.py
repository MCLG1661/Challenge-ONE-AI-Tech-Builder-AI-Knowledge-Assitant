import unittest
from unittest.mock import Mock
from saas.release_client import ReleaseClient, validate_release_settings, configured_reconciler
from saas.auth_client import ApiError

REF="a"*20
BASE={"KA_ENVIRONMENT":"production","KA_PRODUCTION_ENABLED":"true",
      "KA_COMMERCIAL_HOST_AUTHORIZED":"true","KA_PRODUCTION_PROJECT_REF":REF,"SUPABASE_URL":f"https://{REF}.supabase.co"}
FACTOR="00000000-0000-4000-8000-000000000001"
CHALLENGE="00000000-0000-4000-8000-000000000002"

def setting(values):
    return lambda k:values.get(k,"")

class ReleaseTests(unittest.TestCase):
    def test_explicit_release_and_no_paid_provider_features(self):
        self.assertEqual(validate_release_settings(setting({"KA_STAGING_ENABLED":"true"})),"development")
        self.assertEqual(validate_release_settings(setting(BASE)),"production")
        for changes in ({"KA_PRODUCTION_ENABLED":"false"},{"KA_COMMERCIAL_HOST_AUTHORIZED":"false"},{"SUPABASE_URL":"https://other.supabase.co"},
                        {"KA_GEMINI_ENABLED":"true"},{"KA_ORIGINALS_ENABLED":"true"}):
            self.assertIsNone(validate_release_settings(setting(dict(BASE,**changes))))

    def test_separate_payment_authorization(self):
        cfg={"KA_ASAAS_RECONCILIATION_ENABLED":"true","KA_ASAAS_ENV":"sandbox",
             "KA_ASAAS_API_KEY":"fixture-sandbox-only-secret"}
        self.assertEqual(configured_reconciler(setting(cfg),"development").mode,"sandbox")
        self.assertIsNone(configured_reconciler(setting(cfg),"production"))
        cfg.update(KA_ASAAS_ENV="production",KA_ASAAS_PRODUCTION_API_KEY="fixture-production-only-secret")
        self.assertIsNone(configured_reconciler(setting(cfg),"production"))
        cfg["KA_ASAAS_PRODUCTION_AUTHORIZED"]="true"
        self.assertEqual(configured_reconciler(setting(cfg),"production").mode,"production")
        self.assertIsNone(configured_reconciler(setting(cfg),"development"))

    def test_mfa_enroll_and_verify(self):
        c=ReleaseClient("https://example.supabase.co","sb_publishable_test")
        c._call=Mock(side_effect=[{"id":FACTOR,"totp":{"secret":"A"*32}},
                                  {"id":CHALLENGE},{"access_token":"abc.def.ghi"}])
        self.assertEqual(c.enroll_totp("jwt"),(FACTOR,"A"*32))
        self.assertEqual(c.verify_totp("jwt",FACTOR,"123456"),"abc.def.ghi")
        self.assertEqual(c._call.call_args_list[-1].kwargs["body"],{"challenge_id":CHALLENGE,"code":"123456"})
        with self.assertRaises(ApiError): c.verify_totp("jwt","../fake","123456")

    def test_release_rpc_validation(self):
        c=ReleaseClient("https://example.supabase.co","sb_publishable_test")
        c._rpc=Mock(return_value="production")
        self.assertEqual(c.release_state("jwt"),"production")
        c._rpc.return_value={"production":True}
        with self.assertRaises(ApiError): c.release_state("jwt")
