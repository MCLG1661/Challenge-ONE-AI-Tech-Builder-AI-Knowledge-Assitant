"""Prime Knowledge Assistant commercial application, hosted in Streamlit.
Supabase remains the sole identity/data authority. The existing Cloudflare endpoints
are used server-to-server for Asaas only. No provider secrets are loaded here.
"""
import hashlib
import json
import math
import re
import unicodedata
import uuid
from collections import Counter
from datetime import datetime, timezone
from urllib.error import HTTPError, URLError
from urllib.parse import urlsplit, parse_qs
from urllib.request import Request, build_opener, HTTPRedirectHandler

import streamlit as st

PROJECT_URL = "https://qxixnudfdpcevdscyqfz.supabase.co"
PROJECT_KEY = "sb_publishable_q1yFgh2NgOJRJILIW0IHsg_0H2lEyfP"
BILLING_HOST = "https://prime-knowledge-assistant.pages.dev"
APP_ORIGIN = "https://prime-knowledge-assistant.streamlit.app"
st.set_page_config(page_title="AI Knowledge Assistant · Prime Performance", layout="wide", page_icon="📚")
state = st.session_state


def t(pt, en):
    return en if state.get("lang") == "EN" else pt


class ApiError(Exception):
    def __init__(self, status=0, code=""):
        self.status = status
        self.code = code if isinstance(code, str) and re.fullmatch(r"[A-Za-z0-9_]{1,80}", code) else ""
        super().__init__("request_failed")


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


def jwt(value):
    return isinstance(value, str) and bool(re.fullmatch(r"[\w-]+\.[\w-]+\.[\w-]+", value, flags=re.ASCII))


def is_uuid(value):
    return isinstance(value, str) and bool(re.fullmatch(r"[a-f0-9]{8}-[a-f0-9]{4}-[a-f0-9]{4}-[a-f0-9]{4}-[a-f0-9]{12}", value))


def call(path, body=None, token=None, method="POST", billing=False):
    if token is not None and not jwt(token):
        raise ApiError(401, "session")
    if billing:
        if path not in ("/api/checkout", "/api/asaas-status", "/api/reconcile") or not jwt(token):
            raise ApiError(403)
        root = BILLING_HOST
        headers = {"Origin": APP_ORIGIN}
    else:
        if not path.startswith(("/auth/v1/", "/rest/v1/rpc/")):
            raise ApiError(403)
        root = PROJECT_URL
        headers = {"apikey": PROJECT_KEY}
    headers["Accept"] = "application/json"
    headers["Cache-Control"] = "no-store"
    if token:
        headers["Authorization"] = "Bearer " + token
    data = None
    if body is not None:
        data = json.dumps(body, ensure_ascii=False).encode()
        headers["Content-Type"] = "application/json"
    req = Request(root + path, data=data, headers=headers, method=method)
    try:
        with build_opener(NoRedirect).open(req, timeout=75 if billing else 25) as response:
            raw = response.read(2_000_001)
            if len(raw) > 2_000_000:
                raise ApiError(502)
            return json.loads(raw) if raw else None
    except HTTPError as exc:
        try:
            payload = json.loads(exc.read(8192))
            code = payload.get("error_code") or payload.get("code") or payload.get("error")
        except Exception:
            code = ""
        raise ApiError(exc.code, code) from None
    except (URLError, TimeoutError, ValueError):
        raise ApiError(502) from None


def rpc(name, **body):
    token = state.get("ka_token")
    if not jwt(token):
        raise ApiError(401)
    return call("/rest/v1/rpc/" + name, body, token)


def billing(action):
    return call("/api/checkout", {"action": action}, state.get("ka_token"), billing=True)


def logout_token(token):
    if jwt(token):
        try:
            call("/auth/v1/logout?scope=local", token=token)
        except ApiError:
            pass


def logout():
    logout_token(state.get("ka_token"))
    recovery = state.get("ka_recovery")
    if recovery:
        logout_token(recovery.get("token"))
    lang = state.get("lang", "PT")
    state.clear()
    state.lang = lang


def report(text, level="success"):
    state.ka_notice = (level, text)


