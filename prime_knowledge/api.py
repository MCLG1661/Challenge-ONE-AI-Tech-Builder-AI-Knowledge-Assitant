"""Local WSGI application; deploy only behind a hardened TLS server."""
import json
import base64
from .ingest import extract_chunks
from .limits import RateLimiter
from dataclasses import asdict

def create_app(auth, governed, *, min_score, max_body=262144, limiter=None):
    limiter = limiter if limiter is not None else RateLimiter()
    def app(environ,start_response):
        def respond(status,data):
            payload=json.dumps(data,ensure_ascii=False).encode("utf-8")
            start_response(status,[("Content-Type","application/json; charset=utf-8"),
                                   ("Cache-Control","no-store"),("Content-Length",str(len(payload)))])
            return [payload]
        try:
            actor=auth.authenticate(environ.get("HTTP_AUTHORIZATION"))
        except PermissionError:
            return respond("401 Unauthorized",{"error":"Invalid credentials"})
        if not limiter.allow(actor):
            return respond("429 Too Many Requests",{"error":"Rate limit exceeded"})
        if environ.get("REQUEST_METHOD")!="POST":
            return respond("405 Method Not Allowed",{"error":"POST required"})
        path=environ.get("PATH_INFO")
        if path not in ("/ask","/documents","/memory","/upload"):
            return respond("404 Not Found",{"error":"Unknown endpoint"})
        try:
            length=int(environ.get("CONTENT_LENGTH") or 0)
            if length<1:
                raise ValueError()
            if length>max_body:
                return respond("413 Payload Too Large",{"error":"Body too large"})
            if environ.get("CONTENT_TYPE","").split(";")[0].strip().lower()!="application/json":
                return respond("415 Unsupported Media Type",{"error":"JSON required"})
            data=json.loads(environ["wsgi.input"].read(length))
            if not isinstance(data,dict):
                raise ValueError()
            fields={"/ask":{"project","question"},"/documents":{"project","name","chunks"},
                    "/memory":{"project","kind","content","source"}, "/upload":{"project","name","file"}}[path]
            if set(data)!=fields:
                raise ValueError()
            if any(not isinstance(data[f],str) or not data[f].strip() for f in fields-{"chunks"}):
                raise ValueError()
            if path=="/documents" and (not isinstance(data["chunks"],list) or
                not data["chunks"] or any(not isinstance(c,str) or not c.strip() for c in data["chunks"])):
                raise ValueError()
        except (ValueError,TypeError,KeyError):
            return respond("400 Bad Request",{"error":"Invalid request"})
        try:
            if path=="/ask":
                locale = environ.get("HTTP_X_PKI_LANGUAGE")
                settings = {"language": locale} if locale in ("PT", "EN") else {}
                result=governed.ask(actor,data["project"],data["question"],min_score=min_score,**settings)
                return respond("200 OK",asdict(result))
            if path=="/upload":
                governed.governance.require(actor,data["project"],"document")
                try:
                    chunks=extract_chunks(data["name"],base64.b64decode(data["file"],validate=True))
                except Exception as exc:
                    raise ValueError("Invalid document") from exc
                result=governed.add_document(actor,data["project"],data["name"],chunks)
            elif path=="/documents":
                result=governed.add_document(actor,data["project"],data["name"],data["chunks"])
            else:
                result=governed.add_memory(actor,data["project"],data["kind"],data["content"],data["source"])
            return respond("200 OK",{"id":result})
        except PermissionError:
            return respond("403 Forbidden",{"error":"Access denied"})
        except ValueError:
            return respond("400 Bad Request",{"error":"Invalid data"})
        except Exception:
            return respond("500 Internal Server Error",{"error":"Operation failed"})
    return app
