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
    p.mkdir(parents=True,exist_ok=True)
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
    serve=sub.add_parser("serve")
    serve.add_argument("--port",type=int,default=8765)
    serve.add_argument("--min-score",type=float,required=True)
    args=parser.parse_args()
    p=Path(args.data)
    p.mkdir(parents=True,exist_ok=True)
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