def error_text(error):
    if not isinstance(error, ApiError):
        return t("Confira os dados, permissões e limites.", "Check the details, permissions and limits.")
    if error.status == 429:
        return t("Limite de tentativas atingido. Aguarde antes de tentar novamente.", "Too many attempts. Wait before trying again.")
    if error.code in ("otp_expired", "mfa_verification_failed", "mfa_challenge_expired", "mfa_verification_rejected"):
        return t("Código inválido ou vencido. Use o código atual.", "Invalid or expired code. Use the current code.")
    if error.code == "same_password":
        return t("Esta já é a senha atual.", "This is already your current password.")
    if error.code == "weak_password":
        return t("A senha não atende aos requisitos de segurança.", "The password does not meet security requirements.")
    if error.code and (error.code.startswith("setup_") or error.code == "knowledge_webhook_not_unique"):
        return t("Falha na configuração: ", "Setup failed: ") + error.code
    if error.status == 401:
        return t("E-mail ou senha inválidos, ou sessão expirada.", "Invalid email or password, or expired session.")
    return t("Não foi possível concluir. Confira os dados, permissões e limites.", "Unable to complete. Check the details, permissions and limits.")


def show_error(error):
    if isinstance(error, ApiError) and error.status == 401 and state.get("ka_token"):
        logout()
        report(error_text(error), "warning")
        st.rerun()
    st.error(error_text(error))


def valid_email(value):
    return len(value) <= 254 and bool(re.fullmatch(r"[^\s@]+@[^\s@]+\.[^\s@]+", value))


def verified_factors(user):
    return [f for f in user.get("factors", []) if f.get("factor_type") == "totp" and f.get("status") == "verified" and is_uuid(f.get("id"))]


def set_mode(mode):
    state.ka_auth_mode = mode
    state.pop("ka_recovery", None)


def recovery_view():
    recovery = state.ka_recovery
    st.subheader(t("Confirme a recuperação", "Confirm recovery"))
    st.info(t("O código do e-mail foi validado. Esta conta já possui um autenticador registrado; o Supabase exige sua confirmação para redefinir a senha.", "The email code has been verified. This account already has an enrolled authenticator; Supabase requires verification before changing the password."))
    with st.form("ka_recovery_confirm", clear_on_submit=True):
        factor = st.selectbox(t("Autenticador", "Authenticator"), recovery["factors"], format_func=lambda f: f.get("friendly_name") or t("Autenticador registrado", "Registered authenticator"))
        code = st.text_input(t("Código de seis dígitos", "Six-digit code"), max_chars=6)
        password = st.text_input(t("Nova senha (mín. 12 caracteres)", "New password (min. 12 characters)"), type="password", max_chars=128)
        confirm = st.text_input(t("Confirmar senha", "Confirm password"), type="password", max_chars=128)
        submitted = st.form_submit_button(t("Alterar senha", "Change password"), type="primary")
    if submitted:
        try:
            if not re.fullmatch(r"[0-9]{6}", code) or not 12 <= len(password) <= 128 or password != confirm:
                raise ValueError()
            token = recovery["token"]
            if not recovery.get("elevated"):
                base = "/auth/v1/factors/" + factor["id"]
                c = call(base + "/challenge", {}, token)
                if not is_uuid(c.get("id")):
                    raise ValueError()
                r = call(base + "/verify", {"challenge_id": c["id"], "code": code}, token)
                if not jwt(r.get("access_token")):
                    raise ValueError()
                token = recovery["token"] = r["access_token"]
                recovery["elevated"] = True
            call("/auth/v1/user", {"password": password}, token, "PUT")
            logout_token(token)
            set_mode("login")
            report(t("Senha atualizada. Entre novamente.", "Password updated. Sign in again."))
            st.rerun()
        except (ApiError, ValueError) as exc:
            show_error(exc)
    if st.button(t("Cancelar recuperação", "Cancel recovery")):
        logout_token(recovery["token"])
        set_mode("recovery")
        st.rerun()


