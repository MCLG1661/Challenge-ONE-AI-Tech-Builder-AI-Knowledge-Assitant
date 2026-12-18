"""Separate commercial staging app: identity, approval and private text workspace."""
import os
import streamlit as st
from auth_client import ApiError, valid_email, valid_password, verified_code
from release_client import ReleaseClient, validate_release_settings, configured_reconciler
from release_ui import operator_mfa
from asaas_reconciliation import ReconciliationError
from asaas_sandbox_check import check_sandbox
from commercial_ui import commercial_status, customer_commercial, admin_billing, admin_privacy
from workspace_ui import workspace

st.set_page_config(page_title="AI Knowledge Assistant · Prime Performance", page_icon="📚", layout="wide")
st.html("""<style>
/* Reserve room for Streamlit Cloud's fixed header before the first widget. */
[data-testid="stMainBlockContainer"], .stMainBlockContainer {
    max-width:1160px;
    padding-top:5.5rem !important;
    padding-top:max(5.5rem, calc(4.5rem + env(safe-area-inset-top, 0px))) !important;
}
.ka-hero{background:linear-gradient(112deg,#101940,#30276c);padding:26px 30px;border-radius:20px;margin-bottom:16px}
.ka-hero b{color:#ffda71;font:700 11px system-ui;letter-spacing:2px}
.ka-hero h1{color:white;font:700 clamp(24px,4vw,40px)/1.15 system-ui;letter-spacing:-1px;padding:8px 0}
.ka-hero span{color:#e1e6ff;font:400 15px system-ui}
.stButton button{min-height:44px}
</style>""")
state = st.session_state
st.radio("Idioma / Language", ("PT", "EN"), horizontal=True, key="lang")


def t(pt, en):
    return en if state.lang == "EN" else pt


def setting(name):
    try:
        return str(st.secrets.get(name, os.getenv(name, ""))).strip()
    except Exception:
        return os.getenv(name, "").strip()


def show_error(error):
    if isinstance(error, ApiError) and error.status == 429:
        st.warning(t("Muitas tentativas. Aguarde e tente novamente.", "Too many attempts. Please try again later."))
    else:
        st.error(t("Não foi possível concluir. Confira os dados ou tente novamente.",
                   "Unable to complete. Check your details or try again."))


def show_reset_error(error):
    if not isinstance(error, ApiError) or error.status == 429:
        show_error(error)
    elif error.phase == "recovery_verify":
        if error.status in (400, 401, 403, 404, 422):
            st.error(t("Código inválido ou vencido. Verifique se usou o código mais recente e o mesmo e-mail.",
                       "Invalid or expired code. Check that you used the latest code and the same email."))
        else:
            st.error(t("Falha ao verificar o código no serviço de autenticação.",
                       "The authentication service could not verify the code."))
    elif error.phase == "recovery_update":
        if error.code == "same_password":
            st.info(t("A senha informada já é a senha atual. Selecione Entrar e use essa senha. Não solicite outro código.",
                      "The password you entered is already your current password. Select Sign in and use it. Do not request another code."))
        elif error.code == "weak_password":
            st.error(t("A senha não atende às regras de segurança. Escolha uma senha mais forte e solicite um novo código.",
                       "The password does not meet security requirements. Choose a stronger password and request a new code."))
        else:
            st.error(t("O código foi validado, mas a alteração da senha não foi confirmada. Se o erro persistir, contate o suporte.",
                       "The code was verified, but the password change was not confirmed. Contact support if the error persists."))
    else:
        show_error(error)


def clear_session():
    for name in list(state.keys()):
        if name != "lang":
            del state[name]


st.html("""<div class="ka-hero"><b>PRIME PERFORMANCE DIGITAL</b><h1>AI Knowledge Assistant</h1><span>"""
        + t("Área do cliente", "Customer workspace") + "</span></div>")
deployment_mode = validate_release_settings(setting)
if deployment_mode is None:
    st.info(t("Ambiente não habilitado ou configuração incompleta.", "Environment disabled or configuration incomplete."))
    st.stop()
production = deployment_mode == "production"
st.caption(t("Piloto comercial · Consulta sem IA generativa externa.", "Commercial pilot · Retrieval without external generative AI.")
           if production else t("Ambiente de desenvolvimento · Não envie documentos reais.", "Staging · Do not upload real documents."))

try:
    client = ReleaseClient(setting("SUPABASE_URL"), setting("SUPABASE_PUBLISHABLE_KEY"))
except (ValueError, ApiError):
    st.error(t("Não foi possível confirmar a configuração do ambiente.", "Unable to verify environment configuration."))
    st.stop()

