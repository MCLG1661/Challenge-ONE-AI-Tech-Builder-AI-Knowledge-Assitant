# PKI-GOV-06C | Seleção por campo em procedimentos sintéticos

Base 0e39fd0. Ensaio local, sem ativação na API ou no staging. Recomendação: manter a validação interna.

| Recuperação | Q | P | H | S |
|---|---:|---:|---:|---:|
| MiniLM no fragmento inteiro, corte 0,50 | 11/15 | 2/6 | 2/6 | 3/8 |
| Nome exato do campo | 15/15 | 3/6 | 3/6 | 6/8 |
| Nome exato com alternativa semântica | 15/15 | 5/6 | 5/6 | 6/8 |

Q, P e H já eram conhecidos. S foi escrito antes do ensaio na mesma sessão, com o mesmo corpus. Nenhum conjunto passou por validação independente. Os resultados medem o fluxo com extração determinística, sem Gemini. As perguntas Q usam formulações muito próximas aos nomes dos campos. O MiniLM só é acionado na alternativa semântica quando não há correspondência exata e o filtro de atributo não bloqueia a consulta. A referência usa recuperação por embeddings em todos os casos.

## Método e limites

O seletor opcional de KnowledgeService atua em modo controlado sobre registros portugueses de uma linha no formato campo: valor, após os filtros de autorização e vigência. Divide até cinco partes, usa nomes normalizados e reúne todas as ocorrências de cada campo. Se faltar um grupo elegível ou o conjunto ultrapassar o limite, não envia fragmentos. A alternativa semântica exige cosseno mínimo 0,50 e margem de 0,10 entre os dois primeiros nomes distintos. São hipóteses de engenharia sem calibração externa. O valor 1 para correspondência exata é uma prioridade de seleção, não uma probabilidade. Respostas que omitem a citação de qualquer fragmento selecionado são bloqueadas. Isso não verifica a veracidade de cada afirmação.

A divisão por “e” pode separar nomes compostos. A sobreposição de palavras não determina a intenção. Em S03, taxa ausente foi associada ao limite de reembolso, causando revisão indevida. Em S06 a pergunta sobre local recebeu um prazo. O modo exato também errou dois casos S, por abstenção em S05 e S06. Em P03 o modo semântico se absteve, e em H02 encaminhou para revisão em vez de recuperar a retenção. A sonda não mostrou conteúdo excluído no ranking. Não generalizar esse resultado para dados reais.

## Reprodução

Seguir PKI_GOV06B.md para preparar os artefatos ONNX. Executar na raiz:

    python -B -m scripts.pki_fields /caminho/modelo > resultado-local.json
    python -B -m unittest discover -s tests

Comparar com evaluation/results_06c.json. O script interrompe se a referência anterior divergir nas linhas, desafios, métricas ou sonda. A bateria S tem oito perguntas em evaluation/stress_06c.json. Os testes unitários usam simulações. A execução ONNX é separada.

Antes de ativar, validar com especialista perguntas compostas, custo versus limite e local versus prazo. Congelar exemplos novos e critérios de aceitação. Repetir a avaliação com provedor autorizado e avaliar semanticamente as afirmações.

## Síntesis para Raúl

La selección por campo recuperó las tres consultas compuestas de referencia. En la serie nueva ambos selectores acertaron seis de ocho. La alternativa semántica confundió una tasa con un límite de reembolso y devolvió un plazo cuando se preguntaba dónde registrar un cambio. Se mantuvo desactivada en la aplicación. La generación fue determinista y no hubo llamadas a Gemini. Se requiere una evaluación independiente antes del piloto.

### Comprobación adicional / Verificação complementar

Experimento local sobre aeb8be3. Reproduzir com o mesmo ambiente ONNX:

    python -B -m scripts.pki_intent /caminho/modelo > resultado-local.json

Comparar com evaluation/results_intent.json. O filtro opcional de vocabulário em português restringe candidatos para custo, retenção e canal de registro. A primeira tentativa confundiu endereço do portal e sede com canal (H06 e N03). A regra de canal foi limitada a registro ou cadastro. Os 35 casos anteriores passaram de 31 para 35 acertos e os oito N de 6 para 8. Estes 43 exemplos participaram do desenvolvimento. No conjunto V, criado após fixar o filtro, os acertos passaram de 6 para 7 em 8. V05 pede duração de auditoria e recebe frequência trimestral. Sem novo ajuste após o teste V. Mesmos documentos sintéticos e gerador extrativo. O filtro permanece desativado por padrão.

En las ocho preguntas posteriores al ajuste se acertaron siete. La frecuencia de una auditoría no indica cuánto dura. Validar en otro corpus con revisión humana antes de usar el filtro en un piloto.

### Execução integrada com o SDK

Use os artefatos e versões ONNX de PKI_GOV06B.md, com google-genai 3.11.0 e httpx em ambiente isolado. O comando abaixo usa transporte simulado e dados sintéticos. Execute na raiz do repositório.

    python -B -m scripts.pki_intent /caminho/modelo --mock-sdk > ../revisao-simulada.json

Na simulação, 51 perguntas e uma sonda geraram 31 chamadas simuladas. Houve 26 respostas, 21 abstenções incluindo a sonda e 5 encaminhamentos. V05 recebeu frequência em vez de duração. O SDK foi exercitado sem conexão ao Gemini.

Somente com autorização de consumo, defina GEMINI_API_KEY por mecanismo protegido e PKI_GEMINI_MODEL com o identificador disponível na conta. Substitua --mock-sdk por --gemini --max-calls 31 e salve em outro arquivo privado. O teto limita invocações do gerador e não estabelece um limite financeiro. O processo interrompe se esgotar o teto. Não publique chaves ou respostas do provedor. O avaliador confere os hashes dos seis arquivos sintéticos antes de chamar o SDK.

Verifique provider, model, calls e review. Para cada resposta, o especialista compara o atributo solicitado com as fontes citadas, usando evaluation/pilot_v1.json. Registre o parecer no campo verdict da cópia de revisão. A comparação literal não substitui esse parecer. A aprovação semântica permanece pendente.
