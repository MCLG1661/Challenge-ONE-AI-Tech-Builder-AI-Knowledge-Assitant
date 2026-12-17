"""Bilingual commercial controls and privacy request queue; no automatic charges."""
import json
import streamlit as st
from auth_client import ApiError


def commercial_status(client, token):
    """The deployed app remains usable before the additive upgrade is applied."""
    try:
        return client.commercial_status(token)
    except ApiError:
        return None


def kind_label(kind,t):
    return {"access_export":t("Acesso ou exportação","Access or export"),
            "correction":t("Correção","Correction"),"deletion":t("Exclusão","Deletion"),
            "consent_withdrawal":t("Revogação de consentimento","Withdraw consent"),
            "other":t("Outro direito","Other right")}.get(kind,kind)


def status_label(state,t):
    return {"pending":t("Pendente","Pending"),"in_progress":t("Em análise","In review"),
            "resolved":t("Concluído","Resolved"),"active":t("Ativa","Active"),
            "trialing":t("Demonstração","Trial"),"past_due":t("Pagamento pendente","Past due"),
            "paused":t("Pausada","Paused"),"canceled":t("Cancelada","Canceled"),
            "expired":t("Expirada","Expired")}.get(state,state)


def customer_commercial(client,token,account,config,t,show_error):
    if not account or config is None:
        return
    with st.expander(t("Plano e privacidade","Plan and privacy")):
        st.text(t("Plano atual: ","Current plan: ")+str(account.get("plan") or t("Sem plano","No plan")))
        if config.get("subscription_status"):
            st.text(status_label(config["subscription_status"],t))
        if config.get("period_end"):
            st.caption(t("Fim do período (UTC): ","Period end (UTC): ")+str(config["period_end"]))
        if config.get("enabled"):
            price=config.get("price_cents")
            if type(price) is int and price>0:
                st.write(t("Starter mensal: ","Monthly Starter: ")+f"BRL {price/100:.2f}")
                st.caption(t("Pagamento através do Asaas após contato com a Prime. "
                             "Acesso ativado após reconciliação; nenhum pagamento automático nesta tela.",
                             "Payment through Asaas after contacting Prime. "
                             "Access starts after reconciliation; no automatic payment on this page."))
        else:
            st.caption(t("Comercialização ainda não habilitada neste ambiente.","Commercial sales are not enabled in this environment."))
        st.markdown("[Prime Performance Digital](https://primeperformancedigital.com.br/)")
        st.divider()
        st.write(t("Seus dados","Your data"))
        st.caption(t("Solicite acesso/exportação, correção, exclusão ou revogação de consentimento. "
                     "O pedido é registrado para análise; não significa exclusão automática.",
                     "Request access/export, correction, deletion or consent withdrawal. "
                     "Your request is recorded for review; it does not automatically delete data."))
        with st.form("ka_privacy_request"):
            kind=st.selectbox(t("Tipo de solicitação","Request type"),
                ("access_export","correction","deletion","consent_withdrawal","other"),
                format_func=lambda k:kind_label(k,t))
            if st.form_submit_button(t("Registrar solicitação","Submit request")):
                try:
                    client.privacy_request(token,kind)
                    st.success(t("Solicitação registrada.","Request recorded."))
                except ApiError as err:
                    show_error(err)
        try:
            for row in client.privacy_mine(token):
                st.text(f"{kind_label(row['kind'],t)} · {status_label(row['state'],t)} · {row['created_at']}")
        except ApiError as err:
            show_error(err)
        st.caption(t("Exportação de dados da aplicação, por seção e página; arquivos originais e dados do provedor devem ser solicitados acima.",
                     "Export application data by section/page; request original files and provider data above."))
        section=st.selectbox(t("Seção da exportação","Export section"),
            ("account","documents","excerpts","queries","usage","privacy"),
            format_func=lambda x:{"account":t("Conta","Account"),"documents":t("Documentos","Documents"),
                "excerpts":t("Trechos","Excerpts"),"queries":t("Consultas","Queries"),
                "usage":t("Consumo","Usage"),"privacy":t("Privacidade","Privacy")}[x])
        page=int(st.number_input(t("Página da exportação","Export page"),1,5001,1,key="export_page"))
        if st.button(t("Preparar exportação","Prepare export")):
            try:
                rows=client.privacy_export(token,section,(page-1)*20)
                st.download_button(t("Baixar JSON","Download JSON"),json.dumps(rows,ensure_ascii=False,indent=2),
                    file_name=f"prime-{section}-{page}.json",mime="application/json",on_click="ignore")
            except ApiError as err:
                show_error(err)
        confirm=st.checkbox(t("Confirmo a exclusão do meu histórico de consultas (irreversível).",
                              "I confirm permanent removal of my query history."),key="ka_clear_history")
        if st.button(t("Excluir meu histórico","Delete my history"),disabled=not confirm):
            try:
                client.privacy_clear_history(token)
                st.success(t("Histórico excluído; consumo registrado permanece.",
                             "History removed; recorded usage remains."))
            except ApiError as err:
                show_error(err)