if not state.get("ka_token"):
    auth_surface = st.empty()
    with auth_surface.container():
        mode = st.radio(t("Acesso", "Access"), ("login", "signup", "verify", "recovery", "reset"),
                        format_func=lambda m: {
                            "login": t("Entrar", "Sign in"), "signup": t("Cadastrar", "Sign up"),
                            "verify": t("Confirmar e-mail", "Verify email"),
                            "recovery": t("Recuperar senha", "Forgot password"),
                            "reset": t("Redefinir senha", "Reset password")
                        }[m], horizontal=True)
        with st.form("ka_auth_" + mode, clear_on_submit=True):
            email = st.text_input(t("E-mail", "Email"), max_chars=254).strip()
            password = st.text_input(t("Senha", "Password"), type="password", max_chars=128) if mode == "login" else ""
            if mode in ("signup", "reset"):
                password = st.text_input(t("Nova senha (mín. 12 caracteres)", "New password (min. 12 characters)"),
                                         type="password", max_chars=128)
                confirm = st.text_input(t("Confirmar senha", "Confirm password"), type="password", max_chars=128)
            code = st.text_input(t("Código do e-mail", "Email code"), max_chars=10) if mode in ("verify", "reset") else ""
            if st.form_submit_button(t("Continuar", "Continue"), type="primary"):
                try:
                    if not valid_email(email):
                        st.error(t("Informe um e-mail válido.", "Enter a valid email address."))
                        st.stop()
                    if mode in ("signup", "reset"):
                        if not valid_password(password):
                            st.error(t("A nova senha precisa ter de 12 a 128 caracteres.", "The new password must have 12 to 128 characters."))
                            st.stop()
                        if password != confirm:
                            st.error(t("As senhas não coincidem.", "The passwords do not match."))
                            st.stop()
                    if mode in ("verify", "reset"):
                        code = code.strip()
                        if not verified_code(code):
                            st.error(t("Informe o código numérico recebido por e-mail.", "Enter the numeric code received by email."))
                            st.stop()
                    if mode == "login":
                        token = client.login(email, password)
                        # The authenticated workspace validates the token below in this same run.
                        state.ka_token = token
                        del token
                    elif mode == "signup":
                        client.signup(email, password)
                        st.success(t("Se elegível, você receberá um e-mail. Abra o link de confirmação ou use Confirmar e-mail se receber um código.",
                                     "If eligible, you will receive an email. Open the confirmation link, or use Verify email if you receive a code."))
                    elif mode == "verify":
                        client.verify_email(email, code)
                        st.success(t("E-mail confirmado. Use Entrar.", "Email verified. Use Sign in."))
                    elif mode == "recovery":
                        client.send_recovery(email)
                        st.success(t("Se a conta existir, enviaremos um código. Use Redefinir senha.",
                                     "If the account exists, a code will be sent. Use Reset password."))
                    else:
                        client.recover(email, code, password)
                        st.success(t("Senha atualizada. Entre novamente.", "Password updated. Sign in again."))
                except (ApiError, ValueError) as err:
                    # Avoid account enumeration in public email request responses.
                    if mode in ("signup", "recovery") and isinstance(err, ApiError) and err.status in (400, 404, 422):
                        st.info(t("Se elegível, você receberá instruções por e-mail.",
                                  "If eligible, you will receive instructions by email."))
                    elif mode == "reset":
                        show_reset_error(err)
                    else:
                        show_error(err)
    if not state.get("ka_token"):
        st.markdown("[Prime Performance Digital](https://primeperformancedigital.com.br/)")
        st.stop()
    auth_surface.empty()

token = state.ka_token
def signout():
    client.logout(token)
    clear_session()
    st.rerun()

# Revalidate identity and current DB account state on every rerun, never use a cached grant.
if st.sidebar.button(t("Sair", "Sign out")):
    signout()
try:
    client.user(token)
    # An older database may run DEV, but never a commercial deployment.
    try:
        database_mode = client.release_state(token)
    except ApiError as err:
        if production or err.status != 404:
            raise
        database_mode = "development"
    if database_mode != deployment_mode:
        st.error(t("Ambiente bloqueado: configuração e autorização do banco não correspondem.",
                   "Environment blocked: configuration and database authorization do not match."))
        st.stop()
    account = client.my_account(token)
    admin = client.is_admin(token)
except ApiError as err:
    if err.status in (401,403):
        clear_session()
        st.rerun()
    show_error(err)
    st.stop()

if production and not admin:
    try:
        if client.operator_mfa_required(token):
            operator_mfa(client, token, t, show_error)
    except ApiError as err:
        show_error(err)

commercial = commercial_status(client, token)

