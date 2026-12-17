"""Tenant-scoped extracted-text workspace. No original Storage or Gemini calls."""
import hashlib
from pathlib import PurePath
from uuid import uuid4

try:
    from .auth_client import AuthClient, ApiError
except ImportError:  # Streamlit script entrypoint
    from auth_client import AuthClient, ApiError


class WorkspaceClient(AuthClient):
    def usage(self, token, account):
        result = self._rpc(token, "ka_workspace_usage", {"aid": account})
        if not isinstance(result, dict):
            raise ApiError()
        return result

    def add_document(self, token, account, name, digest, size, chunks):
        result = self._rpc(token, "ka_workspace_add",
                           {"aid": account, "doc_name": name, "doc_hash": digest,
                            "source_bytes": size, "chunks": chunks})
        if not isinstance(result, dict) or not isinstance(result.get("created"), bool):
            raise ApiError()
        return result

    def library(self, token, account):
        result = self._rpc(token, "ka_workspace_library", {"aid": account})
        if not isinstance(result, list):
            raise ApiError()
        required = ("chunk_id", "document_id", "sha256", "name", "ordinal", "page", "content")
        if len(result) > 180 or any(not isinstance(r, dict) or any(k not in r for k in required) for r in result):
            raise ApiError()
        return result

    def reserve(self, token, account, request_id, question):
        result = self._rpc(token, "ka_workspace_reserve",
                           {"aid": account, "request_id": request_id, "query_text": question})
        if not isinstance(result, bool):
            raise ApiError()
        return result

    def finish(self, token, account, request_id, chunk_ids, failed=False):
        result = self._rpc(token, "ka_workspace_finish",
                           {"aid": account, "request_id": request_id,
                            "chunk_ids": chunk_ids, "failed": failed})
        if not isinstance(result, list):
            raise ApiError()
        return result

    def history(self, token, account, offset=0):
        result = self._rpc(token, "ka_workspace_history", {"aid": account, "page_offset": offset})
        if not isinstance(result, list):
            raise ApiError()
        return result

    def delete_document(self, token, account, document):
        result = self._rpc(token, "ka_workspace_delete", {"aid": account, "did": document})
        if not isinstance(result, bool):
            raise ApiError()
        return result


def prepare_upload(file, add):
    """Use the existing parser; never write to disk or reuse another user's rows."""
    data = file.getvalue()
    name = file.name
    if (not 1 <= len(data) <= 5_000_000 or not 1 <= len(name) <= 255
            or "/" in name or "\\" in name or any(ord(c) < 32 for c in name)
            or PurePath(name).suffix.lower() not in (".pdf", ".docx", ".txt", ".md")):
        raise ValueError("invalid document")
    rows = add([file], [])
    digest = hashlib.sha256(data).hexdigest()
    if not rows or len(rows) > 180 or any(r[0] != digest or r[1] != name for r in rows):
        raise ValueError("invalid extracted document")
    chunks = [{"content": r[3], "page": r[4] if len(r) > 4 else None} for r in rows]
    return name, digest, len(data), chunks


def local_query(client, token, account, question, retrieve, request_id=None):
    """Reserve before retrieval. Never reuse a reservation or expose stale results."""
    question = question.strip()
    if not 1 <= len(question) <= 2000:
        raise ValueError("invalid query")
    request_id = request_id or str(uuid4())
    if not client.reserve(token, account, request_id, question):
        raise ApiError()
    try:
        records = client.library(token, account)
        row_by_id = {r["chunk_id"]: r for r in records}
        rows = [(r["chunk_id"], r["name"], r["ordinal"], r["content"], r["page"]) for r in records]
        # No shared FAISS index or vector cache; model weights may be shared.
        selected, _, semantic = retrieve(question, rows, None)
        ids = [row[0] for row in selected]
        if len(ids) > 5 or len(set(ids)) != len(ids) or any(cid not in row_by_id for cid in ids):
            raise ApiError()
        # Revalidate access and source ownership at completion; fail closed if blocked/deleted.
        refs = client.finish(token, account, request_id, ids)
        if [r.get("chunk_id") for r in refs] != ids:
            raise ApiError()
        return [row_by_id[cid] for cid in ids], semantic
    except Exception:
        try:
            client.finish(token, account, request_id, [], failed=True)
        except Exception:
            pass
        raise ApiError() from None
