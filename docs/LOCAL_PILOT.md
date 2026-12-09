 # Local pilot

Use Python 3.11 in an isolated environment. Install `google-genai`, `sentence-transformers`, `pypdf` and `python-docx`. Dependency versions and real provider compatibility still require acceptance testing. Keep the data directory outside the repository. Set GEMINI_API_KEY privately in the environment and PKI_GEMINI_MODEL to a model available to your account. Never commit credentials.

From repository root on the feature branch:

```sh
python -m prime_knowledge.runtime --data ../pki-data bootstrap pilot admin
python -m prime_knowledge.runtime --data ../pki-data issue admin
python -m prime_knowledge.runtime --data ../pki-data serve --min-score 0.5
```

Open http://127.0.0.1:8765 and enter the issued token and project pilot. The threshold 0.5 is an experimental starting point, not calibrated. Add synthetic TXT/MD or extracted text, register a decision and ask a question. Verify sources and abstention for unrelated questions. Do not send confidential data to Gemini without approval. Native PDF/DOCX/TXT/MD uploads are supported for trusted local files up to 180000 bytes. Scanned PDFs require external OCR; DOCX tables are not extracted. Do not upload untrusted files. The local WSGI server is not production-grade; do not expose it publicly. Browser interaction, real model execution and deployment acceptance remain pending.