def auth_view():
    if state.get("ka_recovery"):
        recovery_view()
        return
    modes = {"login":t("Entrar","Sign in"),"signup":t("Cadastrar","Sign up"),"verify":t("Confirmar e-mail","Verify email"),"recovery":t("Recuperar senha","Forgot password"),"reset":t("Redefinir senha","Reset password")}
    requested_mode=state.pop("ka_next_auth_mode",None)
    if requested_mode in modes:
        state.ka_auth_mode=requested_mode
    if state.get("ka_auth_mode") not in modes:
        state.ka_auth_mode = "login"
    with st.container(border=True):
        st.subheader(t("Acesso", "Access"))
        mode = st.radio(t("Opção de acesso","Access option"), list(modes), format_func=modes.get, horizontal=True, key="ka_auth_mode")
        if mode == "reset":
            st.caption(t("Solicite o código em Recuperar senha antes de preencher este formulário.","Request the code using Forgot password before completing this form."))
        with st.form("ka_auth_" + mode, clear_on_submit=True, border=False):
            email = st.text_input(t("E-mail","Email"), max_chars=254).strip()
            pw = st.text_input(t("Senha","Password") if mode=="login" else t("Nova senha (mín. 12 caracteres)","New password (min. 12 characters)"), type="password", max_chars=128) if mode in ("login","signup","reset") else ""
            confirm = st.text_input(t("Confirmar senha","Confirm password"), type="password", max_chars=128) if mode in ("signup","reset") else ""
            code = st.text_input(t("Código do e-mail","Email code"), max_chars=10).strip() if mode in ("verify","reset") else ""
            submitted = st.form_submit_button(modes[mode], type="primary", width="stretch")
        if submitted:
            try:
                if not valid_email(email) or (mode=="login" and not pw) or (mode in ("signup","reset") and (not 12<=len(pw)<=128 or pw!=confirm)) or (mode in ("verify","reset") and not re.fullmatch(r"[0-9]{6,10}",code)):
                    raise ValueError()
                if mode == "login":
                    data = call("/auth/v1/token?grant_type=password", {"email":email,"password":pw})
                    if not jwt(data.get("access_token")):
                        raise ApiError(401)
                    user = call("/auth/v1/user", token=data["access_token"], method="GET")
                    if not user.get("email_confirmed_at"):
                        logout_token(data["access_token"])
                        raise ApiError(403)
                    state.ka_token = data["access_token"]
                    report(t("Sessão iniciada.","Signed in."))
                elif mode in ("signup","recovery"):
                    try:
                        call("/auth/v1/signup" if mode=="signup" else "/auth/v1/recover", {"email":email,"password":pw} if mode=="signup" else {"email":email})
                    except ApiError as exc:
                        if exc.status not in (400,404,422):
                            raise
                    report(t("Se elegível, você receberá o código por e-mail.","If eligible, you will receive the email code."))
                    state.ka_next_auth_mode="verify" if mode=="signup" else "reset"
                else:
                    data = call("/auth/v1/verify", {"email":email,"token":code,"type":"recovery" if mode=="reset" else "email"})
                    token = data.get("access_token")
                    if not jwt(token):
                        raise ApiError(401)
                    retained = False
                    try:
                        if mode=="reset":
                            u = call("/auth/v1/user", token=token, method="GET")
                            factors = verified_factors(u)
                            if factors:
                                state.ka_recovery = {"token":token,"factors":factors}
                                retained = True
                                st.rerun()
                            call("/auth/v1/user", {"password":pw}, token, "PUT")
                    finally:
                        if not retained:
                            logout_token(token)
                    report(t("Senha atualizada. Entre novamente.","Password updated. Sign in again.") if mode=="reset" else t("E-mail confirmado. Entre agora.","Email verified. Sign in now."))
                    state.ka_next_auth_mode="login"
                st.rerun()
            except (ApiError, ValueError) as exc:
                show_error(exc)


def status_label(s):
    labels = {"approved":("Aprovado","Approved"),"pending":("Aguardando aprovação","Pending approval"),"blocked":("Bloqueado","Blocked"),"trialing":("Demonstração","Trial"),"active":("Ativo","Active"),"past_due":("Pagamento pendente","Past due"),"paused":("Pausado","Paused"),"canceled":("Cancelado","Canceled"),"expired":("Expirado","Expired"),"in_progress":("Em análise","In review"),"resolved":("Concluído","Resolved")}
    return t(*labels[s]) if s in labels else str(s or "—")


def kinds():
    return {"access_export":t("Acesso ou exportação","Access or export"),"correction":t("Correção","Correction"),"deletion":t("Exclusão","Deletion"),"consent_withdrawal":t("Revogação de consentimento","Withdraw consent"),"other":t("Outro direito","Other right")}


def price(cents):
    return "R$ " + f"{int(cents)/100:,.2f}".replace(",","_").replace(".",",").replace("_",".")


def future(value):
    try:
        return datetime.fromisoformat(value.replace("Z","+00:00")) > datetime.now(timezone.utc)
    except (TypeError, ValueError, AttributeError):
        return False


def checkout_url(value):
    if is_uuid(value):
        return "https://asaas.com/checkoutSession/show?id=" + value
    if isinstance(value, str):
        u = urlsplit(value)
        q = parse_qs(u.query)
        if u.scheme=="https" and u.netloc=="asaas.com" and u.path=="/checkoutSession/show" and not u.fragment and set(q)=={"id"} and len(q["id"])==1 and is_uuid(q["id"][0]):
            return "https://asaas.com/checkoutSession/show?id=" + q["id"][0]
    raise ValueError()


