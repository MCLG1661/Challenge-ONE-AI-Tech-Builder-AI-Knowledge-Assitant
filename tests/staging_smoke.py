"""Linux Gunicorn smoke test; no external AI or credentials."""
import json
import os
import socket
import subprocess
import sys
import tempfile
import time
import urllib.request
from pathlib import Path

def main():
    with tempfile.TemporaryDirectory() as tmp:
        p = Path(tmp)
        from prime_knowledge.auth import TokenAuth
        from prime_knowledge.governance import Governance
        Governance(p/"access.db").bootstrap("pilot","owner")
        token = TokenAuth(p/"auth.db").issue("owner")
        (p/"smoke_app.py").write_text(
            "import os,json\nfrom prime_knowledge.runtime import build_app\n"
            "app=build_app(os.environ['PKI_DATA_DIR'],lambda q,t:[0.9]*len(t),"
            "lambda p:json.dumps({'answer':'ok','citations':[1]}),0.5)\n")
        with socket.socket() as sock:
            sock.bind(("127.0.0.1",0))
            port=sock.getsockname()[1]
        env=dict(os.environ,PKI_DATA_DIR=tmp,PYTHONPATH=os.pathsep.join([tmp,str(Path.cwd())]))
        command=[sys.executable,"-m","gunicorn","-c","gunicorn-pki.conf.py",
                 "--bind",f"127.0.0.1:{port}","smoke_app:app"]
        def request(path,data=None):
            req=urllib.request.Request(f"http://127.0.0.1:{port}"+path,
                data=None if data is None else json.dumps(data).encode(),
                headers={"Authorization":"Bearer "+token,"Content-Type":"application/json"})
            with urllib.request.urlopen(req,timeout=10) as response:
                return response.read()
        for cycle in range(2):
            process=subprocess.Popen(command,env=env)
            try:
                for attempt in range(60):
                    if process.poll() is not None:
                        raise RuntimeError("Gunicorn exited")
                    try:
                        request("/")
                        break
                    except OSError:
                        time.sleep(0.5)
                else:
                    raise RuntimeError("Gunicorn startup timed out")
                if cycle==0:
                    request("/documents",{"project":"pilot","name":"sample","chunks":["policy"]})
                result=json.loads(request("/ask",{"project":"pilot","question":"policy"}))
                assert result["status"]=="answered" and result["sources"]
            finally:
                process.terminate()
                try:
                    process.wait(timeout=15)
                except subprocess.TimeoutExpired:
                    process.kill()
                    process.wait()
        print("Gunicorn HTTP and restart persistence smoke passed")

if __name__=="__main__":
    main()
