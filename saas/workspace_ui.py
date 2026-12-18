"""Bilingual local RAG workspace for an approved development account."""
import sys
from uuid import uuid4
from pathlib import Path

import streamlit as st
from auth_client import ApiError
from workspace_client import prepare_upload, local_query
from originals_client import persist_original, delete_with_original
from generation_client import guarded_generate, generation_config_issue


def workspace(client, token, account, t, show_error, originals_enabled=False,
              generation_enabled=False,generation_gate="",gemini_key="",admin=False,production=False):
    aid = account["id"]
    st.subheader(t("Base documental privada", "Private document library"))
    if originals_enabled:
        st.caption(t("Trechos e originais podem ser armazenados no ambiente privado de teste.",
                     "Excerpts and originals can be stored in the private test environment."))
    elif production:
        st.caption(t("Somente trechos extraídos são armazenados. Conserve os originais. "
                     "A consulta utiliza busca local, sem enviar trechos ao Gemini.",
                     "Only extracted text is stored. Keep the originals. Retrieval runs locally without sending excerpts to Gemini."))
    else:
        st.caption(t("Somente trechos extraídos são persistidos. Conserve seus arquivos originais. "
                 "Use documentos fictícios ou de teste neste ambiente.",
                 "Only extracted text is persisted. Keep your original files. "
                 "Use fictional or test documents in this environment."))
    try:
        usage = client.usage(token, aid)
        records = client.library(token, aid)
        originals = {o["document_id"]:o for o in client.originals(token,aid)}
    except ApiError as err:
        show_error(err)
        return
    with st.container(border=True):
        cols = st.columns(3)
        cols[0].metric(t("Consultas no período", "Queries this period"), f"{usage['queries_used']}/{usage['queries_limit']}")
        cols[1].metric(t("Documentos", "Documents"), f"{usage['documents_used']}/{usage['documents_limit']}")
        cols[2].metric(t("Trechos", "Excerpts"), f"{usage['chunks_used']}/{usage['chunks_limit']}")
        st.caption(t("Limites provisórios de desenvolvimento. Tentativas de consulta consomem a cota mesmo em caso de falha.",
                     "Provisional development limits. Query attempts consume quota even when they fail."))

    # Import the existing demo's retrieval implementation without changing its files.
    root = str(Path(__file__).resolve().parents[1])
    if root not in sys.path:
        sys.path.insert(0, root)
    try:
        from knowledge_search import add, retrieve, generate
    except ImportError:
        st.warning(t("Dependências de extração e busca indisponíveis.", "Extraction and retrieval dependencies unavailable."))
        return

    with st.form("ka_upload", clear_on_submit=True):
        file = st.file_uploader(t("Documento (até 5 MB)", "Document (up to 5 MB)"),
                                type=["pdf", "docx", "txt", "md"], accept_multiple_files=False)
        allow = st.checkbox(t("Confirmo que tenho autorização para armazenar os trechos deste documento.",
                              "I confirm that I am authorized to store excerpts from this document."))
        store_original = st.checkbox(t("Salvar também o arquivo original autorizado no Storage privado.",
                                       "Also save the authorized original file in private Storage.")) if originals_enabled else False
        submitted = st.form_submit_button(t("Adicionar documento", "Add document"), type="primary")
        if submitted:
            if not file or not allow:
                st.warning(t("Selecione um documento e confirme a autorização.", "Select a document and confirm authorization."))
            else:
                try:
                    name, digest, size, chunks = prepare_upload(file, add)
                    result = client.add_document(token, aid, name, digest, size, chunks)
                    notice = "created" if result["created"] else "duplicate"
                    if store_original:
                        try:
                            persist_original(client, token, aid, result["id"], file.getvalue(), digest)
                            notice = "original"
                        except (ApiError, ValueError):
                            notice = "original_pending"
                    st.session_state.ka_upload_notice = notice
                    st.rerun()
                except (ApiError, ValueError):
                    st.error(t("Não foi possível adicionar. Verifique o formato, tamanho e limites.",
                               "Unable to add. Check the format, size and limits."))
                except Exception:
                    st.error(t("Falha na extração. Use outro documento de teste.", "Extraction failed. Use another test document."))
    notice = st.session_state.pop("ka_upload_notice", None)
    if notice == "original":
        st.success(t("Trechos e arquivo original armazenados.", "Excerpts and original file stored."))
    elif notice == "original_pending":
        st.warning(t("Trechos armazenados; original não confirmado. Reenvie o mesmo arquivo para tentar novamente.",
                     "Excerpts stored; original not confirmed. Reupload the same file to retry."))
    elif notice:
        st.success(t("Documento adicionado.", "Document added.") if notice == "created"
                   else t("Documento já existente.", "Document already exists."))

    docs = {r["document_id"]: r["name"] for r in records}
    if docs:
        with st.expander(t("Gerenciar documentos", "Manage documents")):
            target = st.selectbox(t("Documento", "Document"), list(docs), format_func=lambda value: docs[value])
            original = originals.get(target)
            if original:
                st.text(t("Estado do original: ", "Original state: ") + original["state"])
            confirm = st.checkbox(t("Remover arquivo original (se armazenado), trechos e histórico vinculado",
                                    "Remove original file (if stored), excerpts and linked history"))
            if st.button(t("Excluir documento", "Delete document"), disabled=not confirm):
                try:
                    delete_with_original(client, token, aid, target)
                    st.rerun()
                except ApiError as err:
                    show_error(err)

    st.subheader(t("Consultar documentos", "Search documents"))
    issue = generation_config_issue(generation_enabled,generation_gate,gemini_key)
    generation_ready = issue is None
    st.caption(t("Busca semântica local (com alternativa por palavras-chave).",
                 "Local semantic retrieval (with keyword fallback)."))
    if not generation_ready:
        st.caption(t("Gemini desativado.", "Gemini disabled."))
        if admin:
            st.caption({"disabled":t("Admin: KA_GEMINI_ENABLED está desativado.","Admin: KA_GEMINI_ENABLED is off."),
                        "gate":t("Admin: credencial interna ausente ou em formato inválido.","Admin: internal credential missing or malformed."),
                        "key":t("Admin: chave Gemini ausente ou marcador não substituído.","Admin: Gemini key missing or placeholder not replaced.")}[issue])
    with st.form("ka_query", clear_on_submit=True):
        question = st.text_area(t("Pergunta", "Question"), max_chars=2000)
        consent = st.checkbox(t("Enviar esta pergunta e até cinco trechos ao Gemini para gerar uma resposta. Use apenas dados fictícios.",
                                "Send this question and up to five excerpts to Gemini to generate an answer. Use only fictional data.")) if generation_ready else False
        search = st.form_submit_button(t("Consultar", "Search"), type="primary",
                                       disabled=not docs or usage["queries_used"]>=usage["queries_limit"])
    if search:
        try:
            request_id = str(uuid4())
            selected, semantic = local_query(client, token, aid, question, retrieve, request_id)
            if consent and selected:
                try:
                    answer = guarded_generate(client,token,aid,request_id,generation_gate,gemini_key,
                                              True,generate,st.session_state.lang=="EN")
                    st.subheader(t("Resposta gerada", "Generated answer"))
                    st.text(answer.replace("**",""))
                    st.caption(t("Confira as referências nos trechos. A IA pode cometer erros.",
                                 "Check references against the excerpts. AI can make mistakes."))
                except ApiError:
                    st.warning(t("Geração indisponível ou limite atingido. Veja os trechos locais.",
                                 "Generation unavailable or limit reached. See local excerpts."))
            if not semantic:
                st.warning(t("Busca por palavras-chave.", "Keyword search."))
            if not selected:
                st.info(t("Nenhum trecho encontrado.", "No matching excerpts."))
            for i, item in enumerate(selected, 1):
                label = f"[{i}] {t('trecho','excerpt')} {item['ordinal']}"
                if item["page"]:
                    label += f" · {t('pág.','p.')} {item['page']}"
                with st.expander(label, expanded=i == 1):
                    st.text(item["name"])
                    st.text(item["content"])
        except (ApiError, ValueError) as err:
            show_error(err)

    with st.expander(t("Histórico individual", "Individual history")):
        page = int(st.number_input(t("Página do histórico", "History page"), 1, 5001, 1, step=1))
        try:
            history = client.history(token, aid, (page - 1) * 20)
            for item in history:
                with st.container(border=True):
                    st.text(item["question"])
                    status = {"reserved":t("Tentativa registrada","Attempt registered"),
                              "local_only":t("Busca local","Local retrieval"),
                              "error":t("Falha","Failed"),"success":t("Resposta gerada","Generated answer")}.get(item["status"],item["status"])
                    st.caption(f"{item['created_at']} · {status}")
                    if item.get("answer"):
                        st.text(item["answer"].replace("**",""))
                    for ref in item["source_refs"]:
                        st.text(f"{ref['name']} · {t('trecho','excerpt')} {ref['ordinal']}"
                                + (f" · {t('pág.','p.')} {ref['page']}" if ref["page"] else ""))
            if not history:
                st.info(t("Nenhuma consulta.", "No queries."))
        except ApiError as err:
            show_error(err)
