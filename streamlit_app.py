import hmac
import html
import re
import os
import time

import streamlit as st
from knowledge_search import add, retrieve, generate

st.set_page_config(page_title="AI Knowledge Assistant · Prime Performance", layout="wide",
                   page_icon="📚")
state = st.session_state


def render_answer(answer, sources):
    def citation(match):
        labels = []
        for item in match[1].split(","):
            index = int(item)
            if not 1 <= index <= len(sources):
                return match[0]
            row = sources[index - 1]
            label = f"[{index}]"
            if len(row) > 4 and row[4]:
                label += f" {t('pág.', 'p.')} {row[4]}"
            labels.append(label)
        return " · ".join(labels)

    answer = re.sub(r"(?i)(?<=\])\s*\((?:pág|page|p)s?\.?\s*\d+(?:[-–, ]+\d+)*\)", "", answer)
    annotated = re.sub(r"\[(\d{1,3}(?:,\s*\d{1,3})*)\]", citation, answer)
    # Escape all model output before adding only our own formatting.
    safe = html.escape(annotated)
    safe = re.sub(r"(?m)^[ \t]*[*-][ \t]+", "• ", safe)
    safe = re.sub(r"\*\*([^*\n]+)\*\*", r"<strong>\1</strong>", safe)
    safe = re.sub(r"(?m)^#{1,6} (.+)$", r"<strong>\1</strong>", safe)
    safe = re.sub(r"(?<!\*)\*(?!\s)([^*\n]+?)(?<!\s)\*(?!\*)", r"<em>\1</em>", safe)
    st.html(f'<div style="white-space:pre-wrap;overflow-wrap:anywhere;line-height:1.65">{safe}</div>')
    return annotated


def secret(name):
    try:
        return str(st.secrets.get(name, os.getenv(name, "")))
    except FileNotFoundError:
        return os.getenv(name, "")


def reset_library():
    state.rows = []
    state.vectors = None
    state.result = None
    state.upload_id = state.get("upload_id", 0) + 1
    state.question = ""
    state.consent = False


def logout():
    state.clear()


def select_query(text):
    state.question = text
    state.consent = False


def forget_consent():
    state.consent = False


def t(pt, en):
    return en if state.lang == "EN" else pt


st.html("""<style>
.stMainBlockContainer{max-width:1230px;padding-top:3.5rem}
.hero{background:repeating-radial-gradient(ellipse at 95% 30%,transparent 0 17px,#9995ed20 18px,transparent 19px),linear-gradient(112deg,#101940,#30276c);padding:26px 30px;border-radius:20px;margin-bottom:12px}
.hero b{color:#ffda71;font:700 11px system-ui;letter-spacing:2px}
.hero h1{font:700 clamp(24px,4vw,40px)/1.15 system-ui;color:white;letter-spacing:-1px;padding:8px 0}
.hero span{color:#e1e6ff;font:400 15px system-ui}
[data-testid="stVerticalBlockBorderWrapper"]{background:white;border-radius:16px}
.stButton button{min-height:44px}
@media(max-width:640px){.hero{padding:18px}.stMainBlockContainer{padding:3.5rem 1rem 1rem}}
</style>""")
st.radio("Idioma / Language", ["PT", "EN"], horizontal=True, key="lang", on_change=forget_consent)
st.html("""<div class="hero"><b>PRIME PERFORMANCE DIGITAL</b><h1>AI Knowledge Assistant</h1><span>"""
        + t("Consulte seus documentos e confira os trechos de origem.",
            "Ask your documents and review the original excerpts.") + "</span></div>")
password = secret("APP_PASSWORD")
if len(password.strip()) < 16:
    st.warning(t("Acesso desativado. Configure APP_PASSWORD nos Secrets do Streamlit.",
                 "Access disabled. Set APP_PASSWORD in Streamlit Secrets."))
    st.stop()

if not state.get("authenticated"):
    with st.form("signin", clear_on_submit=True):
        st.subheader(t("Acesso restrito", "Restricted access"))
        supplied = st.text_input(t("Senha de acesso", "Access password"), type="password")
        if st.form_submit_button(t("Entrar", "Sign in"), type="primary"):
            if time.monotonic() < state.get("retry", 0):
                st.warning(t("Aguarde alguns segundos.", "Wait a few seconds."))
            elif hmac.compare_digest(supplied.encode(), password.encode()):
                state.authenticated = True
                reset_library()
                st.rerun()
            else:
                state.retry = time.monotonic() + 3
                st.error(t("Senha incorreta.", "Incorrect password."))
    st.stop()

