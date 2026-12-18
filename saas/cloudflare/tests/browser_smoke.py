import json, tempfile
from pathlib import Path
from playwright.sync_api import sync_playwright
from reportlab.pdfgen import canvas
from http.server import ThreadingHTTPServer, SimpleHTTPRequestHandler
from threading import Thread
import functools
root=Path(__file__).resolve().parents[1]/'dist'
aid='12345678-1234-4567-89ab-123456789abc'; chunks=[]; seen=[]
account={'id':aid,'name':'Cliente fictício','status':'approved','access_granted':True,'plan':'trial'}
headers={'Access-Control-Allow-Origin':'*','Access-Control-Allow-Headers':'*','Access-Control-Allow-Methods':'GET,POST,OPTIONS'}
class Handler(SimpleHTTPRequestHandler):
 def end_headers(self):
  self.send_header('Content-Security-Policy',"default-src 'self'; script-src 'self' 'wasm-unsafe-eval'; style-src 'self'; img-src 'self' data: blob:; font-src 'self'; connect-src 'self' https://qxixnudfdpcevdscyqfz.supabase.co; worker-src 'self' blob:; object-src 'none'; base-uri 'none'; frame-ancestors 'none'; form-action 'self'")
  super().end_headers()
 def log_message(self,*args): pass
server=ThreadingHTTPServer(('127.0.0.1',0),functools.partial(Handler,directory=str(root)))
Thread(target=server.serve_forever,daemon=True).start()
with tempfile.TemporaryDirectory() as td:
 pdf=str(Path(td)/'ficticio.pdf')
 c=canvas.Canvas(pdf);c.drawString(75,750,'A equipe deve revisar os documentos de seguranca toda sexta-feira.');c.showPage();c.save()
 with sync_playwright() as p:
  browser=p.chromium.launch(headless=True,args=['--no-sandbox'])
  page=browser.new_page(viewport={'width':1280,'height':900})
  errors=[];page.on('pageerror',lambda e:errors.append(str(e)))
  def handle(route):
   r=route.request;path=r.url.split('.supabase.co',1)[-1];name=path.rsplit('/',1)[-1];data=r.post_data_json if r.post_data else {}
   if r.method=='OPTIONS': route.fulfill(status=204,headers=headers);return
   seen.append(name)
   response=None
   if path.startswith('/auth/v1/token'):response={'access_token':'test.session.token'}
   elif path=='/auth/v1/user':response={'id':'fixture','email_confirmed_at':'2026-12-18'}
   elif name=='ka_release_state':response='development'
   elif name=='ka_my_account':response=account
   elif name=='ka_is_admin':response=False
   elif name=='ka_commercial_status':response={'enabled':False}
   elif name=='ka_privacy_mine':response=[]
   elif name=='ka_workspace_usage':response={'queries_used':0,'queries_limit':30,'documents_used':int(bool(chunks)),'documents_limit':5,'chunks_used':len(chunks),'chunks_limit':180}
   elif name=='ka_workspace_library':response=chunks
   elif name=='ka_workspace_history':response=[]
   elif name=='ka_workspace_add':
    assert data['doc_name']=='ficticio.pdf' and data['chunks'][0]['page']==1 and 'sexta-feira' in data['chunks'][0]['content'], data
    chunks.extend(dict(r,chunk_id=f'fixture-{i}',document_id='fixture-doc',name='ficticio.pdf',ordinal=i+1) for i,r in enumerate(data['chunks']));response={'created':True}
   elif name=='ka_workspace_reserve':response=True
   elif name=='ka_workspace_finish':response=[{'chunk_id':x} for x in data['chunk_ids']]
   else:raise AssertionError(path)
   route.fulfill(status=200,headers=headers,content_type='application/json',body=json.dumps(response))
  page.route('https://qxixnudfdpcevdscyqfz.supabase.co/**',handle)
  page.goto('http://127.0.0.1:'+str(server.server_port))
  page.get_by_role('textbox',name='E-mail',exact=True).fill('teste@example.invalid')
  page.get_by_label('Senha',exact=True).fill('senha-ficticia')
  page.get_by_role('button',name='Continuar').click()
  page.get_by_text('Base documental privada').wait_for()
  page.locator('input[type=file]').set_input_files(pdf)
  page.get_by_role('checkbox',name='Confirmo que tenho autorização').check()
  page.get_by_role('button',name='Adicionar documento').click()
  page.get_by_text('Documento adicionado.',exact=True).wait_for(timeout=15000)
  page.get_by_label('Pergunta',exact=True).fill('Quando deve revisar os documentos de segurança?')
  page.get_by_role('button',name='Consultar',exact=True).click()
  page.get_by_text('Consulta concluída.',exact=True).wait_for(timeout=10000)
  page.get_by_text('A equipe deve revisar os documentos de seguranca toda sexta-feira.',exact=True).wait_for()
  assert 'ka_workspace_finish' in seen and not errors,errors
  browser.close()
server.shutdown()
print('PASS: browser login, PDF extraction, upload, query, citations; mocked backend, no real data.')
