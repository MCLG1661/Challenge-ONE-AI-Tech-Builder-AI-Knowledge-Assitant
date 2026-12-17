"""Commercial and privacy Data API adapter; no payment-provider credentials."""
try:
    from .generation_client import GenerationClient
    from .auth_client import ApiError
except ImportError:
    from generation_client import GenerationClient
    from auth_client import ApiError


class CommercialClient(GenerationClient):
    def commercial_status(self, token):
        value = self._rpc(token, "ka_commercial_status", {})
        if not isinstance(value, dict) or type(value.get("enabled")) is not bool:
            raise ApiError()
        return value

    def activate_paid(self, token, aid, payment_ref, amount_cents):
        value = self._rpc(token, "ka_admin_activate_paid",
                          {"aid": aid, "ref": payment_ref, "amount_cents": amount_cents})
        if type(value) is not bool:
            raise ApiError()
        return value

    def pause_paid(self, token, aid, status):
        value = self._rpc(token, "ka_admin_pause_paid", {"aid":aid,"desired":status})
        if type(value) is not bool:
            raise ApiError()
        return value

    def privacy_request(self, token, kind):
        value = self._rpc(token, "ka_privacy_request", {"kind":kind})
        if not isinstance(value, str) or not value:
            raise ApiError()
        return value

    def privacy_export(self,token,section,offset):
        return self._privacy_rows(token,"ka_privacy_export",{"section":section,"page_offset":offset})

    def privacy_mine(self, token):
        return self._privacy_rows(token,"ka_privacy_mine",{})

    def privacy_admin_list(self, token, offset):
        return self._privacy_rows(token,"ka_privacy_admin_list",{"page_offset":offset})

    def _privacy_rows(self, token, name, payload):
        value = self._rpc(token,name,payload)
        if not isinstance(value,list):
            raise ApiError()
        return value

    def privacy_admin_update(self, token, rid, state):
        value = self._rpc(token,"ka_privacy_admin_update",{"rid":rid,"desired":state})
        if type(value) is not bool:
            raise ApiError()
        return value

    def privacy_clear_history(self, token):
        value = self._rpc(token,"ka_privacy_clear_history",{})
        if type(value) is not int or value<0:
            raise ApiError()
        return value
