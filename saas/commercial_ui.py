"""Bilingual commercial controls and privacy request queue; no automatic charges."""
import json
import streamlit as st
from auth_client import ApiError
from asaas_reconciliation import ReconciliationError, account_reference, reconcile_and_activate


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


def admin_billing(client,token,item,config,t,show_error,asaas=None):
    if config is None:
        return
    if item.get("subscription_status"):
        st.caption(status_label(item["subscription_status"],t)+" · "+str(item.get("current_period_end") or ""))
    if not config.get("enabled"):
        return
    aid=item["id"]
    price=config.get("price_cents")
    with st.expander(t("Assinatura e conciliação Asaas","Subscription and Asaas reconciliation")):
        st.caption(t("Emita uma cobrança avulsa no Asaas com a referência exata abaixo. "
                     "O servidor confere recebimento, produto, conta e valor antes da ativação.",
                     "Issue a detached Asaas payment with the exact reference below. "
                     "The server verifies settlement, product, account and amount before activation."))
        st.code(account_reference(aid),language=None)
        st.caption(t("Use a referência externa ou, se vazia, a descrição exata da cobrança. "
                     "Renovação manual: não cobre um período que ainda esteja vigente.",
                     "Use the external reference or, if empty, the exact payment description. "
                     "Manual renewal: do not charge a period that is still active."))
        if asaas is None:
            st.info(t("Conciliação Asaas indisponível neste ambiente. Nenhum pagamento será ativado.",
                      "Asaas reconciliation is unavailable in this environment. No payment will be activated."))
        elif item.get("status")=="approved" and type(price) is int and price>0:
            st.caption(t("Ambiente Asaas: ","Asaas environment: ")+asaas.mode)
            with st.form("ka_payment_"+aid):
                ref=st.text_input(t("Identificador da cobrança Asaas (pay_...)","Asaas payment ID (pay_...)"),max_chars=104)
                st.text(t("Valor esperado: ","Expected amount: ")+f"BRL {price/100:.2f}")
                confirmed=st.checkbox(t("Conferi o titular da cobrança e autorizo a conciliação deste pagamento.",
                                        "I verified the payer and authorize reconciliation of this payment."))
                if st.form_submit_button(t("Verificar pagamento e ativar período mensal","Verify payment and activate monthly period")):
                    if confirmed:
                        try:
                            if reconcile_and_activate(client,asaas,token,aid,ref.strip(),price):
                                st.rerun()
                            st.warning(t("Cobrança já registrada; nenhuma alteração.","Payment already recorded; no change."))
                        except ReconciliationError as err:
                            labels={
                                "payment_id":t("Identificador de cobrança inválido.","Invalid payment ID."),
                                "unsettled":t("A cobrança não está recebida ou é incompatível.","Payment is not received or is incompatible."),
                                "account":t("A cobrança não pertence a esta conta do Prime Knowledge Assistant.","Payment does not belong to this Prime Knowledge Assistant account."),
                                "amount":t("Valor diferente do plano Starter.","Amount differs from the Starter plan."),
                                "provider":t("Não foi possível confirmar no Asaas.","Unable to verify with Asaas."),
                            }
                            st.error(labels.get(err.code,t("Conciliação não autorizada.","Reconciliation not authorized.")))
                        except ApiError as err:
                            show_error(err)
                    else:
                        st.warning(t("Confirme o titular primeiro.","Confirm the payer first."))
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
