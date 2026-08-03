# task-manager-api

API de Task Manager em Python/Flask. Este projeto foi **refatorado para MVC** pela skill
`refactor-arch` — o relatório de auditoria que originou as mudanças está em
[`../reports/audit-project-3.md`](../reports/audit-project-3.md).

Diferente dos outros dois projetos, este já tinha `models/`, `routes/`, `services/` e `utils/`.
O problema era que as camadas estavam vazias de uso: `services/notification_service.py` não era
importado por ninguém, `utils/helpers.py` tinha 116 linhas e nenhuma função chamada, e
`Task.is_overdue()` existia enquanto a mesma regra estava reescrita seis vezes nos blueprints.
A refatoração **preencheu as camadas que já existiam** em vez de criar uma estrutura nova.

## Como rodar

```bash
python -m venv venv && source venv/bin/activate
pip install -r requirements.txt
cp .env.example .env          # ajuste SECRET_KEY antes de qualquer uso real
python seed.py                # rode antes do primeiro boot
python run.py
```

A aplicação sobe em `http://localhost:5000`. O `seed.py` popula o SQLite (`instance/tasks.db`)
com usuários, categorias e tasks de exemplo — as senhas agora são gravadas com scrypt.

## Estrutura

```
run.py                          entry point
app.py                          composition root — create_app()
seed.py                         carga de dados de desenvolvimento
database.py                     instância SQLAlchemy
errors.py                       erros de domínio
config/settings.py              configuração vinda do ambiente
models/
├── task.py, user.py, category.py    entidades (métodos de domínio agora em uso)
├── constants.py                     status, roles, limites, now_utc()
└── repositories/                    todas as consultas ORM
services/                       regras de negócio (sem Flask)
controllers/                    fronteira HTTP: valida → delega → responde
routes/                         blueprints declarativos + schemas marshmallow
middlewares/                    error handler central, auth
utils/helpers.py                o que sobrou de genuinamente compartilhado
```

## Configuração

Toda configuração vem de variáveis de ambiente (ver `.env.example`) — `python-dotenv` já estava
no `requirements.txt` e agora é de fato usado. Não há segredo literal no código. Em
`APP_ENV=production` a aplicação recusa subir sem `SECRET_KEY` e com `DEBUG=true`.

`AUTH_ENABLED=false` por padrão: o middleware está implementado e aplicado às rotas
privilegiadas, mas desligado para não quebrar clientes existentes. O `POST /login` já devolve um
token assinado (HMAC-SHA256, com expiração) no lugar do `fake-jwt-token-<id>` anterior.

## Endpoints

22 rotas, todas preservadas.

| Método | Rota | | Método | Rota |
|---|---|---|---|---|
| GET | `/` | | GET | `/users` |
| GET | `/health` | | GET | `/users/<id>` |
| GET | `/tasks` | | POST | `/users` |
| GET | `/tasks/<id>` | | PUT | `/users/<id>` |
| POST | `/tasks` | | DELETE | `/users/<id>` |
| PUT | `/tasks/<id>` | | GET | `/users/<id>/tasks` |
| DELETE | `/tasks/<id>` | | POST | `/login` |
| GET | `/tasks/search` | | GET | `/categories` |
| GET | `/tasks/stats` | | POST | `/categories` |
| GET | `/reports/summary` | | PUT | `/categories/<id>` |
| GET | `/reports/user/<id>` | | DELETE | `/categories/<id>` |

## Mudanças de contrato

- **O campo `password` não aparece mais nas respostas** de `GET /users`, `GET /users/<id>`,
  `POST /users`, `PUT /users/<id>` e `POST /login`. O serializador devolvia o hash MD5 do
  usuário para qualquer chamador anônimo.
- **`POST /login`** devolve um token assinado com expiração; o campo continua se chamando
  `token`.
- **Erros são uniformemente `{"error": ...}`** com o status correto. Casos que antes viravam
  500 agora respondem o código adequado — por exemplo `PUT /tasks/<id>` com
  `{"priority": "abc"}` responde 400 em vez de estourar `TypeError`.
- **`DELETE /categories/<id>`** desassocia as tasks (`category_id = NULL`) antes de remover a
  categoria, em vez de deixá-las apontando para uma linha inexistente.

Os demais corpos de resposta são idênticos aos originais.
