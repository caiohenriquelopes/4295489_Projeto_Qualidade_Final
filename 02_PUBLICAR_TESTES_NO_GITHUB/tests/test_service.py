import unittest,concurrent.futures,json,urllib.request,urllib.error,threading
from app.service import Pedidos,Falha
from app.server import servidor
A='cliente-a'; B='cliente-b'; AT='atendente-1'; G='gateway-mock'; M='gestor-mock'
class TestePedidos(unittest.TestCase):
    def setUp(self):self.s=Pedidos()
    def tearDown(self):self.s.fechar()
    def falha(self,cod,func):
        with self.assertRaises(Falha) as cm:func()
        self.assertEqual(cm.exception.codigo,cod)
    def pedido(self,**kw):return self.s.criar(A,**kw)
    def test_01_criar_app(self):self.assertEqual(self.pedido()['estado'],'AGUARDANDO_PAGAMENTO')
    def test_02_canal_web(self):self.assertEqual(self.pedido(canal='web')['canal'],'web')
    def test_03_canal_totem(self):self.assertEqual(self.pedido(canal='totem')['canal'],'totem')
    def test_04_canal_pickup(self):self.assertEqual(self.pedido(canal='pickup')['canal'],'pickup')
    def test_05_balcao_autorizado(self):self.assertEqual(self.s.criar(AT,canal='balcao')['canal'],'balcao')
    def test_06_quantidade_zero(self):self.falha('QTD_INVALIDA',lambda:self.pedido(qtd=0))
    def test_07_quantidade_nao_inteira(self):self.falha('QTD_INVALIDA',lambda:self.pedido(qtd='2'))
    def test_08_produto_invalido(self):self.falha('PRODUTO_INVALIDO',lambda:self.pedido(produto='pizza'))
    def test_09_unidade_invalida(self):self.falha('UNIDADE_INVALIDA',lambda:self.pedido(unidade='U03'))
    def test_10_estoque_zero_u02(self):self.falha('ESTOQUE',lambda:self.pedido(unidade='U02',produto='cuscuz'))
    def test_11_sem_sessao(self):self.falha('SEM_SESSAO',lambda:self.s.criar('x'))
    def test_12_cliente_acesso_negado(self):
        id=self.pedido()['id'];self.falha('ACESSO_NEGADO',lambda:self.s.consultar(B,id))
    def test_13_atendente_unitaria(self):self.falha('ACESSO_NEGADO',lambda:self.s.criar(AT,unidade='U02',canal='balcao'))
    def test_14_aprovacao(self):
        id=self.pedido()['id'];self.assertEqual(self.s.callback(G,id,'aprovado','evento01')['estado'],'CONFIRMADO')
    def test_15_recusa_libera_estoque(self):
        id=self.pedido()['id'];self.assertEqual(self.s.quantidade('U01','tapioca'),9)
        self.s.callback(G,id,'negado','evento01');self.assertEqual(self.s.quantidade('U01','tapioca'),10)
    def test_16_timeout_nao_e_recusa(self):
        id=self.pedido()['id'];self.assertEqual(self.s.callback(G,id,'timeout','evento01')['estado'],'AGUARDANDO_CONFIRMACAO')
    def test_17_timeout_posterior_aprovacao(self):
        id=self.pedido()['id'];self.s.callback(G,id,'timeout','evento01');self.assertEqual(self.s.callback(G,id,'aprovado','evento02')['estado'],'CONFIRMADO')
    def test_18_callback_repetido_idempotente(self):
        id=self.pedido()['id'];self.s.callback(G,id,'aprovado','evento01');self.s.callback(G,id,'aprovado','evento01');self.assertEqual(len(self.s.eventos(id)),2)
    def test_19_callback_contraditorio(self):
        id=self.pedido()['id'];self.s.callback(G,id,'timeout','evento01');self.falha('EVENTO_CONFLITANTE',lambda:self.s.callback(G,id,'aprovado','evento01'))
    def test_20_cliente_nao_forja_pagamento(self):
        id=self.pedido()['id'];self.falha('ACESSO_NEGADO',lambda:self.s.callback(A,id,'aprovado','evento01'))
    def test_21_preparo_sem_confirmacao(self):
        id=self.pedido()['id'];self.falha('TRANSICAO_INVALIDA',lambda:self.s.avancar(AT,id,'EM_PREPARO'))
    def test_22_transicoes_normais(self):
        id=self.pedido()['id'];self.s.callback(G,id,'aprovado','evento01')
        for e in ('EM_PREPARO','PRONTO','ENTREGUE'):self.assertEqual(self.s.avancar(AT,id,e)['estado'],e)
    def test_23_salto_de_estado(self):
        id=self.pedido()['id'];self.s.callback(G,id,'aprovado','evento01');self.falha('TRANSICAO_INVALIDA',lambda:self.s.avancar(AT,id,'ENTREGUE'))
    def test_24_marketing_padrao_negado(self):self.assertFalse(self.s.pode_promover('C001'))
    def test_25_revogacao_marketing(self):
        self.s.consentir(A,True);self.assertTrue(self.s.pode_promover('C001'))
        self.s.consentir(A,False);self.assertFalse(self.s.pode_promover('C001'))
    def test_26_repeticao_pedido_mesma_chave(self):
        x=self.pedido();y=self.pedido();self.assertEqual(x['id'],y['id']);self.assertEqual(self.s.quantidade('U01','tapioca'),9)
    def test_27_chave_conflitante(self):
        self.pedido();self.falha('CHAVE_CONFLITANTE',lambda:self.pedido(qtd=2))
    def test_28_rastreio_trace(self):
        r=self.pedido();self.assertEqual(r['trace'],self.s.eventos(r['id'])[0][2])
    def test_29_estoque_por_unidade(self):
        self.pedido(qtd=2);self.assertEqual(self.s.quantidade('U02','tapioca'),7)
    def test_30_metricas_protegidas(self):
        self.falha('ACESSO_NEGADO',lambda:self.s.metricas(A));self.assertEqual(self.s.metricas(M),{})
    def test_31_estoque_concorrente(self):
        def exec(i):
            try:self.pedido(chave='paralelo-'+str(i));return True
            except Falha as e:
                if e.codigo=='ESTOQUE':return False
                raise
        with concurrent.futures.ThreadPoolExecutor(max_workers=16) as pool:r=list(pool.map(exec,range(35)))
        self.assertEqual(sum(r),10);self.assertEqual(self.s.quantidade('U01','tapioca'),0)
    def test_32_pagamento_nega_reprocessamento(self):
        id=self.pedido()['id'];self.s.callback(G,id,'negado','evento01');self.falha('ESTADO_INVALIDO',lambda:self.s.callback(G,id,'aprovado','evento02'))