def plan_view(account, commercial, checkout):
    with st.expander(t("Plano e assinatura","Plan and subscription"), expanded=bool(commercial.get("enabled") and not checkout.get("has_subscription") and checkout.get("eligible"))):
        st.markdown(t("**Plano atual:** ","**Current plan:** ") + (account.get("plan") or "—"))
        if commercial.get("subscription_status"):
            st.write(status_label(commercial["subscription_status"]))
        if commercial.get("period_end"):
            st.caption(t("Fim do período: ","Period ends: ") + commercial["period_end"])
        if not commercial.get("enabled"):
            return
        st.metric(t("Starter mensal","Monthly Starter"),price(commercial["price_cents"]))
        if checkout.get("ready") and checkout.get("eligible"):
            if checkout.get("has_subscription"):
                st.caption(t("Renovação mensal pelo Asaas.","Monthly renewal through Asaas."))
                confirm = st.checkbox(t("Confirmo o cancelamento das próximas cobranças; o período já pago será preservado.","I confirm cancellation of future charges; the paid period remains."),key="ka_cancel")
                if st.button(t("Cancelar renovação","Cancel renewal"),disabled=not confirm):
                    result = billing("cancel_subscription")
                    if result.get("canceled") is not True:
                        raise ValueError()
                    report(t("Renovação cancelada.","Renewal canceled."))
                    st.rerun()
            elif checkout.get("state")=="open" and checkout.get("checkout_id"):
                st.link_button(t("Continuar pagamento no Asaas","Continue payment on Asaas"),checkout_url(checkout["checkout_id"]),type="primary",width="stretch")
            elif checkout.get("state") in ("reserved","active"):
                st.info(t("Checkout em processamento. Aguarde a confirmação.","Checkout in progress. Await confirmation."))
            else:
                st.caption(t("Cartão de crédito, cobrança mensal recorrente pelo Asaas por até 12 meses, cancelável. O acesso pago depende da confirmação do pagamento.","Credit card, monthly recurring charges through Asaas for up to 12 months, cancellable. Paid access requires payment confirmation."))
                agree=st.checkbox(t("Autorizo iniciar a contratação da assinatura mensal.","I authorize starting the monthly subscription checkout."),key="ka_agree")
                if st.button(t("Assinar Starter no Asaas","Subscribe to Starter on Asaas"),type="primary",disabled=not agree or (account.get("plan")=="starter" and future(commercial.get("period_end"))),width="stretch"):
                    result=billing("create_checkout")
                    checkout_url(result.get("url"))
                    st.rerun()
        else:
            st.info(t("A assinatura estará disponível após a aprovação da sua conta.","Subscription is available after your account is approved."))


def privacy_view():
    with st.expander(t("Privacidade","Privacy")):
        opts=kinds()
        kind=st.selectbox(t("Tipo de solicitação","Request type"),list(opts),format_func=opts.get)
        if st.button(t("Registrar solicitação","Submit request")):
            rpc("ka_privacy_request",kind=kind)
            report(t("Solicitação registrada.","Request recorded."))
            st.rerun()
        for row in rpc("ka_privacy_mine"):
            st.caption(opts.get(row["kind"],row["kind"])+" · "+status_label(row["state"])+" · "+row["created_at"])
        parts={"account":t("Conta","Account"),"documents":t("Documentos","Documents"),"excerpts":t("Trechos","Excerpts"),"queries":t("Consultas","Queries"),"usage":t("Consumo","Usage"),"privacy":t("Privacidade","Privacy")}
        part=st.selectbox(t("Seção da exportação","Export section"),list(parts),format_func=parts.get)
        page=st.number_input(t("Página da exportação","Export page"),min_value=1,max_value=5001,value=1,step=1)
        if st.button(t("Preparar JSON","Prepare JSON")):
            rows=rpc("ka_privacy_export",section=part,page_offset=(int(page)-1)*20)
            st.download_button(t("Baixar JSON","Download JSON"),json.dumps(rows, ensure_ascii=False, indent=2),file_name=f"prime-{part}-{page}.json",mime="application/json")
        remove=st.checkbox(t("Confirmo a exclusão irreversível do meu histórico.","I confirm permanent deletion of my query history."),key="ka_clear_history")
        if st.button(t("Excluir meu histórico","Delete my history"),disabled=not remove):
            rpc("ka_privacy_clear_history")
            state.pop("ka_result",None)
            report(t("Histórico excluído; consumo registrado permanece.","History removed; recorded usage remains."))
            st.rerun()


