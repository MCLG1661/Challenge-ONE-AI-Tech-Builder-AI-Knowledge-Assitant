---
title: AI Knowledge Assistant
emoji: 📚
colorFrom: indigo
colorTo: blue
sdk: gradio
sdk_version: 6.33.1
python_version: "3.11"
app_file: app.py
pinned: false
---

# AI Knowledge Assistant · Prime Performance Digital

Use **CPU Basic**. Configure `APP_PASSWORD` (16 caracteres ou mais) em Settings → Secrets.
O usuário inicial é `admin`. Defina `APP_USER` para substituí-lo. Nunca coloque senhas no código.
Para respostas generativas, configure `ALURA_AGENTE_API_KEY` como segredo usando uma chave Gemini com a cota apropriada. Sem a chave, a busca semântica local retorna trechos dos documentos. O modelo de geração pode ser definido em `GEMINI_MODEL`.

A biblioteca é temporária por sessão. Uma recarga, reinicialização ou expiração pode descartá-la.
O índice fica em memória. O Gradio pode reter arquivos temporários até a limpeza periódica.
Use apenas arquivos autorizados e sem dados confidenciais. Para demonstrações, abra o endereço direto do aplicativo se o navegador bloquear cookies em iframes.
Para persistência no Drive, use a versão Colab do repositório original.

**English** — Sign in and select EN. Upload up to five PDF, DOCX, TXT or Markdown files per batch, up to 5 MB each. Search runs on CPU. Gemini receives your question and retrieved excerpts only when configured and explicitly selected. The workspace is temporary. Keep your originals.