class TesteHTTP(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.http,cls.svc=servidor();cls.th=threading.Thread(target=cls.http.serve_forever,daemon=True);cls.th.start()
        cls.base='http://127.0.0.1:'+str(cls.http.server_port)
    @classmethod
    def tearDownClass(cls):cls.http.shutdown();cls.http.server_close();cls.svc.fechar();cls.th.join(timeout=2)
    def requisicao(self,caminho,token='',obj=None):
        req=urllib.request.Request(self.base+caminho,data=json.dumps(obj).encode() if obj is not None else None,
              headers={'X-Demo-Token':token,'Content-Type':'application/json'})
        try:
            with urllib.request.urlopen(req,timeout=5) as r:return r.status,json.load(r)
        except urllib.error.HTTPError as e:return e.code,json.load(e)
    def test_33_health_local(self):self.assertEqual(self.requisicao('/health')[0],200)
    def test_34_http_criacao(self):self.assertEqual(self.requisicao('/orders',A,{'chave':'web-http-01'})[0],201)
    def test_35_http_pedido_alheio(self):
        _,r=self.requisicao('/orders',A,{'chave':'web-http-02'});self.assertEqual(self.requisicao('/orders/'+r['id'],B)[0],403)
    def test_36_http_metricas_protegidas(self):self.assertEqual(self.requisicao('/admin/metrics',A)[0],403)
    def test_37_http_opcao_consentimento(self):self.assertEqual(self.requisicao('/privacy/consent',A,{'permitir':True})[0],200)
if __name__=='__main__':unittest.main(verbosity=2)