def extract_document(file):
    name=file.name
    data=file.getvalue()
    if not 1<=len(data)<=5_000_000 or len(name)>255 or re.search(r"[\\/\x00-\x1f]",name) or not re.search(r"\.(pdf|docx|txt|md)$",name,re.I):
        raise ValueError()
    from knowledge_search import extract
    content=extract(name,data)
    pdf=isinstance(content,list)
    pages=content if pdf else [content]
    chunks=[]
    total=0
    for i,page in enumerate(pages,1):
        words=page.split()
        total+=len(words)
        if total>12600:
            raise ValueError()
        for j in range(0,len(words),70):
            text=" ".join(words[j:j+85])
            if len(chunks)>=180 or len(text)>8000:
                raise ValueError()
            chunks.append({"content":text,"page":i if pdf else None})
            if j+85>=len(words):
                break
    if not chunks:
        raise ValueError()
    return {"doc_name":name,"doc_hash":hashlib.sha256(data).hexdigest(),"source_bytes":len(data),"chunks":chunks}


STOP=set("que qual quais como para com por uma uns dos das nos nas seu sua seus suas este esta isso isto pelo pela em nao the and what which how are for with from into this that those these was were you your".split())


def words(value):
    s="".join(c for c in unicodedata.normalize("NFD",value) if unicodedata.category(c)!="Mn").lower()
    return re.findall(r"[^\W_]{3,}",s)


def search(question,records):
    terms=set(words(question))-STOP
    rows=[(r,Counter(words(r["content"]))) for r in records]
    df={term:sum(term in counts for _,counts in rows) for term in terms}
    scored=[]
    for record,counts in rows:
        score=sum(math.log(1+(len(rows)-df[term]+.5)/(df[term]+.5))*counts[term]/(counts[term]+1.2) for term in terms if counts[term])
        if score>0:
            scored.append((score,record))
    return [record for _,record in sorted(scored,key=lambda x:x[0],reverse=True)[:5]]


def ranked_search(question,records):
    # Preserve the existing Streamlit semantic model; use the commercial
    # keyword ranker if the local model is unavailable. No document is sent
    # to a model provider.
    try:
        from knowledge_search import retrieve
        rows=[(r["chunk_id"],r["name"],r["ordinal"],r["content"],r.get("page")) for r in records]
        picked,_,semantic=retrieve(question,rows,None)
        if semantic:
            refs={r["chunk_id"]:r for r in records}
            return [refs[r[0]] for r in picked],True
    except Exception:
        pass
    return search(question,records),False


