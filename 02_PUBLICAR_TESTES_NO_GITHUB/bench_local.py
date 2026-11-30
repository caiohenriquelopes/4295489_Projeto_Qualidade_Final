"""Medição de laboratório: GET de pedido existente; não é teste de produção."""
import json,urllib.request,concurrent.futures,threading,time,statistics,platform,datetime
from pathlib import Path
from app.server import servidor

srv,svc=servidor();th=threading.Thread(target=srv.serve_forever,daemon=True);th.start()
base=f'http://127.0.0.1:{srv.server_port}'
created=svc.criar('cliente-a',chave='bench-pedido')
url=base+'/orders/'+created['id']

def query(_):
    req=urllib.request.Request(url,headers={'X-Demo-Token':'cliente-a'})
    begin=time.perf_counter()
    try:
        with urllib.request.urlopen(req,timeout=10) as response:
            ok=(response.status==200 and json.load(response)['id']==created['id'])
    except Exception:ok=False
    return (time.perf_counter()-begin)*1000,ok
start=time.perf_counter()
with concurrent.futures.ThreadPoolExecutor(max_workers=20) as pool: items=list(pool.map(query,range(500)))
wall=time.perf_counter()-start
lat=sorted(x for x,ok in items);good=sum(ok for _,ok in items)
result={
 'natureza':'Medicao local de HTTP GET de um pedido com dados ficticios; NAO capacidade de 500 transacoes simultaneas de compra',
 'execucao_utc':datetime.datetime.now(datetime.timezone.utc).isoformat(),
 'host':platform.platform(), 'python':platform.python_version(),
 'url':'http://127.0.0.1:<porta_aleatoria>/orders/<pedido_ficticio>',
 'total_requisicoes':500, 'trabalhadores_concorrentes':20,
 'respostas_validas':good,'erros':500-good,
 'p50_ms':round(statistics.median(lat),3),'p95_ms':round(lat[int(0.95*(len(lat)-1))],3),
 'max_ms':round(max(lat),3),'tempo_total_s':round(wall,3),
 'observacao':'Resultados de localhost, sem rede externa, sem interface grafica, sem persistencia duravel e sem carga comercial.'}
Path('evidencias/benchmark_local.json').write_text(json.dumps(result,indent=2,ensure_ascii=False),encoding='utf-8')
print(json.dumps(result,ensure_ascii=False,indent=2))
srv.shutdown();srv.server_close();svc.fechar();th.join(timeout=3)
