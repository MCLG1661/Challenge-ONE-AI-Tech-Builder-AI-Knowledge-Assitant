"""Loopback-only pilot runtime. No public deployment."""
import argparse
import os
from pathlib import Path
from wsgiref.simple_server import make_server
from .auth import TokenAuth
from .governance import Governance, GovernedService
from .store import DocumentStore
from .memory import OperationalMemory
from .service import KnowledgeService
from .api import create_app
from .providers import gemini_generator
from .ui import with_ui

def build_app(directory, rank, generate, min_score):
    p=Path(directory)
    p.mkdir(parents=True,exist_ok=True,mode=0o700)
    service=KnowledgeService(DocumentStore(p/"docs.db"),OperationalMemory(p/"memory.db"),rank,generate)
    return with_ui(create_app(TokenAuth(p/"auth.db"),GovernedService(Governance(p/"access.db"),service),min_score=min_score))

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--data",required=True)
    sub=parser.add_subparsers(dest="command",required=True)
    boot=sub.add_parser("bootstrap")
    boot.add_argument("project")
    boot.add_argument("owner")
    issue=sub.add_parser("issue")
    issue.add_argument("actor")
    policy = sub.add_parser("policy", help="Trusted local operator only")
    policy.add_argument("project")
    policy.add_argument("owner")
    policy.add_argument("decision", choices=["allow", "deny"])
    policy.add_argument("purpose", choices=["read", "questions", "export"])
    policy.add_argument("--member")
    policy.add_argument("--kind", choices=["document", "memory"])
    policy.add_argument("--resource", type=int)
    lifecycle = sub.add_parser("lifecycle")
    lifecycle.add_argument("project")
    lifecycle.add_argument("owner")
    lifecycle.add_argument("action", choices=["control", "approve", "revoke"])
    lifecycle.add_argument("--doc", type=int)
    lifecycle.add_argument("--starts", type=int)
    lifecycle.add_argument("--ends", type=int)
    rule = sub.add_parser("sensitive")
    rule.add_argument("project")
    rule.add_argument("owner")
    rule.add_argument("phrase")
    queue = sub.add_parser("pending")
    queue.add_argument("project")
    queue.add_argument("owner")
    review = sub.add_parser("review")
    review.add_argument("project")
    review.add_argument("owner")
    review.add_argument("trace")
    review.add_argument("decision", choices=["approved", "rejected", "corrected"])
    serve=sub.add_parser("serve")
    serve.add_argument("--port",type=int,default=8765)
    serve.add_argument("--min-score",type=float,required=True)
    args=parser.parse_args()
    p=Path(args.data)
    if args.command in ("lifecycle", "review", "sensitive", "pending"):
        if not all((p/name).is_file() for name in ("access.db", "docs.db")):
            parser.error("Existing pilot required")
        governance = Governance(p/"access.db")
        if args.command == "pending":
            import json
            print(json.dumps(governance.pending(args.owner, args.project)))
        elif args.command == "review":
            governance.decide(args.owner, args.project, args.trace, args.decision)
        elif args.command == "sensitive":
            governance.refer_phrase(args.owner, args.project, args.phrase)
        else:
            governance.require(args.owner, args.project, "grant")
            DocumentStore(p/"docs.db").transition(args.project, args.owner, args.action,
                                                   args.doc, args.starts, args.ends)
        return
    if args.command == "policy":
        if not all((p/name).is_file() for name in ("access.db", "docs.db", "memory.db")):
            parser.error("Existing pilot databases required")
        enabled = args.decision == "allow"
        governance = Governance(p/"access.db")
        if args.purpose == "questions":
            if not args.member or args.kind or args.resource is not None:
                parser.error("questions requires only --member")
            governance.allow_questions(args.owner, args.project, args.member, enabled)
        else:
            if not args.kind or not args.resource or ((args.member is None) != (args.purpose == "export")):
                parser.error("Require --kind and --resource. Specify --member only for read")
            service = KnowledgeService(DocumentStore(p/"docs.db"), OperationalMemory(p/"memory.db"),
                                       None, None)
            GovernedService(governance, service).permission(
                args.owner, args.project, args.kind, args.resource, enabled, reader=args.member)
        return
    p.mkdir(parents=True,exist_ok=True,mode=0o700)
    if args.command=="bootstrap":
        Governance(p/"access.db").bootstrap(args.project,args.owner)
    elif args.command=="issue":
        print(TokenAuth(p/"auth.db").issue(args.actor))
    else:
        from google import genai
        from sentence_transformers import SentenceTransformer
        model=SentenceTransformer("sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2")
        client=genai.Client(api_key=os.environ["GEMINI_API_KEY"])
        def rank(q,texts):
            vectors=model.encode([q]+texts,normalize_embeddings=True)
            return vectors[1:] @ vectors[0]
        app=build_app(p,rank,gemini_generator(client,[os.environ["PKI_GEMINI_MODEL"]]),args.min_score)
        with make_server("127.0.0.1",args.port,app) as server:
            print(f"http://127.0.0.1:{args.port}")
            server.serve_forever()

if __name__=="__main__":
    main()
