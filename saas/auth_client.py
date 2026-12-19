"""Session-scoped Supabase Auth and Data API adapter.

No privileged API key, refresh token persistence, global client or credential logs.
The service verifies the user token and applies database authorization.
"""
import json
import re
from urllib.error import HTTPError, URLError
from urllib.parse import urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener


class ApiError(Exception):
    """Safe error: contains no provider response, token, email or password."""

    def __init__(self, status=None, code=None):
        self.status = status
        self.code = code if code in ("otp_expired", "same_password", "weak_password",
                                     "reauthentication_needed", "reauthentication_not_valid") else None
        self.phase = None
        super().__init__("Supabase request failed")


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        # Never send credentials or tokens to another origin.
        return None


def valid_email(email):
    return isinstance(email, str) and len(email) <= 254 and bool(
        re.fullmatch(r"[^\s@]+@[^\s@]+\.[^\s@]+", email)
    )


def valid_password(password):
    return isinstance(password, str) and 12 <= len(password) <= 128


def verified_code(code):
    return isinstance(code, str) and bool(re.fullmatch(r"[0-9]{6,10}", code))


class AuthClient:
    def __init__(self, url, publishable_key, opener=None):
        parsed = urlsplit(url.rstrip("/"))
        if (parsed.scheme != "https" or parsed.username is not None or parsed.password is not None
                or parsed.path or parsed.query or parsed.fragment
                or not re.fullmatch(r"[a-z0-9]+\.supabase\.co", parsed.netloc)):
            raise ValueError("A hosted HTTPS Supabase project URL is required")
        if not re.fullmatch(r"sb_publishable_[A-Za-z0-9_-]+", publishable_key):
            raise ValueError("A publishable key is required; privileged keys are prohibited")
        self._base = f"https://{parsed.netloc}"
        self._key = publishable_key
        self._opener = opener or build_opener(NoRedirect())

    def _call(self, path, method="POST", body=None, token=None):
        headers = {"apikey": self._key, "Accept": "application/json"}
        if token:
            if not isinstance(token, str) or not re.fullmatch(r"[A-Za-z0-9_-]+\.[A-Za-z0-9_-]+\.[A-Za-z0-9_-]+", token):
                raise ApiError(401)
            headers["Authorization"] = "Bearer " + token
        data = None
        if body is not None:
            headers["Content-Type"] = "application/json"
            data = json.dumps(body).encode()
        try:
            request = Request(self._base + path, data=data, headers=headers, method=method)
            with self._opener.open(request, timeout=15) as response:
                raw = response.read(2_000_001)
            if len(raw) > 2_000_000:
                raise ApiError()
            return json.loads(raw) if raw else None
        except HTTPError as exc:
            status = exc.code
            code = None
            try:
                payload = json.loads(exc.read(8192))
                if isinstance(payload, dict):
                    code = payload.get("error_code") or payload.get("code")
            except (ValueError, OSError, TypeError):
                pass
            finally:
                exc.close()
            raise ApiError(status, code) from None
        except (URLError, OSError, ValueError, UnicodeError):
            raise ApiError() from None

    @staticmethod
    def _token(response):
        if not isinstance(response, dict) or not isinstance(response.get("access_token"), str):
            raise ApiError(401)
        token = response["access_token"]
        if not re.fullmatch(r"[A-Za-z0-9_-]+\.[A-Za-z0-9_-]+\.[A-Za-z0-9_-]+", token):
            raise ApiError(401)
        return token

    def signup(self, email, password):
        if not valid_email(email) or not valid_password(password):
            raise ValueError("invalid credentials")
        # Ignore returned auth/session data. Email verification is mandatory in DB.
        self._call("/auth/v1/signup", body={"email": email, "password": password})

    def login(self, email, password):
        if not valid_email(email) or not isinstance(password, str) or not 1 <= len(password) <= 128:
            raise ValueError("invalid credentials")
        return self._token(self._call("/auth/v1/token?grant_type=password",
                                      body={"email": email, "password": password}))

    def send_recovery(self, email):
        if not valid_email(email):
            raise ValueError("invalid email")
        self._call("/auth/v1/recover", body={"email": email})

    def verify_email(self, email, code):
        if not valid_email(email) or not verified_code(code):
            raise ValueError("invalid code")
        token = self._token(self._call("/auth/v1/verify",
                                       body={"email": email, "token": code, "type": "email"}))
        # Verification does not silently sign the visitor into the app.
        self.logout(token)

    def recover(self, email, code, new_password):
        if not valid_email(email) or not verified_code(code) or not valid_password(new_password):
            raise ValueError("invalid recovery details")
        try:
            token = self._token(self._call("/auth/v1/verify",
                        body={"email": email, "token": code, "type": "recovery"}))
        except ApiError as err:
            err.phase = "recovery_verify"
            raise
        try:
            self._call("/auth/v1/user", method="PUT", token=token, body={"password": new_password})
        except ApiError as err:
            err.phase = "recovery_update"
            raise
        finally:
            self.logout(token)

    def user(self, token):
        result = self._call("/auth/v1/user", method="GET", token=token)
        if not isinstance(result, dict) or not result.get("id") or not result.get("email_confirmed_at"):
            raise ApiError(401)
        return result["id"]

    def logout(self, token):
        if token:
            try:
                self._call("/auth/v1/logout?scope=local", token=token)
            except ApiError:
                # Local logout still takes effect; JWT expires at configured TTL.
                pass

    def _rpc(self, token, name, body):
        if not token:
            raise ApiError(401)
        return self._call("/rest/v1/rpc/" + name, body=body, token=token)

    def my_account(self, token):
        result = self._rpc(token, "ka_my_account", {})
        if result is not None and (not isinstance(result, dict) or
                result.get("status") not in ("pending", "approved", "blocked") or
                not isinstance(result.get("access_granted"), bool)):
            raise ApiError()
        return result

    def enroll(self, token, name):
        if not isinstance(name, str) or not 2 <= len(name.strip()) <= 120:
            raise ValueError("invalid account name")
        return self._rpc(token, "ka_enroll", {"account_name": name.strip()})

    def is_admin(self, token):
        result = self._rpc(token, "ka_is_admin", {})
        if not isinstance(result, bool):
            raise ApiError()
        return result

    def admin_list(self, token, offset=0):
        if type(offset) is not int or not 0 <= offset <= 100000:
            raise ValueError("invalid offset")
        result = self._rpc(token, "ka_admin_list", {"page_offset": offset})
        if not isinstance(result, list):
            raise ApiError()
        return result

    def admin_set_status(self, token, account_id, desired_status):
        if desired_status not in ("approved", "blocked"):
            raise ValueError("invalid status")
        result = self._rpc(token, "ka_admin_set_status",
                           {"target_account": account_id, "desired_status": desired_status})
        if not isinstance(result, bool):
            raise ApiError()
        return result
