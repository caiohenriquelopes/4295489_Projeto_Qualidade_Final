# Projeto Qualidade — Laboratório experimental de testes

## Objetivo e limitações

Este repositório disponibiliza **código-fonte, testes automatizados e evidências de execução** de um protótipo didático isolado da funcionalidade de realização e acompanhamento de pedidos do estudo de caso fictício **Raízes do Nordeste** (UNINTER, Trilha Qualidade de Software).

**Não** representa o sistema real de uma rede de restaurantes, um produto homologado, uma aplicação pública em produção, testes de segurança independentes, nem o resultado de avaliação com usuários.

## Executar os testes (Python 3.11+)

O laboratório usa apenas a biblioteca padrão do Python para o serviço HTTP e seus testes.

```bash
python -m unittest discover -s tests -v
```

Para reproduzir também a cobertura, instale `coverage` e execute:

```bash
python -m pip install coverage
python -m coverage run --source=app -m unittest discover -s tests -v
python -m coverage report -m
```

## Evidências disponíveis

- [`02_PUBLICAR_TESTES_NO_GITHUB/tests/test_service.py`](02_PUBLICAR_TESTES_NO_GITHUB/tests/test_service.py): 37 testes automatizados.
- [`02_PUBLICAR_TESTES_NO_GITHUB/evidencias/verificacao_final_unittest_2026-11-22.log`](02_PUBLICAR_TESTES_NO_GITHUB/evidencias/verificacao_final_unittest_2026-11-22.log): registro de execução local, 37 testes aprovados em 22/11/2026.
- [`02_PUBLICAR_TESTES_NO_GITHUB/evidencias/verificacao_final_cobertura_2026-11-22.txt`](02_PUBLICAR_TESTES_NO_GITHUB/evidencias/verificacao_final_cobertura_2026-11-22.txt): cobertura local de linhas de 92%.
- [`02_PUBLICAR_TESTES_NO_GITHUB/evidencias/verificacao_final_benchmark_2026-11-22.json`](02_PUBLICAR_TESTES_NO_GITHUB/evidencias/verificacao_final_benchmark_2026-11-22.json): medições locais de requisições `GET`.
- [`.github/workflows/testes.yml`](https://github.com/caiohenriquelopes/4295489_Projeto_Qualidade_Final/blob/main/.github/workflows/testes.yml): fluxo que executa a suíte de testes no GitHub Actions após cada envio de código.
- [Visualizar execuções dos testes](https://github.com/caiohenriquelopes/4295489_Projeto_Qualidade_Final/actions): Visualizar Testes automatizados 

No repositório público, abra a guia **Actions** e escolha a execução mais recente de **Testes automatizados - Python** para consultar o resultado independente no ambiente do GitHub. A execução pode levar algum tempo após a publicação.

## API somente local

```bash
python -m app.server
```

A API é acessível em `http://127.0.0.1:8765/health` **somente no computador do executor**; `localhost` não é link público. Os tokens de exemplo existentes no código são intencionalmente inseguros e servem apenas ao laboratório. **Não disponibilize este servidor diretamente na internet.**

## Escopo das conclusões

As evidências demonstram o funcionamento de testes unitários e HTTP locais sobre a implementação experimental, não validam fluxos reais de compra, pagamentos, disponibilidade mensal, escalabilidade em produção, autenticação forte ou conformidade integral com a LGPD. O cenário de carga local utiliza requisições `GET` e não 500 compradores simultâneos.
