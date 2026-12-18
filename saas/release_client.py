"""No-cost release readiness, operator MFA and separate production settings."""
import re
from uuid import UUID

try:
    from .commercial_client import CommercialClient
    from .auth_client import ApiError
    from .asaas_reconciliation import AsaasReconciler
except ImportError:
    from commercial_client import CommercialClient
    from auth_client import ApiError
    from asaas_reconciliation import AsaasReconciler


def _uuid(value):
    try:
        canonical = str(UUID(value))
    except (ValueError, TypeError, AttributeError):
        raise ApiError() from None
    if canonical != value:
        raise ApiError()
    return canonical


def validate_release_settings(setting):
    """Dedicated deployment mode; user must expressly enable the real environment."""
    mode = setting("KA_ENVIRONMENT") or "development"
    if mode == "development":
        if setting("KA_STAGING_ENABLED").lower() != "true":
            return None
        return mode
    if mode != "production" or setting("KA_PRODUCTION_ENABLED").lower() != "true":
        return None
    # Community Cloud forbids commercial processing of personal information.
    # This is an explicit operator declaration, not automatic host attestation.
    if setting("KA_COMMERCIAL_HOST_AUTHORIZED").lower() != "true":
        return None
    ref = setting("KA_PRODUCTION_PROJECT_REF")
    if not re.fullmatch(r"[a-z0-9]{20}", ref):
        return None
    if setting("SUPABASE_URL").rstrip("/") != f"https://{ref}.supabase.co":
        return None
    # In production no customer prompts or documents are sent to Gemini Free
    # and no original-file storage is used without separate authorization.
    if any(setting(k).lower() == "true" for k in ("KA_GEMINI_ENABLED", "KA_ORIGINALS_ENABLED")):
        return None
    return mode


def configured_reconciler(setting, mode):
    if setting("KA_ASAAS_RECONCILIATION_ENABLED").lower() != "true":
        return None
    if mode == "development" and setting("KA_ASAAS_ENV") == "sandbox":
        return AsaasReconciler("sandbox", setting("KA_ASAAS_API_KEY"))
    if (mode == "production" and setting("KA_ASAAS_ENV") == "production"
            and setting("KA_ASAAS_PRODUCTION_AUTHORIZED").lower() == "true"):
        # Never fall back to the DEV key or sandbox settlement action.
        return AsaasReconciler("production", setting("KA_ASAAS_PRODUCTION_API_KEY"))
    return None


class ReleaseClient(CommercialClient):
    def release_state(self, token):
        result = self._rpc(token, "ka_release_state", {})
        if result not in ("development", "production", "blocked"):
            raise ApiError()
        return result

    def operator_mfa_required(self, token):
        result = self._rpc(token, "ka_operator_mfa_required", {})
        if type(result) is not bool:
            raise ApiError()
        return result

    def totp_factors(self, token):
        result = self._call("/auth/v1/user", method="GET", token=token)
        if not isinstance(result, dict):
            raise ApiError()
        factors = result.get("factors") or []
        if not isinstance(factors, list):
            raise ApiError()
        return [_uuid(factor.get("id")) for factor in factors
                if isinstance(factor, dict) and factor.get("factor_type") == "totp"
                and factor.get("status") == "verified"]

    def enroll_totp(self, token):
        data = self._call("/auth/v1/factors", token=token,
                          body={"factor_type":"totp","issuer":"Prime Knowledge Assistant"})
        if not isinstance(data, dict) or not isinstance(data.get("totp"), dict):
            raise ApiError()
        secret = data["totp"].get("secret")
        if not isinstance(secret,str) or not re.fullmatch(r"[A-Z2-7]{16,128}",secret):
            raise ApiError()
        return _uuid(data.get("id")), secret

    def verify_totp(self, token, factor, code):
        factor = _uuid(factor)
        if not isinstance(code,str) or not re.fullmatch(r"[0-9]{6}",code):
            raise ValueError("invalid MFA code")
        path = "/auth/v1/factors/" + factor
        challenge = self._call(path + "/challenge", token=token, body={})
        if not isinstance(challenge, dict):
            raise ApiError()
        result = self._call(path + "/verify", token=token,
                            body={"challenge_id":_uuid(challenge.get("id")), "code":code})
        # The database independently checks the signed AAL2 claim on every action.
        return self._token(result)
