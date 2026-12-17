# Prime Knowledge Intelligence — v0.1.0-rc.1

Private pilot release candidate, not hosted SaaS. Evolution of the ONE/Alura AI Knowledge Assistant by Marcus Guedes.

Features: semantic retrieval with multilingual embeddings, Gemini grounded Q&A with citation ID checks and abstention, PDF/DOCX/TXT/MD ingestion, SQLite document versions and operational memory, project roles, bearer authentication, authorization audit and web interface.

Evidence: CI run 48330622148 passed 37 tests, Chromium and Gunicorn HTTP/restart persistence with synthetic providers. Windows real provider acceptance passed separately with Gemini 3.6 Flash. Citation IDs are checked, not semantic entailment. No production or remote hosting acceptance. Trusted files only; scanned PDF OCR and DOCX table extraction unsupported. No SLA or commercial security certification.

Start with [local pilot](LOCAL_PILOT.md). For private deployment see [deployment gates](DEPLOYMENT.md). Never send confidential data to a provider without approval. Original academic application remains unchanged.