def admin_billing(client,token,item,config,t,show_error):
    if config is None:
        return
    if item.get("subscription_status"):
        st.caption(status_label(item["subscription_status"],t)+" · "+str(item.get("current_period_end") or ""))
    if not config.get("enabled"):
        return
    aid=item["id"]
    price=config.get("price_cents")
    with st.expander(t("Assinatura e conciliação Asaas","Subscription and Asaas reconciliation")):
        st.caption(t("Registre somente após confirmar cobrança recebida, valor e titularidade no painel Asaas. "
                     "Não cria cobranças nem autoriza renovação antecipada.",
                     "Record only after confirming settled payment, amount and account ownership in Asaas. "
                     "Does not create charges or allow early renewal."))
        with st.form("ka_payment_"+aid):
            ref=st.text_input(t("Identificador da cobrança Asaas (pay_...)","Asaas payment ID (pay_...)"))
            amount=st.number_input(t("Valor recebido (centavos BRL)","Received amount (BRL cents)"),
                                     min_value=0,max_value=10000000,value=int(price or 0),step=1)
            confirmed=st.checkbox(t("Conferi a cobrança recebida, o valor e a conta do cliente no Asaas.",
                                    "I verified settled payment, amount and customer account in Asaas."))
            if st.form_submit_button(t("Ativar período mensal","Activate monthly period")):
                if confirmed:
                    try:
                        if client.activate_paid(token,aid,ref.strip(),int(amount)):
                            st.rerun()
                        st.warning(t("Cobrança já registrada; nenhuma alteração.","Payment already recorded; no change."))
                    except ApiError as err:
                        show_error(err)
                else:
                    st.warning(t("Confirme a conciliação primeiro.","Confirm reconciliation first."))
        if item.get("plan_code")=="starter":
            desired=st.selectbox(t("Alterar assinatura","Change subscription"),
                                 ("paused","past_due","canceled","active"),key="ka_subscription_"+aid,
                                 format_func=lambda k:status_label(k,t))
            if st.button(t("Aplicar alteração de acesso (não altera cobrança no Asaas)",
                           "Apply access change (does not change Asaas billing)"),key="ka_pause_"+aid):
                try:
                    client.pause_paid(token,aid,desired)
                    st.rerun()
                except ApiError as err:
                    show_error(err)


def admin_privacy(client,token,config,t,show_error):
    if config is None:
        return
    with st.expander(t("Solicitações de privacidade","Privacy requests")):
        st.caption(t("A fila mostra somente metadados. Resolva a solicitação por processo autorizado "
                     "antes de registrar a conclusão.",
                     "The queue shows metadata only. Fulfill requests through an authorized process before marking resolved."))
        try:
            page=int(st.number_input(t("Página de solicitações","Request page"),1,2001,1,key="privacy_page"))
            rows=client.privacy_admin_list(token,(page-1)*50)
            if not rows:
                st.info(t("Nenhuma solicitação aberta.","No open requests."))
            for row in rows:
                rid=row["id"]
                st.text(f"{row['name']} · {kind_label(row['kind'],t)} · {status_label(row['state'],t)}")
                st.caption(str(row["created_at"]))
                if row["state"]=="pending":
                    if st.button(t("Iniciar análise","Start review"),key="review_"+rid):
                        client.privacy_admin_update(token,rid,"in_progress")
                        st.rerun()
                else:
                    done=st.checkbox(t("Atendimento e comunicação concluídos.","Request fulfilled and communicated."),key="done_"+rid)
                    if st.button(t("Registrar conclusão","Mark resolved"),key="resolve_"+rid,disabled=not done):
                        client.privacy_admin_update(token,rid,"resolved")
                        st.rerun()
        except ApiError as err:
            show_error(err)