key = secret("ALURA_AGENTE_API_KEY").strip()
library, workspace = st.columns([4, 7], gap="medium")
with library, st.container(border=True):
    st.subheader(t("Base de documentos", "Document library"))
    st.caption(t("Base temporária. Guarde os originais. Até 5 arquivos por envio, 5 MB cada.",
                 "Temporary library. Keep originals. Up to 5 files per batch, 5 MB each."))
    files = st.file_uploader("PDF · TXT · MD · DOCX", type=["pdf", "txt", "md", "docx"],
                             accept_multiple_files=True, key=f"files_{state.upload_id}")
    if st.button(t("Adicionar à base", "Add to library"), disabled=not files, width="stretch"):
        try:
            updated = add(files, state.rows)
        except Exception:
            st.error(t("Confira o formato e o texto. Limites de 150 páginas por PDF e 180 trechos por sessão.",
                       "Check file format and text. Limit of 150 pages per PDF and 180 excerpts per session."))
        else:
            state.notice = updated != state.rows
            state.rows, state.vectors, state.result = updated, None, None
            state.upload_id += 1
            forget_consent()
            st.rerun()
    if "notice" in state:
        n = state.pop("notice")
        st.success(t("Base atualizada.", "Library updated.") if n else
                   t("Arquivos já adicionados.", "Files already added."))
    names = {row[0]: row[1] for row in state.rows}
    st.write(t(f"Documentos · {len(names)}   /   Trechos · {len(state.rows)}",
               f"Documents · {len(names)}   /   Excerpts · {len(state.rows)}"))
    if any(len(r) == 4 and r[1].lower().endswith(".pdf") for r in state.rows):
        st.info(t("Reenvie os PDFs antigos e clique em Adicionar à base para incluir as páginas nas fontes.",
                  "Upload older PDFs again and add them to the library to include page numbers."))
    for name in names.values():
        st.text(name)
    with st.expander(t("Gerenciar base", "Manage library")):
        confirm = st.checkbox(t("Confirmo a limpeza desta sessão", "Clear this session's library"),
                              key=f"confirm_{state.upload_id}")
        st.button(t("Limpar base", "Clear library"), on_click=reset_library, disabled=not confirm)

with workspace, st.container(border=True):
    st.subheader(t("Pergunte aos documentos", "Ask your documents"))
    for col, pair in zip(st.columns(3), [
        ("Quais são os temas centrais?", "What are the key themes?"),
        ("Resuma os pontos principais.", "Summarize the main points."),
        ("Quais riscos são citados?", "Which risks are mentioned?")]):
        col.button(t(*pair), on_click=select_query, args=(t(*pair),), width="stretch")
    question = st.text_area(t("Pergunta", "Question"), key="question", max_chars=2000,
                            on_change=forget_consent)
    if key:
        st.checkbox(t("Enviar esta pergunta e até cinco trechos ao Gemini para gerar a resposta.",
                      "Send this question and up to five excerpts to Gemini to generate an answer."),
                    key="consent")
    else:
        st.caption(t("Busca local com trechos originais. Gemini desativado.",
                     "Local search with original excerpts. Gemini disabled."))
    def submit():
        state.pending = (state.question.strip(), bool(key and state.consent))
        forget_consent()
        state.result = None

    def clear_query():
        select_query("")
        state.result = None

    first, second = st.columns([2, 1])
    first.button(t("Consultar", "Search"), type="primary", width="stretch", on_click=submit,
                 disabled=not state.rows or not question.strip())
    second.button(t("Nova consulta", "New query"), width="stretch", on_click=clear_query)
    if "pending" in state:
        query, allow = state.pop("pending")
        with st.spinner(t("Consultando a base…", "Searching documents…")):
            sources, state.vectors, semantic = retrieve(query, state.rows, state.vectors)
            answer = None
            state.failure = "empty"
            if allow and sources:
                try:
                    answer = generate(key, query, sources, state.lang == "EN")
                except Exception as exc:
                    code = getattr(exc, "code", None)
                    state.failure = code if isinstance(code, int) else "connection"
            state.result = (query, answer, sources, semantic, allow)
    st.subheader(t("Resposta e fontes", "Answer and sources"))
    if state.result:
        query, answer, sources, semantic, allow = state.result
        st.text(query)
        if not semantic:
            st.warning(t("Modelo indisponível. Busca por palavras-chave.",
                         "Model unavailable. Using keyword search."))
        if not sources:
            st.info(t("Nenhum trecho encontrado.", "No matching excerpts."))
        elif allow and not answer:
            issues = {
                400: ("Pedido recusado. Confira a chave e os parâmetros.", "Check the key and request parameters."),
                401: ("Verifique a chave no AI Studio.", "Verify the key in AI Studio."),
                403: ("Confira as permissões da chave e do projeto.", "Check key and project permissions."),
                404: ("Modelo indisponível para este projeto.", "Model unavailable for this project."),
                429: ("Limite de uso atingido. Confira as cotas no AI Studio.", "Usage limit reached. Check AI Studio quotas."),
                "empty": ("Sem texto na resposta. Reformule a pergunta.", "Empty response. Rephrase the question."),
                "connection": ("Falha de conexão ou do aplicativo.", "Connection or application error."),
            }
            status = state.get("failure", "connection")
            label = f"Gemini ({status})" if isinstance(status, int) else "Gemini"
            detail = issues.get(status, ("Falha no serviço. Tente mais tarde.", "Service error. Try later."))
            st.warning(f"{label} · {t(*detail)}")
        if answer:
            answer = render_answer(answer, sources)
            st.caption(t("Os números entre colchetes identificam as fontes abaixo.",
                         "Numbers in brackets refer to the sources below."))
        report = [query, answer or ""]
        for i, (_, name, number, text, *pages) in enumerate(sources, 1):
            ref = f"[{i}] {name} · {t('trecho', 'excerpt')} {number}"
            if pages and pages[0]:
                ref += f" · {t('pág.', 'p.')} {pages[0]}"
            report.extend([ref, text])
            with st.expander(ref, expanded=i == 1):
                st.text(text)
        if sources:
            with st.expander(t("Copiar consulta e fontes", "Copy query and sources")):
                st.code("\n\n".join(report), language=None, wrap_lines=True)
    else:
        st.caption(t("Adicione um documento e envie uma pergunta.", "Add a document and ask a question."))

st.button(t("Sair e limpar sessão", "Sign out and clear session"), on_click=logout)
st.markdown("[A solution by Prime Performance Digital](https://primeperformancedigital.com.br/)")
