# 🧠 AI Knowledge Assistant

> **RAG-based AI assistant for semantic document search, contextual Q&A and persistent knowledge management using FAISS, embeddings and Google Gemini.**

![Python](docs/badges/badge-8177cdea42504dfba416.svg)
![Gemini](docs/badges/badge-fb89b90403fdb7b4976c.svg)
![Gradio](docs/badges/badge-20887e7f453460ee612d.svg)
![FAISS](docs/badges/badge-4863e517ba0a8a2e97f3.svg)
![RAG](docs/badges/badge-094906f85b7e5d00532b.svg)
![Google Drive](docs/badges/badge-a0031782e37c0cc6e1b2.svg)

[Ver a interface em português](#interface-principal) · [Exemplo com fontes](#exemplo-de-consulta-e-resposta)

## Streamlit Community Cloud

[Configurar a publicação no Streamlit](https://share.streamlit.io/deploy?repository=MCLG1661%2FChallenge-ONE-AI-Tech-Builder-AI-Knowledge-Assitant&branch=main&mainModule=streamlit_app.py)

Selecione a branch `main`, o arquivo `streamlit_app.py` e Python 3.11 ou 3.12. Em **Advanced settings → Secrets**, defina `APP_PASSWORD` com uma senha exclusiva de pelo menos 16 caracteres, no formato TOML. O acesso fica bloqueado até a configuração. Nunca salve os valores no GitHub.

- A busca multilíngue usa o modelo MiniLM quantizado em CPU e FAISS. Se a carga do modelo falhar, o aplicativo sinaliza a busca por palavras-chave.
- Para gerar respostas, configure opcionalmente `ALURA_AGENTE_API_KEY` em Secrets. O Gemini recebe apenas a pergunta e até cinco trechos após seleção explícita. Verifique a cota e o faturamento antes de habilitar a chave.
- Envie até cinco arquivos por vez de até 5 MB cada. O limite da sessão é de 180 trechos. O conteúdo fica em memória e pode ser perdido ao recarregar a página. Para persistência em Meu Drive, use a edição Colab.
- Use documentos autorizados. A senha é compartilhada entre convidados e cada sessão tem sua própria biblioteca.

**English** — Select EN, enter the application password and upload PDF, DOCX, TXT or Markdown documents. Search returns original excerpts. Gemini is optional and requires confirmation per question. Sign out to clear your session.

## English Overview

A retrieval-augmented generation assistant for building a searchable document collection. It uses embeddings, FAISS, and Google Gemini to support semantic retrieval and contextual questions and answers.

Choose **EN** to switch the workspace to English. Each new question sends the question and retrieved excerpts to Gemini. The language switch preserves the original documents, filenames and previous answer. Ask again to generate a new answer in the selected language.

---

## 💼 Sobre o Projeto

O **AI Knowledge Assistant** é uma aplicação de Inteligência Artificial Generativa desenvolvida para transformar documentos em uma **base de conhecimento pesquisável, persistente e consultável em linguagem natural**.

A solução utiliza uma arquitetura de **Retrieval-Augmented Generation (RAG)** para combinar recuperação semântica de informações com geração de respostas contextualizadas.

O fluxo integra:

- processamento de documentos;
- divisão do conteúdo em chunks;
- geração de embeddings;
- indexação vetorial com FAISS;
- busca por similaridade;
- recuperação de contexto;
- geração de respostas com Google Gemini.

O projeto foi desenvolvido no **Challenge ONE AI Tech Builder**, integrante do programa **Oracle Next Education (ONE) / Alura**.

---

## 🎯 Objetivo

Desenvolver um assistente capaz de reduzir o esforço necessário para localizar e interpretar informações distribuídas em documentos extensos.

A proposta é permitir que usuários consultem documentos pessoais, técnicos ou corporativos utilizando linguagem natural e recebam respostas baseadas no conteúdo efetivamente disponível na base de conhecimento.

---

## 💡 Problema

Empresas, profissionais e estudantes acumulam grandes volumes de informação em arquivos como PDFs, documentos de texto, manuais, relatórios e materiais técnicos.

O problema não está apenas em armazenar esses documentos, mas em **recuperar rapidamente informações relevantes dentro deles**.

Buscas tradicionais por palavras-chave podem falhar quando:

- o usuário não conhece o termo exato utilizado no documento;
- a informação está distribuída em diferentes trechos;
- o conteúdo precisa ser interpretado em contexto;
- vários documentos precisam ser consultados ao mesmo tempo.

O AI Knowledge Assistant utiliza busca semântica e RAG para tornar esse conhecimento mais acessível.

---

## 🧠 Como a Solução Funciona

```text
Documentos
PDF | DOCX | TXT | MD
        ↓
Extração de Texto
        ↓
Divisão em Chunks
        ↓
Sentence Transformers
        ↓
Embeddings
        ↓
FAISS
Indexação Vetorial
        ↓
Pergunta do Usuário
        ↓
Embedding da Consulta
        ↓
Busca por Similaridade
        ↓
Contexto Recuperado
        ↓
Google Gemini
        ↓
Resposta Contextualizada
```

A aplicação separa o processo em duas etapas principais:

**Indexação**
- processamento dos documentos;
- criação de chunks;
- geração dos embeddings;
- armazenamento no índice vetorial.

**Consulta**
- transformação da pergunta em embedding;
- recuperação dos trechos semanticamente mais relevantes;
- envio do contexto recuperado ao modelo de linguagem;
- geração da resposta final.

---

## ✨ Principais Funcionalidades

### 📂 Gestão de Documentos

- importação automática de documentos armazenados no Google Drive;
- upload manual de novos arquivos;
- suporte a PDF, DOCX, TXT e Markdown;
- criação e atualização de bases documentais.

### 🧠 Busca Semântica

- divisão automática dos documentos em chunks;
- geração de embeddings;
- indexação com FAISS;
- recuperação dos trechos mais relevantes para cada pergunta.

### 💬 Consulta em Linguagem Natural

O usuário pode realizar perguntas diretamente sobre a base documental.

O sistema recupera o contexto relevante e utiliza o Google Gemini para gerar respostas contextualizadas a partir das informações encontradas.

### 💾 Persistência da Base

A estrutura da base pode ser armazenada no Google Drive, preservando:

- documentos;
- chunks;
- metadados;
- índice FAISS.

Isso permite reutilizar a base entre diferentes sessões no Google Colab sem reconstruir todo o pipeline.

### 📤 Recursos Adicionais

- cópia da resposta para a área de transferência;
- limpeza da pergunta e resposta exibidas;
- exemplos de perguntas;
- interface interativa em Gradio;
- importação de documentos de diferentes pastas para uma base compartilhada.

---

## 🏗️ Arquitetura da Solução

```text
                   ┌─────────────────────┐
                   │     Documentos      │
                   │ PDF DOCX TXT MD     │
                   └──────────┬──────────┘
                              ↓
                   ┌─────────────────────┐
                   │  Extração de Texto  │
                   └──────────┬──────────┘
                              ↓
                   ┌─────────────────────┐
                   │       Chunks        │
                   └──────────┬──────────┘
                              ↓
                   ┌─────────────────────┐
                   │     Embeddings      │
                   │ Sentence Transformers│
                   └──────────┬──────────┘
                              ↓
                   ┌─────────────────────┐
                   │        FAISS        │
                   │   Vector Search     │
                   └──────────┬──────────┘
                              ↑
                              │
Pergunta → Embedding → Busca por Similaridade
                              │
                              ↓
                   ┌─────────────────────┐
                   │ Contexto Recuperado │
                   └──────────┬──────────┘
                              ↓
                   ┌─────────────────────┐
                   │    Google Gemini    │
                   └──────────┬──────────┘
                              ↓
                   ┌─────────────────────┐
                   │      Resposta       │
                   └─────────────────────┘
```

---

## 🛠️ Tecnologias Utilizadas

| Tecnologia | Aplicação |
|---|---|
| **Python** | Desenvolvimento da solução |
| **Google Gemini** | Geração das respostas |
| **Sentence Transformers** | Geração de embeddings |
| **FAISS** | Indexação e busca vetorial |
| **Gradio** | Interface web interativa |
| **Google Colab** | Ambiente de desenvolvimento e execução |
| **Google Drive** | Persistência dos documentos e índices |
| **PyPDF / PyPDF2** | Extração de conteúdo de PDFs |
| **python-docx** | Processamento de documentos DOCX |

---

## 📚 Base de Conhecimento de Demonstração

Para demonstrar o funcionamento do projeto, foi utilizada uma base documental com conteúdos relacionados a:

- Inteligência Artificial;
- Governança de IA;
- Análise de Dados.

Entre os documentos utilizados estão:

- **Governança de IA no Setor Público**
- **Manual de Inteligência Artificial**
- **Inteligência Artificial: Avanços e Tendências**
- **Análise de Dados: Da Teoria à Prática**

A arquitetura permite substituir ou ampliar essa base com outros documentos.

---

## 📸 Demonstração da Aplicação

A interface foi desenvolvida com **Gradio** e executada em ambiente Google Colab.

Como a aplicação utiliza uma instância temporária do Gradio, o endereço público gerado durante a execução não permanece disponível após o encerramento da sessão.

### Interface principal

Selecione **PT** ou **EN** no cabeçalho. A preferência vale para a sessão da aba. Importe uma pasta de Meu Drive ou adicione arquivos PDF, DOCX, TXT e MD. No celular, a consulta aparece antes da biblioteca.

O idioma afeta as próximas respostas. A troca preserva a pergunta digitada, os documentos, os nomes dos arquivos e a resposta já exibida. Cada consulta envia ao Gemini a pergunta e até cinco trechos recuperados. Use somente documentos autorizados.

![Interface principal do AI Knowledge Assistant](docs/prints/knowledge-pt.jpg)

### Exemplo de consulta e resposta

As duas capturas mostram a interface real em execução local com arquivos fictícios e resposta simulada. A lista de trechos identifica os documentos consultados. A similaridade mede a proximidade com a pergunta e não garante que a resposta esteja correta.

![Exemplo de consulta ao AI Knowledge Assistant](docs/prints/knowledge-resposta.jpg)

---

## 💾 Persistência da Base de Conhecimento

A solução utiliza o Google Drive para armazenar os artefatos necessários à reutilização da base:

```text
Google Drive/
│
├── Agente_Alura_Documentos/
│   ├── documento_01.pdf
│   ├── documento_02.docx
│   └── documento_03.txt
│
└── alura_agente_base/
    ├── chunks.pkl
    ├── metadados.json
    ├── indice.faiss
    └── arquivos/
```

Essa abordagem evita a reconstrução completa da base sempre que uma nova sessão do Colab é iniciada.

---

## 📁 Estrutura do Repositório

```text
Challenge-ONE-AI-Tech-Builder-AI-Knowledge-Assitant/
│
├── docs/
│   └── prints/
│
├── Challenge_Alura_Agente.py
│
├── Analise-de-Dados-da-Teoria-a-Prática.pdf
├── Inteligencia-Artificial-Avanços-e-Tendências.pdf
├── Manual-de-Inteligencia-Artificial.pdf
├── Recomendações-de-Governança-Uso-da-IA-no-Poder-Público.pdf
│
└── README.md
```

---

## 🔐 Segurança

Credenciais e chaves de API não devem ser armazenadas diretamente no código nem versionadas no GitHub.

Para executar no Google Colab, configure o Secret `ALURA_AGENTE_API_KEY` e execute a instalação em uma célula separada:

```python
!pip install -q -U "gradio==6.33.1" faiss-cpu sentence-transformers pypdf python-docx google-genai
```

Ao iniciar a interface, defina uma senha forte no prompt do Colab. O login do Gradio utiliza o usuário `admin` e essa senha, sem gravá-la no repositório. Compartilhe o link e as credenciais apenas com pessoas autorizadas a consultar e modificar a base. A interface utiliza uma única base compartilhada, sem isolamento entre usuários autenticados. Carregue somente arquivos de persistência confiáveis, pois o código utiliza pickle.

---

## 💡 Competências Demonstradas

O projeto aplica conhecimentos e práticas relacionados a:

- Generative AI;
- Retrieval-Augmented Generation (RAG);
- Large Language Models;
- semantic search;
- embeddings;
- vector search;
- FAISS;
- document processing;
- NLP;
- knowledge management;
- prompt engineering;
- Python;
- Gradio;
- Google Gemini;
- persistência de dados;
- arquitetura de aplicações de IA.

---

## 🗺️ Roadmap

Possíveis evoluções futuras incluem:

- Agentic RAG;
- orquestração de fluxos com LangGraph;
- busca híbrida semântica + palavras-chave;
- reranking;
- avaliação automática da qualidade das respostas;
- observabilidade do pipeline RAG;
- ampliação dos mecanismos de citação e rastreabilidade;
- containerização com Docker;
- API REST;
- deploy persistente em Cloud;
- autenticação e controle de acesso.

---

## 🎓 Contexto Acadêmico

Projeto desenvolvido no **Challenge ONE AI Tech Builder**, integrante do programa **Oracle Next Education (ONE) / Alura**.

O desafio teve como objetivo aplicar conceitos de Inteligência Artificial na construção de uma solução capaz de processar documentos e permitir consultas utilizando linguagem natural.

---

## Agradecimento

Agradecimentos a **Alura** pelo curso que me possibilitou acesso a mais essa certificação, a **Oracle**, aqui representada pelo **Jose Dario Gonzalez Charris**
pelos excelentes conteúdos de preparação que me capacitaram e aos professores **Eric Monné Fraga de Oliveira**, **Lucas Ribeiro Mata**, **Rodrigo da Silva Ferreira Caneppele**, **Gabrielle R**., **Essias Alves Souza**, ** Brenda Silva**, **Fabrício Carraro** e **Gustavo Sant'ana** por gentilmente dividirem conhecimento. 

---

## 👤 Autor

**Marcus Guedes**

Marketing • Gestão de Projetos • Data Analytics • Inteligência Artificial aplicada a negócios

- GitHub: [MCLG1661](https://github.com/MCLG1661)
- LinkedIn: [Marcus Guedes](https://www.linkedin.com/in/marcusguedes/)

---

⭐ Projeto de estudo e portfólio voltado à aplicação prática de **RAG, busca semântica, embeddings e Inteligência Artificial Generativa para gestão de conhecimento documental**.