left, right = st.columns([5, 3])
with left, st.container(border=True):
    st.subheader(t("Minha conta", "My account"))
    if account is None:
        with st.form("enrollment"):
            name = st.text_input(t("Nome do cliente ou empresa", "Customer or company name"), max_chars=120)
            if st.form_submit_button(t("Solicitar acesso", "Request access"), type="primary"):
                try:
                    client.enroll(token, name)
                    st.rerun()
                except (ApiError, ValueError) as err:
                    show_error(err)
    else:
        st.text(account["name"])
        statuses = {"pending": t("Aguardando aprovação", "Pending approval"),
                    "blocked": t("Acesso bloqueado", "Access blocked"),
                    "approved": t("Aprovado", "Approved")}
        st.write(statuses[account["status"]])
        if account["access_granted"]:
            st.success(t("Acesso autorizado.",
                         "Access authorized."))
        elif account["status"] == "approved":
            st.warning(t("A assinatura ou demonstração não está vigente.", "Subscription or trial is not active."))
        elif account["status"] == "pending":
            st.info(t("Aguarde a análise administrativa. Após a aprovação, você terá 7 dias de demonstração gratuita.",
                      "Await administrative review. Once approved, you will have a 7-day free trial."))
        if account.get("trial_ends_at"):
            st.text(t("Término da demonstração (UTC): ", "Trial ends (UTC): ") + account["trial_ends_at"])

with right, st.container(border=True):
    st.subheader(t("Segurança", "Security"))
    st.write(t("Acesso individual com confirmação de e-mail. Aprovações e bloqueios são verificados no banco.",
               "Individual access with email verification. Approvals and blocks are checked in the database."))
    st.caption(t("Sessões expiram; entre novamente quando necessário.", "Sessions expire; sign in again when needed."))

customer_commercial(client, token, account, commercial, t, show_error)

if account and account["access_granted"]:
    workspace(client, token, account, t, show_error,
              originals_enabled=not production and setting("KA_ORIGINALS_ENABLED").lower()=="true",
              generation_enabled=not production and setting("KA_GEMINI_ENABLED").lower()=="true",
              generation_gate=setting("KA_GENERATION_GATE_SECRET"),
              gemini_key=setting("KA_GEMINI_API_KEY"),admin=admin,production=production)

if admin:
    asaas=None
    if commercial and commercial.get("enabled"):
        try:
            asaas=configured_reconciler(setting, deployment_mode)
        except ReconciliationError:
            pass
    st.subheader(t("Administração de clientes", "Customer administration"))
    st.caption(t("Somente metadados de contas; sem acesso administrativo a documentos.",
                 "Account metadata only; no administrative access to documents."))
    if asaas is not None and not production:
        st.caption(t("Validação isolada: cobrança fictícia de R$ 39,90, sem alterar sua demonstração.",
                     "Isolated validation: fictitious BRL 39.90 payment, without changing your trial."))
        if st.button(t("Validar Asaas Sandbox", "Validate Asaas Sandbox"), key="ka_asaas_sandbox_check"):
            try:
                with st.spinner(t("Validando cobrança fictícia...", "Validating sandbox payment...")):
                    receipt = check_sandbox(client, asaas, token)
                st.success(t("Asaas Sandbox validado: PIX fictício recebido e verificado. Nenhuma assinatura alterada.",
                             "Asaas Sandbox validated: fictitious PIX received and verified. No subscription changed."))
                st.text(receipt.payment_id)
            except ReconciliationError as err:
                messages = {
                    "sandbox_permission": t("A chave sandbox não autorizou esta operação.", "The sandbox key did not authorize this operation."),
                    "sandbox_fixture": t("O registro fictício não corresponde ao esperado. Nenhuma assinatura alterada.", "Sandbox fixture does not match. No subscription changed."),
                    "unsettled": t("O Asaas ainda não retornou um pagamento recebido. Nenhuma assinatura alterada.", "Asaas has not returned a received payment. No subscription changed."),
                }
                st.error(messages.get(err.code,t("O Asaas não confirmou a validação. Nenhuma assinatura alterada.",
                                                "Asaas did not confirm validation. No subscription changed.")))
            except ApiError as err:
                show_error(err)
    offset = int(st.number_input(t("Página", "Page"), 1, 2001, 1, step=1) - 1) * 50
    try:
        accounts = client.admin_list(token, offset)
        if not accounts:
            st.info(t("Nenhuma conta nesta página.", "No accounts on this page."))
        for item in accounts:
            with st.container(border=True):
                st.text(item["name"] + " · " + item["id"])
                st.text(item["status"])
                approve, block = st.columns(2)
                desired = None
                if approve.button(t("Aprovar", "Approve"), key="approve_" + item["id"],
                                  disabled=item["status"] == "approved"):
                    desired = "approved"
                if block.button(t("Bloquear", "Block"), key="block_" + item["id"],
                                disabled=item["status"] == "blocked"):
                    desired = "blocked"
                if desired:
                    client.admin_set_status(token, item["id"], desired)
                    st.rerun()
                admin_billing(client,token,item,commercial,t,show_error,asaas)
    except ApiError as err:
        show_error(err)
    admin_privacy(client,token,commercial,t,show_error)

st.markdown("[Prime Performance Digital](https://primeperformancedigital.com.br/)")