def workspace(account):
    aid=account["id"]
    usage=rpc("ka_workspace_usage",aid=aid)
    records=rpc("ka_workspace_library",aid=aid)
    if not isinstance(records,list) or len(records)>180:
        raise ValueError()
    metrics=st.columns(3)
    for col,(label,key) in zip(metrics,[(t("Consultas no período","Queries this period"),"queries"),(t("Documentos","Documents"),"documents"),(t("Trechos","Excerpts"),"chunks")]):
        col.metric(label,f"{usage[key+'_used']}/{usage[key+'_limit']}")
    left,right=st.columns([4,7],gap="medium")
    with left,st.container(border=True):
        st.subheader(t("Base documental privada","Private document library"))
        st.caption(t("Arquivos são processados temporariamente no servidor Streamlit. Somente trechos extraídos são armazenados na base privada. Conserve os originais.","Files are processed temporarily on the Streamlit server. Only extracted excerpts are stored in the private library. Keep originals."))
        file=st.file_uploader(t("Documento (até 5 MB)","Document (up to 5 MB)"),type=["pdf","docx","txt","md"],key="ka_upload_"+str(state.get("ka_upload_id",0)))
        consent=st.checkbox(t("Confirmo que tenho autorização para processar e armazenar os trechos deste documento.","I confirm authorization to process and store excerpts from this document."),key="ka_upload_consent_"+str(state.get("ka_upload_id",0)))
        if st.button(t("Adicionar documento","Add document"),disabled=not(file and consent),width="stretch",type="primary"):
            result=rpc("ka_workspace_add",aid=aid,**extract_document(file))
            if not isinstance(result.get("created"),bool):
                raise ValueError()
            state.ka_upload_id=state.get("ka_upload_id",0)+1
            state.pop("ka_result",None)
            report(t("Documento adicionado.","Document added.") if result["created"] else t("Documento já existente.","Document already exists."))
            st.rerun()
        docs={r["document_id"]:r["name"] for r in records}
        if docs:
            with st.expander(t("Gerenciar documentos","Manage documents")):
                did=st.selectbox(t("Documento","Document"),list(docs),format_func=docs.get)
                confirm=st.checkbox(t("Confirmo a remoção dos trechos e do histórico vinculado.","I confirm removal of excerpts and associated history."),key="ka_remove_doc")
                if st.button(t("Excluir documento","Delete document"),disabled=not confirm):
                    rpc("ka_workspace_delete",aid=aid,did=did)
                    state.pop("ka_result",None)
                    report(t("Documento removido.","Document removed."))
                    st.rerun()
    with right,st.container(border=True):
        st.subheader(t("Consultar documentos","Search documents"))
        st.caption(t("Busca semântica no servidor com fallback por palavras-chave e referências verificáveis. Nenhum documento é enviado à IA generativa externa.","Server-side semantic search with keyword fallback and verifiable references. Documents are not sent to external generative AI."))
        for c,pair in zip(st.columns(3),[("Quais são os temas centrais?","What are the key themes?"),("Resuma os pontos principais.","Summarize the main points."),("Quais riscos são citados?","Which risks are mentioned?")]):
            c.button(t(*pair),on_click=lambda value=t(*pair):state.update(ka_question=value),width="stretch",disabled=not docs)
        question=st.text_area(t("Pergunta","Question"),max_chars=2000,key="ka_question")
        first,second=st.columns([2,1])
        def clear_question():
            state.ka_question=""
            state.pop("ka_result",None)
            state.pop("ka_semantic",None)
        second.button(t("Nova consulta","New query"),on_click=clear_question,width="stretch")
        if first.button(t("Consultar","Search"),type="primary",width="stretch",disabled=not docs or not question.strip() or usage["queries_used"]>=usage["queries_limit"]):
            rid=str(uuid.uuid4())
            state.pop("ka_result",None)
            if rpc("ka_workspace_reserve",aid=aid,request_id=rid,query_text=question.strip()) is not True:
                raise ValueError()
            try:
                fresh=rpc("ka_workspace_library",aid=aid)
                picked,semantic=ranked_search(question.strip(),fresh)
                ids=[r["chunk_id"] for r in picked]
                result=rpc("ka_workspace_finish",aid=aid,request_id=rid,chunk_ids=ids,failed=False)
                if [r["chunk_id"] for r in result]!=ids:
                    raise ValueError()
                state.ka_result=ids
                state.ka_semantic=semantic
                report(t("Consulta concluída.","Search complete.") if ids else t("Nenhum trecho encontrado.","No matching excerpts."))
                st.rerun()
            except (ApiError,ValueError):
                try:
                    rpc("ka_workspace_finish",aid=aid,request_id=rid,chunk_ids=[],failed=True)
                except ApiError:
                    pass
                raise
        if "ka_result" in state:
            by_id={r["chunk_id"]:r for r in records}
            st.subheader(t("Resposta e fontes","Answer and sources"))
            if not state.get("ka_semantic"):
                st.caption(t("Busca por palavras-chave.","Keyword search."))
            for i,cid in enumerate(state.ka_result,1):
                r=by_id.get(cid)
                if not r:
                    continue
                label=f"[{i}] {r['name']} · {t('trecho','excerpt')} {r['ordinal']}"
                if r.get("page"):
                    label+=f" · {t('pág.','p.')} {r['page']}"
                with st.expander(label,expanded=i==1):
                    st.text(r["content"])
        with st.expander(t("Histórico individual","Individual history")):
            page=st.number_input(t("Página","Page"),min_value=1,max_value=2001,step=1,key="ka_history_page")
            for item in rpc("ka_workspace_history",aid=aid,page_offset=(page-1)*20):
                st.write(item["question"])
                st.caption(item["created_at"]+" · "+item["status"])
                if item.get("answer"):
                    st.text(item["answer"])
                for ref in item.get("source_refs") or []:
                    st.caption(f"{ref['name']} · {t('trecho','excerpt')} {ref['ordinal']}"+(f" · {t('pág.','p.')} {ref['page']}" if ref.get("page") else ""))


