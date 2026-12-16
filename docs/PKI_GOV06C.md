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
