"""Offline fixtures: no Asaas credentials, real payments or live accounts."""
import json
import unittest
from decimal import Decimal
from io import BytesIO
from unittest.mock import Mock
from urllib.error import URLError

from saas.asaas_reconciliation import (AsaasReconciler, ReconciliationError,
                                        account_reference, validate_receipt,
                                        reconcile_and_activate)
from saas.auth_client import ApiError, NoRedirect

ACCOUNT = "729012f1-6f0e-45e5-992b-111111111111"
OTHER = "729012f1-6f0e-45e5-992b-222222222222"
PAYMENT = "pay_fixture_123"
KEY = "fixture-only-not-a-real-secret"
PRICE = 3990


def payment(**changes):
    return {"id": PAYMENT, "status": "RECEIVED", "deleted": False,
            "value": Decimal("39.90"), "externalReference": account_reference(ACCOUNT),
            "description": "Starter", "refunds": [], **changes}


class Response(BytesIO):
    status = 200


class AsaasTests(unittest.TestCase):
    def test_received_exact_reference_and_amount(self):
        receipt = validate_receipt(payment(), PAYMENT, ACCOUNT, PRICE)
        self.assertEqual((receipt.payment_id, receipt.amount_cents), (PAYMENT, PRICE))

    def test_dashboard_description_fallback(self):
        result = validate_receipt(payment(externalReference=None, description=account_reference(ACCOUNT)),
                                  PAYMENT, ACCOUNT, PRICE)
        self.assertEqual(result.amount_cents, PRICE)

    def test_reject_wrong_account_product_or_conflicting_reference(self):
        for payload in (payment(externalReference=account_reference(OTHER)),
                        payment(externalReference="CareerCompass Pro", description=account_reference(ACCOUNT)),
                        payment(externalReference=None, description="CareerCompass Pro")):
            with self.subTest(payload=payload), self.assertRaisesRegex(ReconciliationError,"Asaas reconciliation failed"):
                validate_receipt(payload, PAYMENT, ACCOUNT, PRICE)

    def test_reject_unsettled_refunded_deleted_or_subscription(self):
        for changes in ({"status":"PENDING"}, {"status":"CONFIRMED"}, {"status":"REFUNDED"},
                        {"deleted":True}, {"deleted":None}, {"refunds":[{"id":"fixture"}]},
                        {"subscription":"sub_other_project"}, {"installment":"ins_other_project"}):
            with self.subTest(changes=changes), self.assertRaises(ReconciliationError):
                validate_receipt(payment(**changes), PAYMENT, ACCOUNT, PRICE)

    def test_amount_and_identifier_fail_closed(self):
        for value in (Decimal("39.89"), Decimal("39.901"), Decimal("NaN"), "39.90", True, None):
            with self.subTest(value=value), self.assertRaises(ReconciliationError):
                validate_receipt(payment(value=value), PAYMENT, ACCOUNT, PRICE)
        for invalid in ("../payment", "pay_test?x=key", "pay_", None):
            with self.subTest(invalid=invalid), self.assertRaises(ReconciliationError):
                validate_receipt(payment(), invalid, ACCOUNT, PRICE)
        with self.assertRaises(ReconciliationError):
            validate_receipt(payment(id="pay_other"), PAYMENT, ACCOUNT, PRICE)

    def test_fixed_sandbox_get_and_no_redirect(self):
        opener = Mock()
        payload = payment(value=39.9)
        opener.open.return_value = Response(json.dumps(payload).encode())
        client = AsaasReconciler("sandbox", KEY, opener)
        self.assertEqual(client.verify(PAYMENT, ACCOUNT, PRICE).amount_cents, PRICE)
        request = opener.open.call_args.args[0]
        self.assertEqual(request.full_url, "https://api-sandbox.asaas.com/v3/payments/"+PAYMENT)
        self.assertEqual(request.get_method(), "GET")
        self.assertEqual(request.get_header("Access_token"), KEY)
        self.assertIsNone(request.data)
        self.assertIsNone(NoRedirect().redirect_request(None,None,302,"","", "https://example.com"))

    def test_provider_error_does_not_leak_details(self):
        opener = Mock()
        opener.open.side_effect = URLError("secret provider payload")
        with self.assertRaises(ReconciliationError) as err:
            AsaasReconciler("sandbox", KEY, opener).verify(PAYMENT, ACCOUNT, PRICE)
        self.assertEqual(err.exception.code, "provider")
        self.assertNotIn("secret", str(err.exception))

    def test_config_fail_closed(self):
        for mode, key in (("other",KEY),("sandbox",""),("sandbox","\n"+KEY)):
            with self.assertRaises(ReconciliationError):
                AsaasReconciler(mode,key)

    def test_bad_payment_never_activates(self):
        db, provider = Mock(), Mock()
        db.is_admin.return_value = True
        provider.verify.side_effect = ReconciliationError("account")
        with self.assertRaises(ReconciliationError):
            reconcile_and_activate(db,provider,"jwt",ACCOUNT,PAYMENT,PRICE)
        db.activate_paid.assert_not_called()
        db.is_admin.return_value = False
        provider.verify.reset_mock()
        with self.assertRaises(ApiError):
            reconcile_and_activate(db,provider,"jwt",ACCOUNT,PAYMENT,PRICE)
        provider.verify.assert_not_called()

    def test_verified_payment_uses_ledger(self):
        db, provider = Mock(), Mock()
        db.is_admin.return_value = True
        provider.verify.return_value = validate_receipt(payment(), PAYMENT, ACCOUNT, PRICE)
        db.activate_paid.return_value = True
        self.assertTrue(reconcile_and_activate(db,provider,"jwt",ACCOUNT,PAYMENT,PRICE))
        db.activate_paid.assert_called_once_with("jwt",ACCOUNT,PAYMENT,PRICE)


if __name__ == "__main__":
    unittest.main()