def admin_view(commercial,checkout):
    with st.container(border=True):
        st.subheader(t("Administração de clientes","Customer administration"))
        st.caption(t("Apenas metadados de contas, sem acesso aos documentos dos clientes.","Account metadata only; no access to customer documents."))
        if checkout.get("ready"):
            st.success(t("Checkout do Knowledge habilitado.","Knowledge checkout enabled."))
        elif st.button(t("Ativar checkout do Knowledge (sem cobrança)","Enable Knowledge checkout (no charge)")):
            if billing("setup").get("ready") is not True:
                raise ValueError()
            report(t("Checkout ativado. Nenhuma cobrança criada.","Checkout enabled. No charge created."))
            st.rerun()
        if st.button(t("Validar conexão Asaas (sem cobrança)","Validate Asaas connection (no charge)")):
            r=call("/api/asaas-status",token=state.ka_token,billing=True)
            if r.get("connected") is True:
                st.success(t("Asaas: conexão validada. Nenhuma cobrança criada.","Asaas: connected. No charge created."))
            else:
                st.error(t("Asaas não validado.","Asaas not validated."))
        page=st.number_input(t("Página de clientes","Customer page"),min_value=1,max_value=2001,step=1,key="ka_admin_page")
        for a in rpc("ka_admin_list",page_offset=(page-1)*50):
            aid=a["id"]
            with st.container(border=True):
                st.subheader(a["name"])
                st.write(status_label(a["status"]))
                st.caption(aid)
                cols=st.columns(2)
                for col,(s,label) in zip(cols,[("approved",t("Aprovar","Approve")),("blocked",t("Bloquear","Block"))]):
                    if col.button(label,key=aid+s,disabled=a["status"]==s):
                        rpc("ka_admin_set_status",target_account=aid,desired_status=s)
                        report(t("Situação atualizada.","Account updated."))
                        st.rerun()
                if commercial.get("enabled"):
                    with st.expander(t("Assinatura e conciliação Asaas","Subscription and Asaas reconciliation")):
                        st.caption(t("Cobrança avulsa no Asaas, com esta referência exata. Não cobre um período ainda vigente.","Detached Asaas payment with this exact reference. Do not charge an active period."))
                        st.code("PRIME-KA STARTER | "+aid,language=None)
                        st.write(t("Valor esperado: ","Expected amount: ")+price(commercial["price_cents"]))
                        ref=st.text_input(t("Identificador da cobrança Asaas (pay_...)","Asaas payment ID (pay_...)"),max_chars=104,key="ka_pay_"+aid)
                        payer=st.checkbox(t("Conferi o titular e autorizo a conciliação.","I verified the payer and authorize reconciliation."),key="ka_payer_"+aid)
                        if st.button(t("Verificar pagamento e ativar período","Verify payment and activate period"),key="ka_reconcile_"+aid,disabled=not payer or a["status"]!="approved"):
                            if not re.fullmatch(r"pay_[\w-]{1,100}",ref.strip(),re.ASCII):
                                raise ValueError()
                            r=call("/api/reconcile",{"aid":aid,"payment_id":ref.strip(),"confirmed":True},state.ka_token,billing=True)
                            if not isinstance(r.get("created"),bool):
                                raise ValueError()
                            report(t("Pagamento confirmado e período ativado.","Payment confirmed and period activated.") if r["created"] else t("Pagamento já registrado; nenhuma alteração.","Payment already recorded; no change."))
                            st.rerun()
                        if a.get("plan_code")=="starter":
                            desired=st.selectbox(t("Alterar acesso","Change access"),["paused","past_due","canceled","active"],format_func=status_label,key="ka_access_"+aid)
                            if st.button(t("Aplicar (não altera cobrança Asaas)","Apply (does not alter Asaas charge)"),key="ka_apply_"+aid):
                                rpc("ka_admin_pause_paid",aid=aid,desired=desired)
                                st.rerun()
        with st.expander(t("Solicitações de privacidade","Privacy requests")):
            page=st.number_input(t("Página de solicitações","Request page"),min_value=1,max_value=2001,step=1,key="ka_privacy_page")
            for r in rpc("ka_privacy_admin_list",page_offset=(page-1)*50):
                rid=r["id"]
                st.write(r["name"]+" · "+kinds().get(r["kind"],r["kind"])+" · "+status_label(r["state"]))
                st.caption(r["created_at"])
                if r["state"]=="pending" and st.button(t("Iniciar análise","Start review"),key="ka_review_"+rid):
                    rpc("ka_privacy_admin_update",rid=rid,desired="in_progress")
                    st.rerun()
                if r["state"]=="in_progress":
                    confirm=st.checkbox(t("Atendimento e comunicação concluídos.","Request fulfilled and communicated."),key="ka_review_confirm_"+rid)
                    if st.button(t("Registrar conclusão","Mark resolved"),disabled=not confirm,key="ka_resolve_"+rid):
                        rpc("ka_privacy_admin_update",rid=rid,desired="resolved")
                        st.rerun()


