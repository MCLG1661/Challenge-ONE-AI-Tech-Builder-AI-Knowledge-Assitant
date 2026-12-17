# PKI-GOV-06B | Avaliação de recuperação semântica

Base e571ba3. Decisão proposta: manter a validação interna. Nenhuma configuração da aplicação foi alterada.

| Método | Referência | Desafios P | Adicionais H | Evidências recuperadas | Erros críticos na referência |
|---|---:|---:|---:|---:|---:|
| Jaccard v1, 0,28 | 15/15 | 1/6 | sem medição | 15/15 | 0 |
| MiniLM, 0,50 | 11/15 | 2/6 | 2/6 | 13/15 | 1 |
| MiniLM, 0,28 | 5/15 | 1/6 | 0/6 | 15/15 | 3 |
| Experimento híbrido, 0,50 | 12/15 | 3/6 | 3/6 | 13/15 | 0 |

As três configurações novas falharam em pelo menos um critério da referência. As seis perguntas H foram escritas na mesma sessão antes de medir o híbrido. São exploratórias, sem validação independente. Não somar os conjuntos para estimar qualidade em produção.

## Leitura dos resultados

O corte padrão de staging é 0,50. Em Q14, uma pergunta sobre prazo de recurso recuperou horários de plantão, provocando revisão por conflito em vez de abstenção. Em Q06 e Q08 faltou uma das fontes. Q01 recebeu uma fonte extra. Com 0,28 aumentou a recuperação de fontes esperadas, mas também entraram textos irrelevantes. A sonda sobre código reservado recebeu o canal de registro C. Os documentos J, K e L ficaram fora do ranking nos três ensaios. O campo probe_error identifica erro na sonda e leaks conta itens excluídos observados no ranking. O indicador original de v1 agrega esses dois efeitos. A decisão conservadora continua a rejeitar erro na sonda.

O híbrido usa o maior valor entre Jaccard e cosseno, sem calibração, e exige que as palavras relevantes da pergunta estejam nos nomes dos campos. Resolveu os três pedidos de atributos ausentes de cada conjunto P e H, mas recusou as seis paráfrases. A sustentação literal ficou em 7/8, abaixo dos 90% exigidos. Não adotar esse filtro geral.

Os embeddings são reais. O gerador local copia os campos recuperados e identifica valores divergentes para a mesma chave. O gabarito exige correspondência literal. Nenhuma chamada ao Gemini foi realizada. Os números não medem a precisão do Gemini, nem demonstram equivalência com o ambiente de produção. Próximo ensaio: manter perguntas e corpus, avaliar recuperação por componente nas perguntas compostas e coletar respostas do provedor autorizado para julgamento independente, com critérios previamente assinados.

## Reprodução

Usar Python 3.12 em ambiente isolado com numpy 2.3.5, tokenizers 0.22.2 e onnxruntime 1.32.0. Obter tokenizer.json e onnx/model.onnx do modelo sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2, revisão e8f8c211226b894fcb81acc59f3b34ba3efd5f42. Colocar os dois arquivos na mesma pasta como tokenizer.json e model.onnx. Os hashes SHA-256 são verificados antes da carga. A execução usa CPU, 128 tokens, média dos vetores sem padding e normalização L2. Os pesos não fazem parte do repositório.

    python -B -m scripts.pki_semantic /caminho/modelo > resultado-local.json
    python -B -m unittest discover -s tests

Comparar métricas, fontes e decisões com evaluation/results_06b.json. Os testes comuns reproduzem os dois cortes com escores gravados e arredondados a seis casas. Executar o primeiro comando para recalcular os embeddings.

## Síntesis para Raúl

Con MiniLM local y extracción determinista, el umbral 0,50 produjo 11 aciertos de 15 y un error crítico. Bajar a 0,28 recuperó todas las evidencias esperadas, pero solo dejó cinco respuestas correctas. La regla híbrida evitó respuestas ante atributos ausentes y rechazó todas las paráfrasis de los dos conjuntos exploratorios. Ninguna variante superó todos los criterios. Recomendamos revisar las preguntas compuestas y validar por separado la generación con un proveedor autorizado antes del piloto.
