"""API HTTP local do laboratório. Tokens são demonstrações, NÃO autenticação real."""
import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlparse
from .service import Pedidos,Falha

class Handler(BaseHTTPRequestHandler):
    service=None
    def log_message(self,*args):pass
    def out(self,status,obj):
        data=json.dumps(obj,ensure_ascii=False).encode('utf8')
        self.send_response(status)
        for k,v in [('Content-Type','application/json; charset=utf-8'),('Cache-Control','no-store'),('Content-Length',str(len(data)))]:self.send_header(k,v)
        self.end_headers();self.wfile.write(data)
    def body(self):
        try:
            size=int(self.headers.get('Content-Length','0'))
            if size<0 or size>10000:raise Falha('TAMANHO_INVALIDO','Excede 10 KB',413)
            obj=json.loads(self.rfile.read(size))
            if not isinstance(obj,dict):raise ValueError()
            return obj
        except (ValueError,UnicodeDecodeError):raise Falha('JSON_INVALIDO','Objeto JSON inválido')
    def run(self,method):
        parts=[x for x in urlparse(self.path).path.split('/') if x]
        token=self.headers.get('X-Demo-Token','')
        try:
            if method=='GET' and parts==['health']:return self.out(200,{'status':'ok','scope':'laboratorio'})
            if method=='POST' and parts==['orders']:
                b=self.body();return self.out(201,self.service.criar(token,**b))
            if method=='GET' and len(parts)==2 and parts[0]=='orders':return self.out(200,self.service.consultar(token,parts[1]))
            if method=='POST' and len(parts)==3 and parts[0]=='orders' and parts[2]=='payment':
                b=self.body();return self.out(200,self.service.callback(token,parts[1],b.get('resposta'),b.get('chave')))
            if method=='POST' and len(parts)==3 and parts[0]=='orders' and parts[2]=='status':
                return self.out(200,self.service.avancar(token,parts[1],self.body().get('novo')))
            if method=='POST' and parts==['privacy','consent']:
                return self.out(200,{'consentimento':self.service.consentir(token,self.body().get('permitir'))})
            if method=='GET' and parts==['admin','metrics']:
                return self.out(200,{'contagens':self.service.metricas(token)})
            return self.out(404,{'erro':'ROTA_INVALIDA'})
        except Falha as exc:return self.out(exc.status,{'erro':exc.codigo,'mensagem':exc.mensagem})
        except Exception:return self.out(500,{'erro':'FALHA_INTERNA'})
    def do_GET(self):self.run('GET')
    def do_POST(self):self.run('POST')

def servidor(porta=0):
    svc=Pedidos()
    class Local(Handler):service=svc
    return ThreadingHTTPServer(('127.0.0.1',porta),Local),svc

if __name__=='__main__':
    srv,svc=servidor(8765)
    print('Laboratório: http://127.0.0.1:8765 (não público)',flush=True)
    try:srv.serve_forever()
    finally:srv.server_close();svc.fechar()
