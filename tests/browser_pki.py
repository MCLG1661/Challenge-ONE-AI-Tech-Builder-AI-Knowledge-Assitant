import json
import tempfile
import threading
from pathlib import Path
from wsgiref.simple_server import make_server
from playwright.sync_api import sync_playwright, expect
from prime_knowledge.runtime import build_app
from prime_knowledge.auth import TokenAuth
from prime_knowledge.governance import Governance

def main():
    with tempfile.TemporaryDirectory() as tmp:
        p=Path(tmp)
        Governance(p/"access.db").bootstrap("pilot","admin")
        token=TokenAuth(p/"auth.db").issue("admin")
        app=build_app(p,lambda q,t:[.9]*len(t),
            lambda p:json.dumps({"answer":"Synthetic policy","citations":[1]}),.5)
        with make_server("127.0.0.1",0,app) as server:
            thread=threading.Thread(target=server.serve_forever,daemon=True)
            thread.start()
            try:
                with sync_playwright() as pw:
                    browser=pw.chromium.launch()
                    page=browser.new_page()
                    page.goto(f"http://127.0.0.1:{server.server_port}")
                    page.locator("#token").fill(token)
                    page.locator("#project").fill("pilot")
                    page.locator("#file").set_input_files({"name":"policy.txt","mimeType":"text/plain","buffer":b"Synthetic policy"})
                    page.locator("#upload").click()
                    expect(page.locator("#result")).to_contain_text('"id"')
                    page.locator("#content").fill("Approved")
                    page.locator("#source").fill("ADR-1")
                    with page.expect_response(lambda r:r.url.endswith("/memory")) as response:
                        page.locator("#memory").click()
                    assert response.value.status==200
                    page.locator("#question").fill("Policy?")
                    page.locator("#ask").click()
                    expect(page.locator("#result")).to_contain_text("Synthetic policy")
                    expect(page.locator("#result")).to_contain_text("document:")
                    page.locator("#project").fill("unauthorized")
                    for language, message in (("PT", "Acesso negado"), ("EN", "Access denied")):
                        page.locator("#locale").select_option(language)
                        with page.expect_response(lambda r: r.url.endswith("/ask")) as denial:
                            page.locator("#ask").click()
                        assert denial.value.status == 403
                        expect(page.locator("#result")).to_contain_text(message)
                    browser.close()
                print("Browser acceptance passed")
            finally:
                server.shutdown()
                thread.join(timeout=5)

if __name__=="__main__":
    main()
