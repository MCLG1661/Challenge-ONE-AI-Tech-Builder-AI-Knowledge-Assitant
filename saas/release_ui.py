"""Operator-only MFA UI; no external QR service or secret persistence."""
import streamlit as st
from auth_client import ApiError


def operator_mfa(client, token, t, show_error):
    st.warning(t("A administração comercial exige autenticação em dois fatores.",
                 "Commercial administration requires two-factor authentication."))
    try:
        factors = client.totp_factors(token)
        pending = st.session_state.get("ka_totp_pending")
        if not factors and pending is None:
            if st.button(t("Configurar autenticador", "Set up authenticator")):
                pending = client.enroll_totp(token)
                st.session_state["ka_totp_pending"] = pending
        factor = factors[0] if factors else (pending[0] if pending else None)
        if pending and not factors:
            st.caption(t("No aplicativo autenticador, adicione uma conta usando a chave abaixo. Não compartilhe a chave.",
                         "In your authenticator app, add an account with the key below. Do not share the key."))
            st.code(pending[1], language=None)
        if factor:
            with st.form("ka_mfa", clear_on_submit=True):
                code = st.text_input(t("Código do autenticador (6 dígitos)", "Authenticator code (6 digits)"),max_chars=6,type="password")
                if st.form_submit_button(t("Liberar administração", "Unlock administration")):
                    elevated = client.verify_totp(token, factor, code.strip())
                    if client.operator_mfa_required(elevated) or not client.is_admin(elevated):
                        raise ApiError(403)
                    st.session_state["ka_token"] = elevated
                    st.session_state.pop("ka_totp_pending", None)
                    st.rerun()
    except (ApiError,ValueError) as err:
        show_error(err)
