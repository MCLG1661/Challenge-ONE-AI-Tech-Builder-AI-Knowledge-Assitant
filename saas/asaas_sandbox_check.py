"""One operator-triggered, sandbox-only acceptance of Asaas settlement.

The fixture is never connected to a customer account or the entitlement ledger.
The same isolated marker is reused after interruptions; no automatic retries.
"""
from datetime import date, timedelta
from decimal import Decimal
import json
import re
from threading import Lock
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request

try:
    from .asaas_reconciliation import (_API_BASES, _payment_id, account_reference,
                                      validate_receipt, ReconciliationError)
    from .auth_client import ApiError
except ImportError:
    from asaas_reconciliation import (_API_BASES, _payment_id, account_reference,
                                     validate_receipt, ReconciliationError)
    from auth_client import ApiError

FIXTURE_ACCOUNT = "00000000-0000-4000-8000-000000000039"
FIXTURE_CUSTOMER = "PRIME-KA-SANDBOX-ACCEPTANCE-V1"
FIXTURE_PRICE = 3990
# The example CPF in the official Asaas customer endpoint documentation.
# It is used ONLY in Sandbox, with no actual customer/contact information.
FIXTURE_CPF = "24971563792"
_LOCK = Lock()


def _request(provider, path, method="GET", body=None):
    if provider.mode != "sandbox" or provider._base != _API_BASES["sandbox"]:
        raise ReconciliationError("configuration")
    headers = {"access_token": provider._key, "Accept": "application/json",
               "User-Agent": "PrimeKnowledgeAssistant/1.0"}
    if body is not None:
        headers["Content-Type"] = "application/json"
    req = Request(_API_BASES["sandbox"] + path, method=method, headers=headers,
                  data=json.dumps(body).encode() if body is not None else None)
    try:
        with provider._opener.open(req, timeout=15) as response:
            if response.status not in (200, 201):
                raise ReconciliationError("sandbox_provider")
            raw = response.read(1_000_001)
        if len(raw) > 1_000_000:
            raise ReconciliationError("sandbox_provider")
        result = json.loads(raw, parse_float=Decimal)
        if not isinstance(result, dict):
            raise ReconciliationError("sandbox_provider")
        return result
    except HTTPError as exc:
        code = exc.code
        exc.close()
        raise ReconciliationError("sandbox_permission" if code in (401, 403)
                                  else "sandbox_provider") from None
    except (URLError, OSError, ValueError, UnicodeError):
        raise ReconciliationError("sandbox_provider") from None


def _find(provider, path, reference, **filters):
    payload = _request(provider, path + "?" + urlencode(
        {"externalReference": reference, "limit": 2, **filters}))
    rows = payload.get("data")
    if (not isinstance(rows, list) or payload.get("hasMore") is not False
            or len(rows) > 1 or any(not isinstance(row, dict) or
                                    row.get("externalReference") != reference for row in rows)):
        raise ReconciliationError("sandbox_fixture")
    return rows[0] if rows else None


def _fixture_customer(provider):
    customer = _find(provider, "/customers", FIXTURE_CUSTOMER)
    if customer is None:
        customer = _request(provider, "/customers", "POST", {
            "name": "Prime Knowledge Assistant - SANDBOX TESTE",
            "cpfCnpj": FIXTURE_CPF,
            "externalReference": FIXTURE_CUSTOMER,
            "notificationDisabled": True,
        })
    cid = customer.get("id")
    if (customer.get("externalReference") != FIXTURE_CUSTOMER
            or not isinstance(cid, str) or not re.fullmatch(r"cus_[A-Za-z0-9_-]{1,100}", cid)
            or customer.get("notificationDisabled") is not True
            or customer.get("deleted") is True
            or any(customer.get(field) for field in ("email", "phone", "mobilePhone", "additionalEmails"))):
        raise ReconciliationError("sandbox_fixture")
    return cid


def check_sandbox(client, provider, token):
    """Simulate one fictitious PIX, then independently verify it. No ledger write."""
    if not client.is_admin(token):
        raise ApiError(403)
    if provider.mode != "sandbox" or provider._base != _API_BASES["sandbox"]:
        raise ReconciliationError("configuration")
    with _LOCK:
        cid = _fixture_customer(provider)
        reference = account_reference(FIXTURE_ACCOUNT)
        payment = _find(provider, "/payments", reference, customer=cid)
        if payment is None:
            payment = _request(provider, "/payments", "POST", {
                "customer": cid, "billingType": "PIX", "value": 39.90,
                "dueDate": (date.today() + timedelta(days=2)).isoformat(),
                "description": reference, "externalReference": reference,
            })
        payment_id = _payment_id(payment.get("id"))
        if (payment.get("customer") != cid or payment.get("externalReference") != reference
                or payment.get("billingType") != "PIX"
                or payment.get("status") not in ("PENDING", "RECEIVED")):
            raise ReconciliationError("sandbox_fixture")
        # Check every other receipt invariant before simulating settlement.
        validate_receipt(dict(payment, status="RECEIVED"), payment_id,
                         FIXTURE_ACCOUNT, FIXTURE_PRICE)
        if payment["status"] == "PENDING":
            _request(provider, "/sandbox/payment/" + payment_id + "/confirm", "POST")
        return provider.verify(payment_id, FIXTURE_ACCOUNT, FIXTURE_PRICE)
