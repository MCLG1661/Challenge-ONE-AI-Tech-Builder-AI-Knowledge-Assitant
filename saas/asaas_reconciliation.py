"""Read-only Asaas reconciliation, isolated from CareerCompass.

Reuses the existing product's server-side verification approach, not its
credentials, customer IDs, checkout functions, or webhooks. No charge is created.
Only the operator-confirmed, received, product/account-bound payment may reach
the existing receipt ledger. Never expose provider bodies or keys.
"""
from dataclasses import dataclass
from decimal import Decimal, InvalidOperation
import json
import re
from urllib.error import HTTPError, URLError
from urllib.request import Request, build_opener
from uuid import UUID

try:
    from .auth_client import NoRedirect, ApiError
except ImportError:
    from auth_client import NoRedirect, ApiError

_API_BASES = {
    "sandbox": "https://api-sandbox.asaas.com/v3",
    "production": "https://api.asaas.com/v3",
}
_PAYMENT_ID = re.compile(r"pay_[A-Za-z0-9_-]{1,100}\Z")


class ReconciliationError(Exception):
    """Safe, fixed failure code; never includes the provider body or credentials."""
    def __init__(self, code):
        self.code = code
        super().__init__("Asaas reconciliation failed")


@dataclass(frozen=True)
class VerifiedReceipt:
    payment_id: str
    amount_cents: int


def account_reference(account_id):
    """Exact per-product account marker; never reuse CareerCompass references."""
    try:
        account = UUID(str(account_id))
    except (ValueError, TypeError, AttributeError):
        raise ReconciliationError("account") from None
    return f"PRIME-KA STARTER | {account}"


def _payment_id(value):
    if not isinstance(value, str) or not _PAYMENT_ID.fullmatch(value):
        raise ReconciliationError("payment_id")
    return value


def _cents(value):
    # JSON numbers arrive as int or Decimal; no binary floats or rounding.
    if type(value) not in (int, Decimal):
        raise ReconciliationError("amount")
    try:
        amount = Decimal(value) * 100
        if not amount.is_finite() or amount != amount.to_integral_value() or not 100 <= amount <= 10000000:
            raise ReconciliationError("amount")
        return int(amount)
    except (InvalidOperation, OverflowError, ValueError):
        raise ReconciliationError("amount") from None


def validate_receipt(payload, payment_id, account_id, expected_cents):
    """Verify provider identity, settled status, face value, and account marker."""
    payment_id = _payment_id(payment_id)
    reference = account_reference(account_id)
    if not isinstance(payload, dict) or payload.get("id") != payment_id:
        raise ReconciliationError("payment_id")
    if payload.get("status") != "RECEIVED" or payload.get("deleted") is not False:
        raise ReconciliationError("unsettled")
    if payload.get("refunds") not in (None, []) or payload.get("subscription") or payload.get("installment"):
        raise ReconciliationError("unsettled")
    # A dedicated externalReference is preferred. Existing dashboard-created
    # detached charges may use the exact description instead. A conflicting
    # externalReference is NEVER overridden by a matching description.
    external = payload.get("externalReference")
    if external not in (None, ""):
        if external != reference:
            raise ReconciliationError("account")
    elif payload.get("description") != reference:
        raise ReconciliationError("account")
    amount = _cents(payload.get("value"))
    if type(expected_cents) is not int or amount != expected_cents:
        raise ReconciliationError("amount")
    return VerifiedReceipt(payment_id, amount)


class AsaasReconciler:
    def __init__(self, mode, api_key, opener=None):
        if mode not in _API_BASES:
            raise ReconciliationError("configuration")
        if (not isinstance(api_key, str) or len(api_key) < 20 or len(api_key) > 512
                or not api_key.isascii() or any(c.isspace() or ord(c) < 33 for c in api_key)):
            raise ReconciliationError("configuration")
        self.mode = mode
        self._base = _API_BASES[mode]
        self._key = api_key
        self._opener = opener or build_opener(NoRedirect())

    def verify(self, payment_id, account_id, expected_cents):
        payment_id = _payment_id(payment_id)
        # Validate inputs before allowing any network call.
        account_reference(account_id)
        if type(expected_cents) is not int or not 100 <= expected_cents <= 10000000:
            raise ReconciliationError("amount")
        req = Request(f"{self._base}/payments/{payment_id}", method="GET",
                      headers={"access_token": self._key, "Accept": "application/json",
                               "User-Agent": "PrimeKnowledgeAssistant/1.0"})
        try:
            with self._opener.open(req, timeout=15) as response:
                if getattr(response, "status", None) != 200:
                    raise ReconciliationError("provider")
                raw = response.read(1_000_001)
            if len(raw) > 1_000_000:
                raise ReconciliationError("provider")
            result = json.loads(raw, parse_float=Decimal)
        except HTTPError as exc:
            exc.close()
            raise ReconciliationError("provider") from None
        except (URLError, OSError, ValueError, UnicodeError):
            raise ReconciliationError("provider") from None
        return validate_receipt(result, payment_id, account_id, expected_cents)


def reconcile_and_activate(client, reconciler, token, account_id, payment_id, expected_cents):
    """Never mutate the entitlement ledger before read-only verification."""
    if not client.is_admin(token):
        raise ApiError(403)
    receipt = reconciler.verify(payment_id, account_id, expected_cents)
    return client.activate_paid(token, account_id, receipt.payment_id, receipt.amount_cents)