st.html("""<style>
.stApp{background:radial-gradient(ellipse at 74% 0,#122136 0,transparent 45%),#070b13;color:#f5f5f5}
[data-testid="stHeader"]{background:#070b13;border-bottom:1px solid #233749}
.stMainBlockContainer{max-width:1320px;padding:4rem clamp(1.25rem,4vw,3.5rem) 2.5rem}
.hero{background:radial-gradient(ellipse at 85% 20%,#2489cd25,transparent 50%),linear-gradient(110deg,#0a1422,#102a44);border:1px solid #315673;border-radius:15px;padding:28px 36px;box-shadow:0 16px 48px #0003;margin:2px 0 12px}
.hero b{color:#75caff;font:650 12px Inter,system-ui,sans-serif;letter-spacing:2px}
.hero h1{font:750 clamp(28px,4vw,49px)/1.13 Inter,system-ui,sans-serif;color:#f5f5f5;letter-spacing:-.045em;padding:8px 0;margin:0}
.hero span{color:#c0d2e2;font:400 16px/1.5 Inter,system-ui,sans-serif}
[data-testid="stVerticalBlockBorderWrapper"],[data-testid="stForm"]{background:linear-gradient(155deg,#132031,#0b1421);border:1px solid #2b465c!important;border-radius:12px!important;box-shadow:0 8px 26px #0002}
[data-testid="stForm"]{max-width:720px;width:100%;margin:0 auto;padding:20px!important}
[data-testid="stFileUploaderDropzone"]{background:#0a1725;border:1px dashed #375b78;border-radius:9px}
[data-testid="stExpander"] details{background:#0b1521;border:1px solid #2b465c;border-radius:9px}
.stButton button,[data-testid="stFormSubmitButton"] button{min-height:44px;border-radius:8px;font-weight:600}
.stMainBlockContainer a{color:#75caff;text-underline-offset:3px}
@media(max-width:760px){.stMainBlockContainer{padding:3.5rem 1rem 1.5rem}.hero{padding:22px}.hero b{font-size:10px}.hero h1{font-size:30px}.hero span{font-size:14px}}
</style>""")
bar=st.columns([4,1])
with bar[0]:
    st.radio("Idioma / Language",["PT","EN"],horizontal=True,key="lang")
with bar[1]:
    if state.get("ka_token"):
        st.button(t("Sair","Sign out"),on_click=logout)
st.html('<div class="hero"><b>PRIME PERFORMANCE DIGITAL</b><h1>AI Knowledge Assistant</h1><span>'+t("Área do cliente","Customer workspace")+"</span></div>")
if state.get("ka_notice"):
    level,message=state.pop("ka_notice")
    getattr(st,level)(message)
if not state.get("ka_token"):
    auth_view()
else:
    try:
        user=call("/auth/v1/user",token=state.ka_token,method="GET")
        if not user.get("id") or not user.get("email_confirmed_at"):
            raise ApiError(401)
        if rpc("ka_release_state")!="production":
            raise ApiError(403)
        account=rpc("ka_my_account")
        admin=rpc("ka_is_admin") is True
        commercial=rpc("ka_commercial_status")
        checkout=rpc("ka_checkout_status")
        with st.container(border=True):
            st.subheader(t("Minha conta","My account"))
            if account:
                st.write(account["name"])
                st.write(status_label(account["status"]))
                if account.get("access_granted"):
                    st.success(t("Acesso autorizado.","Access authorized."))
                else:
                    st.info(t("Aguarde a aprovação administrativa.","Await administrative approval.") if account["status"]=="pending" else t("Acesso indisponível.","Access unavailable."))
                if account.get("trial_ends_at"):
                    st.caption(t("Término da demonstração: ","Trial ends: ")+account["trial_ends_at"])
            else:
                with st.form("ka_enrollment"):
                    name=st.text_input(t("Nome do cliente ou empresa","Customer or company name"),max_chars=120).strip()
                    if st.form_submit_button(t("Solicitar acesso","Request access"),type="primary"):
                        if not 2<=len(name)<=120:
                            raise ValueError()
                        rpc("ka_enroll",account_name=name)
                        st.rerun()
        if account:
            plan_view(account,commercial,checkout)
            privacy_view()
            if account.get("access_granted"):
                workspace(account)
        if admin:
            admin_view(commercial,checkout)
    except (ApiError,ValueError) as exc:
        show_error(exc)
st.markdown("[Prime Performance Digital](https://primeperformancedigital.com.br/)")
