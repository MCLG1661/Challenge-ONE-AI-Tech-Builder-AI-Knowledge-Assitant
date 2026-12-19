"""No credentials, real customers, or provider writes: mock HTTP responses."""
import json
import unittest
from io import BytesIO
from unittest.mock import Mock

from saas.asaas_reconciliation import AsaasReconciler, ReconciliationError, account_reference
from saas.asaas_sandbox_check import check_sandbox, FIXTURE_ACCOUNT, FIXTURE_CUSTOMER
from saas.auth_client import ApiError


class Response(BytesIO):
    status = 200


CUSTOMER = {"id": "cus_fixture", "externalReference": FIXTURE_CUSTOMER,
            "notificationDisabled": True}
PAYMENT = {"id": "pay_fixture", "customer": "cus_fixture", "billingType": "PIX",
           "status": "PENDING", "value": 39.90, "deleted": False,
           "externalReference": account_reference(FIXTURE_ACCOUNT), "refunds": []}
SETTLED = dict(PAYMENT, status="RECEIVED")


def listing(*rows):
    return {"data": list(rows), "hasMore": False}


class SandboxCheckTests(unittest.TestCase):
    def setup_provider(self, *payloads, mode="sandbox"):
        db, opener = Mock(), Mock()
        db.is_admin.return_value = True
        opener.open.side_effect = [Response(json.dumps(p).encode()) for p in payloads]
        return db, opener, AsaasReconciler(mode, "sandbox-fixture-not-a-real-key", opener)

    def test_create_confirm_verify(self):
        db, opener, provider = self.setup_provider(listing(), CUSTOMER, listing(), PAYMENT, SETTLED, SETTLED)
        receipt = check_sandbox(db, provider, "jwt")
        self.assertEqual(receipt.amount_cents, 3990)
        reqs = [call.args[0] for call in opener.open.call_args_list]
        self.assertTrue(all(r.full_url.startswith("https://api-sandbox.asaas.com/v3/") for r in reqs))
        self.assertEqual([r.get_method() for r in reqs], ["GET","POST","GET","POST","POST","GET"])
        self.assertTrue(reqs[-2].full_url.endswith("/sandbox/payment/pay_fixture/confirm"))
        self.assertEqual(json.loads(reqs[3].data)["externalReference"], account_reference(FIXTURE_ACCOUNT))
        self.assertTrue(json.loads(reqs[1].data)["notificationDisabled"])
        db.activate_paid.assert_not_called()

    def test_reuse_received(self):
        db, opener, provider = self.setup_provider(listing(CUSTOMER), listing(SETTLED), SETTLED)
        self.assertEqual(check_sandbox(db, provider, "jwt").payment_id, "pay_fixture")
        self.assertTrue(all(c.args[0].get_method()=="GET" for c in opener.open.call_args_list))

    def test_reject_wrong_customer_or_amount_before_confirmation(self):
        for payment in (dict(PAYMENT, customer="cus_other"),dict(PAYMENT,value=39.89)):
            db, opener, provider = self.setup_provider(listing(CUSTOMER),listing(payment))
            with self.assertRaises(ReconciliationError):
                check_sandbox(db, provider, "jwt")
            self.assertEqual(opener.open.call_count, 2)

    def test_no_admin_or_production(self):
        db, opener, provider = self.setup_provider(mode="production")
        with self.assertRaises(ReconciliationError):
            check_sandbox(db, provider, "jwt")
        db.is_admin.return_value = False
        with self.assertRaises(ApiError):
            check_sandbox(db, provider, "jwt")
        opener.open.assert_not_called()
