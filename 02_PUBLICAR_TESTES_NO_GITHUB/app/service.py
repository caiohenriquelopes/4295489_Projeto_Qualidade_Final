"""Simulador de pedidos usado apenas para demonstração de QA com dados fictícios."""
import sqlite3,threading,time,uuid
TOKENS={'cliente-a':('cliente','C001'),'cliente-b':('cliente','C002'),
        'atendente-1':('atendente','U01'),'atendente-2':('atendente','U02'),
        'gateway-mock':('gateway',''), 'gestor-mock':('gestor','')}
STOCK={('U01','tapioca'):10,('U01','cuscuz'):12,('U02','tapioca'):7,('U02','cuscuz'):0}
CANAIS={'app','web','totem','balcao','pickup'}

class Falha(Exception):
    def __init__(self,codigo,mensagem,status=400):
        self.codigo,self.mensagem,self.status=codigo,mensagem,status
        super().__init__(mensagem)

class Pedidos:
    def __init__(self):
        self.db=sqlite3.connect(':memory:',check_same_thread=False)
        self.db.row_factory=sqlite3.Row; self.lock=threading.RLock()
        self.db.executescript('''
        CREATE TABLE estoque(unidade TEXT,produto TEXT,qtd INTEGER,PRIMARY KEY(unidade,produto));
        CREATE TABLE pedidos(id TEXT PRIMARY KEY,unidade TEXT,produto TEXT,qtd INTEGER,canal TEXT,
                 cliente TEXT,estado TEXT,chave TEXT,trace TEXT,UNIQUE(cliente,chave));
        CREATE TABLE eventos(id INTEGER PRIMARY KEY AUTOINCREMENT,pedido TEXT,chave TEXT,acao TEXT,
                 estado TEXT,trace TEXT,t REAL,UNIQUE(pedido,chave));
        CREATE TABLE consent(cliente TEXT PRIMARY KEY,promo INTEGER);
        ''')
        self.db.executemany('INSERT INTO estoque VALUES (?,?,?)',[(u,p,q) for (u,p),q in STOCK.items()])
        self.db.commit()

    def papel(self,token):
        if token not in TOKENS:raise Falha('SEM_SESSAO','Sessão fictícia inválida',401)
        return TOKENS[token]
    def quantidade(self,unidade,produto):
        x=self.db.execute('SELECT qtd FROM estoque WHERE unidade=? AND produto=?',(unidade,produto)).fetchone()
        return x['qtd'] if x else 0
    def _evento(self,id,chave,acao,estado,trace):
        self.db.execute('INSERT INTO eventos(pedido,chave,acao,estado,trace,t) VALUES (?,?,?,?,?,?)',
                        (id,chave,acao,estado,trace,time.time()))
    def _pedido(self,id):
        r=self.db.execute('SELECT * FROM pedidos WHERE id=?',(id,)).fetchone()
        if not r:raise Falha('NAO_EXISTE','Pedido inexistente',404)
        return r
    def _exibir(self,r):
        return {k:r[k] for k in ('id','unidade','produto','qtd','canal','estado','trace')}

    def criar(self,token,unidade='U01',produto='tapioca',qtd=1,canal='app',chave='abc-0001'):
        role,ref=self.papel(token)
        if role not in ('cliente','atendente'):raise Falha('ACESSO_NEGADO','Papel não autorizado',403)
        if unidade not in ('U01','U02'):raise Falha('UNIDADE_INVALIDA','Unidade desconhecida')
        if produto not in ('tapioca','cuscuz'):raise Falha('PRODUTO_INVALIDO','Produto desconhecido')
        if canal not in CANAIS:raise Falha('CANAL_INVALIDO','Canal inválido')
        if type(qtd)!=int or not 1<=qtd<=20:raise Falha('QTD_INVALIDA','Quantidade inválida')
        if not isinstance(chave,str) or len(chave)<4:raise Falha('CHAVE_INVALIDA','Informe idempotência')
        if role=='cliente' and canal=='balcao':raise Falha('ACESSO_NEGADO','Balcão requer atendente',403)
        if role=='atendente' and (ref!=unidade or canal!='balcao'):
            raise Falha('ACESSO_NEGADO','Atendente de outra unidade ou canal',403)
        cliente=ref if role=='cliente' else 'BALCAO-'+ref
        with self.lock:
            r=self.db.execute('SELECT * FROM pedidos WHERE cliente=? AND chave=?',(cliente,chave)).fetchone()
            if r:
                if (r['unidade'],r['produto'],r['qtd'],r['canal'])!=(unidade,produto,qtd,canal):
                    raise Falha('CHAVE_CONFLITANTE','Chave reutilizada com conteúdo diferente',409)
                return self._exibir(r)
            if self.quantidade(unidade,produto)<qtd:raise Falha('ESTOQUE','Estoque insuficiente',409)
            id='PD-'+uuid.uuid4().hex[:10];trace=uuid.uuid4().hex[:12]
            self.db.execute('UPDATE estoque SET qtd=qtd-? WHERE unidade=? AND produto=?',(qtd,unidade,produto))
            self.db.execute('INSERT INTO pedidos VALUES (?,?,?,?,?,?,?,?,?)',
                            (id,unidade,produto,qtd,canal,cliente,'AGUARDANDO_PAGAMENTO',chave,trace))
            self._evento(id,'CRIADO','CRIACAO','AGUARDANDO_PAGAMENTO',trace)
            self.db.commit();return self._exibir(self._pedido(id))

    def consultar(self,token,id):
        role,ref=self.papel(token)
        with self.lock:
            r=self._pedido(id)
            if role=='cliente' and r['cliente']!=ref:raise Falha('ACESSO_NEGADO','Outro cliente',403)
            if role=='atendente' and r['unidade']!=ref:raise Falha('ACESSO_NEGADO','Outra unidade',403)
            if role not in ('cliente','atendente','gestor'):raise Falha('ACESSO_NEGADO','Papel inválido',403)
            return self._exibir(r)

    def callback(self,token,id,resposta,chave):
        role,_=self.papel(token)
        if role!='gateway':raise Falha('ACESSO_NEGADO','Gateway simulado exigido',403)
        if resposta not in ('aprovado','negado','timeout'):raise Falha('RESPOSTA_INVALIDA','Resposta inválida')
        if not isinstance(chave,str) or len(chave)<4:raise Falha('EVENTO_INVALIDO','Chave de evento inválida')
        estado={'aprovado':'CONFIRMADO','negado':'CANCELADO','timeout':'AGUARDANDO_CONFIRMACAO'}[resposta]
        with self.lock:
            r=self._pedido(id)
            evt=self.db.execute('SELECT acao FROM eventos WHERE pedido=? AND chave=?',(id,chave)).fetchone()
            if evt:
                if evt['acao']!='PAG_'+resposta:raise Falha('EVENTO_CONFLITANTE','Mesmo evento com outro resultado',409)
                return self._exibir(r)
            if r['estado'] not in ('AGUARDANDO_PAGAMENTO','AGUARDANDO_CONFIRMACAO'):
                raise Falha('ESTADO_INVALIDO','Pagamento já finalizado',409)
            if resposta=='negado':self.db.execute('UPDATE estoque SET qtd=qtd+? WHERE unidade=? AND produto=?',(r['qtd'],r['unidade'],r['produto']))
            self.db.execute('UPDATE pedidos SET estado=? WHERE id=?',(estado,id))
            self._evento(id,chave,'PAG_'+resposta,estado,r['trace'])
            self.db.commit();return self._exibir(self._pedido(id))

    def avancar(self,token,id,novo):
        role,ref=self.papel(token)
        if role!='atendente':raise Falha('ACESSO_NEGADO','Atendente exigido',403)
        proximos={'CONFIRMADO':'EM_PREPARO','EM_PREPARO':'PRONTO','PRONTO':'ENTREGUE'}
        with self.lock:
            r=self._pedido(id)
            if r['unidade']!=ref:raise Falha('ACESSO_NEGADO','Outra unidade',403)
            if proximos.get(r['estado'])!=novo:raise Falha('TRANSICAO_INVALIDA','Transição proibida',409)
            self.db.execute('UPDATE pedidos SET estado=? WHERE id=?',(novo,id))
            self._evento(id,'ESTADO-'+novo,'AVANCO',novo,r['trace'])
            self.db.commit();return self._exibir(self._pedido(id))

    def consentir(self,token,permitir):
        role,cliente=self.papel(token)
        if role!='cliente':raise Falha('ACESSO_NEGADO','Cliente exigido',403)
        if type(permitir)!=bool:raise Falha('CONSENT_INVALIDO','Consentimento binário')
        with self.lock:
            self.db.execute('INSERT INTO consent VALUES (?,?) ON CONFLICT(cliente) DO UPDATE SET promo=excluded.promo',(cliente,int(permitir)))
            self.db.commit()
        return permitir
    def pode_promover(self,cliente):
        r=self.db.execute('SELECT promo FROM consent WHERE cliente=?',(cliente,)).fetchone()
        return bool(r and r['promo'])
    def metricas(self,token):
        role,_=self.papel(token)
        if role!='gestor':raise Falha('ACESSO_NEGADO','Gestor exigido',403)
        return dict(self.db.execute('SELECT estado, COUNT(*) n FROM pedidos GROUP BY estado').fetchall())
    def eventos(self,id):
        return [tuple(x) for x in self.db.execute('SELECT acao,estado,trace FROM eventos WHERE pedido=? ORDER BY id',(id,))]
    def fechar(self):self.db.close()
