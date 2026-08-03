# code-smells-project

API de E-commerce em Python/Flask. Este projeto foi **refatorado para MVC** pela skill
`refactor-arch` — o relatório de auditoria que originou as mudanças está em
[`../reports/audit-project-1.md`](../reports/audit-project-1.md).

## Como rodar

```bash
python -m venv venv && source venv/bin/activate
pip install -r requirements.txt
cp .env.example .env          # ajuste SECRET_KEY antes de qualquer uso real
python run.py
```

A aplicação sobe em `http://localhost:5000`. O banco SQLite (`loja.db`) é criado e populado
automaticamente no primeiro boot, com as senhas de exemplo já gravadas com hash.

Para limpar e repopular o banco (substitui o antigo endpoint `POST /admin/reset-db`):

```bash
python -m scripts.reset_db
```

## Estrutura

```
run.py                          entry point
src/
├── app.py                      composition root — create_app()
├── config/settings.py          configuração vinda do ambiente
├── errors.py                   erros de domínio
├── infrastructure/             conexão, schema/seed, logging
├── models/                     entidades + repositórios (todo o SQL vive aqui)
├── services/                   regras de negócio (sem Flask)
├── controllers/                fronteira HTTP: valida → delega → responde
├── views/                      blueprints, schemas de validação, envelope de resposta
└── middlewares/                error handler central, auth
scripts/reset_db.py             manutenção via CLI
```

## Configuração

Toda configuração vem de variáveis de ambiente (ver `.env.example`). Não há segredo literal no
código. Em `APP_ENV=production` a aplicação recusa subir sem `SECRET_KEY` e com `DEBUG=true`.

`AUTH_ENABLED=false` por padrão: o middleware de autenticação está implementado e aplicado às
rotas privilegiadas, mas desligado para não quebrar clientes existentes. O `POST /login` já
devolve um token assinado (HMAC-SHA256) no campo `token`, para os clientes migrarem antes de a
flag ser ligada.

## Endpoints

17 rotas. Os dois endpoints administrativos do código original (`POST /admin/query`, que
executava SQL arbitrário do cliente, e `POST /admin/reset-db`, que apagava todas as tabelas sem
autenticação) foram removidos — ver F02 no relatório de auditoria.

| Método | Rota | Descrição |
|---|---|---|
| GET | `/` | índice da API |
| GET | `/health` | status e contagens |
| GET | `/produtos` | lista produtos |
| GET | `/produtos/busca` | busca por `q`, `categoria`, `preco_min`, `preco_max` |
| GET | `/produtos/<id>` | detalhe |
| POST | `/produtos` | cria |
| PUT | `/produtos/<id>` | atualiza |
| DELETE | `/produtos/<id>` | remove |
| GET | `/usuarios` | lista usuários |
| GET | `/usuarios/<id>` | detalhe |
| POST | `/usuarios` | cadastra |
| POST | `/login` | autentica |
| POST | `/pedidos` | cria pedido (transacional) |
| GET | `/pedidos` | lista todos |
| GET | `/pedidos/usuario/<id>` | pedidos de um usuário |
| PUT | `/pedidos/<id>/status` | altera status |
| GET | `/relatorios/vendas` | relatório de vendas |

## Mudanças de contrato

Além da remoção dos dois endpoints `/admin/*`, três respostas mudaram por serem vazamentos de
dado sensível:

- `GET /usuarios` e `GET /usuarios/<id>` não devolvem mais o campo `senha`.
- `GET /health` não devolve mais `secret_key`, `db_path`, `debug` e `ambiente`.
- Corpos de erro passaram a ser uniformemente `{"erro": ..., "sucesso": false}`.

O restante dos corpos de resposta é idêntico ao original.
