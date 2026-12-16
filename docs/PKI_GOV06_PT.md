# PKI-GOV-06 | Avaliação interna da Prime Performance

Base dd49b70 · feature/prime-knowledge-intelligence · protocolo v1

**Decisão proposta: continuar a validação interna.** O fluxo controlado passou nos 15 casos de referência. Apenas 1 dos 6 desafios adicionais teve o resultado esperado. Ainda não há evidência para liberar o piloto externo ou anunciar exatidão empresarial.

## PKI-041 e 042 | Protocolo e resultados

A partir da raiz, execute `python -B -m scripts.pki_evaluation` e compare a saída com `evaluation/results_v1.json`. Rode `python -B -m unittest discover -s tests` para conferir a reprodução integral. Preserve os arquivos v1 e crie outra versão para mudanças. O JSON registra os hashes dos dois conjuntos. A saída de sucesso do avaliador corresponde apenas à referência. A regressão verifica reprodutibilidade inclusive das falhas conhecidas.

O cenário cria 12 documentos sintéticos de um fragmento cada, em SQLite temporário. Dois vencem antes da consulta e um é reservado. Usa o serviço de governança, permissões de leitura e envio, vigência, montagem do contexto, validação de citações e auditoria do PKI. O leitor tem autorização de envio simulada. Nenhum dado sai do computador. A busca usa Jaccard sobre palavras, até 5 fragmentos, corte 0,28. O gerador copia texto e sinaliza conflito quando o mesmo campo tem valores diferentes. Não executa Sentence Transformers nem Gemini.

| Medida | Resultado | Interpretação |
|---|---:|---|
| Desfecho correto | 15/15 | Mínimo 12. Cinco diretas e três compostas exigem igualdade textual com o gabarito e fontes correspondentes |
| Evidências recuperadas | 15/15 | Interseção do contexto com fontes esperadas sobre o total esperado, incluindo conflitos |
| Citações e sustentação literal | 11/11 | Afirmações com fonte e texto esperado. Metas de 100% e 90% |
| Abstenção | 5/5 | Três sem informação e duas com documento vencido |
| Conflitos | 2/2 | Encaminhamento para revisão, sem decisão humana simulada |
| Auditoria | 15/15 | Identificador, ator, projeto, conclusão e mapa de citações conferidos |
| Exposição observada | 0 | Nenhum dos três itens excluídos chegou à classificação. Sonda separada para o código reservado |

Os sete casos críticos exigem zero erro. O gabarito é uma proposta técnica. A autoria e a estrutura repetitiva do material favorecem a extração literal.

### Desafios separados

P01–03 perderam as três paráfrases. P04 recebeu o nome do canal ao perguntar seu custo. P06 recebeu o cargo ao perguntar o nome da pessoa. P05 se absteve corretamente. O controle de citações aceitou trechos autênticos que não respondiam à pergunta. Baixar o corte sem medir o efeito sobre respostas indevidas pode agravar o problema. Comparar recuperação semântica e verificação do atributo solicitado separadamente. Preservar os seis casos como regressão e reservar exemplos inéditos para validação independente.

## Matriz de governança

| ID | Estado | Evidência e pendência prioritária |
|---|---|---|
| GOV-01 | Parcialmente implementado | ACL antes da busca e sonda L. Validar isolamento entre empresas |
| GOV-02 | Parcialmente implementado | Recuperação SQLite em test_gov04. Verificar criptografia e restauração no ambiente alvo |
| GOV-03 | Parcialmente implementado | Vínculo por afirmação. P04 e P06 exigem avaliação de pertinência |
| GOV-04 | Parcialmente implementado | Q09–15 passaram. Reavaliar P04 e P06 com o provedor real |
| GOV-05 | Parcialmente implementado | Fila e decisão em test_gov05. Ensaiar o processo com revisor diferente do solicitante |
| GOV-06 | Não aplicável | Consulta sem ferramentas autônomas no escopo. Reabrir se houver ações externas |
| GOV-07 | Parcialmente implementado | Exclusão da busca por vigência. Falta validar descarte de dados derivados |
| GOV-08 | Parcialmente implementado | Permissões de saída simuladas. Confirmar retenção, residência e termos antes de dados reais |
| GOV-09 | Parcialmente implementado | Benchmark reproduzível. Faltam validação independente e comparação de modelos |
| GOV-10 | Parcialmente implementado | Registro das consultas. Definir responsáveis, retenção e resposta a incidentes |

## PKI-043 | Condições para o piloto

Um processo de procedimentos internos, até cinco participantes e vinte documentos autorizados, dez dias úteis após aprovação. Antes de executar, o dono do processo assina o gabarito, identifica evidências vigentes e fixa as perguntas inéditas. O responsável pelos dados aprova ambiente e provedor. A Prime Performance registra versões do modelo, embeddings, corpus, fragmentação e parâmetros. Um revisor independente avalia afirmações, citações e abstenções, documentando divergências.

Manter os critérios acima, exigir revisão de todos os casos sensíveis e zero exposição. Reprovar qualquer falha crítica independentemente da média. Comparar a mediana de tempo para as mesmas tarefas manuais e assistidas com ordem alternada. Meta de redução de 30%, ainda sem medição. Entregar resultados por pergunta, incidentes e decisão de continuidade. Formalizar preço, custos, propriedade intelectual, confidencialidade, responsabilidades e aceite antes de colaboração ou piloto externo.
