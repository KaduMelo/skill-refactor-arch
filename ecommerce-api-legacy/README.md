# ecommerce-api-legacy

LMS API (com fluxo de checkout) em Node.js/Express. Este projeto foi **refatorado para MVC**
pela skill `refactor-arch` — o relatório de auditoria que originou as mudanças está em
[`../reports/audit-project-2.md`](../reports/audit-project-2.md).

## Como rodar

```bash
npm install
cp .env.example .env
npm start
```

A aplicação sobe em `http://localhost:3000`. O banco SQLite é em memória e carrega as seeds
automaticamente no boot — a senha do usuário de exemplo agora é gravada com hash (scrypt).

Exemplos de requisições estão em `api.http`.

## Estrutura

```
server.js                       entry point
src/
├── app.js                      composition root — buildApp()
├── config/index.js             configuração vinda do ambiente
├── errors/AppError.js          erros de domínio
├── infrastructure/             conexão promisificada, migrations, seed, logger
├── models/                     repositórios (todo o SQL vive aqui)
├── services/                   regras de negócio (checkout, relatório, gateway, hash, cache)
├── controllers/                fronteira HTTP
├── routes/index.js             tabela de rotas declarativa
└── middlewares/                error handler, validação, auth
```

`src/AppManager.js` e `src/utils.js` foram removidos: a God Class que abria o banco, criava o
schema, registrava as rotas e implementava as regras foi dissolvida nessas camadas.

## Configuração

Toda configuração vem de variáveis de ambiente (ver `.env.example`). Não há segredo literal no
código — as credenciais que estavam em `src/utils.js` (senha do banco de produção, chave
`pk_live_` do gateway de pagamento, usuário SMTP) **devem ser consideradas comprometidas e
rotacionadas**, já que continuam no histórico do Git.

`AUTH_ENABLED=false` por padrão: o middleware de autenticação está implementado e aplicado a
`/api/admin/financial-report` e `DELETE /api/users/:id`, mas desligado para não quebrar os
clientes existentes — o projeto não tem endpoint de login para emitir tokens.

## Endpoints

| Método | Rota | Descrição |
|---|---|---|
| POST | `/api/checkout` | matrícula com cobrança (transacional) |
| GET | `/api/admin/financial-report` | receita e alunos por curso |
| DELETE | `/api/users/:id` | remove usuário (cascata em matrículas e pagamentos) |

As chaves do payload de checkout (`usr`, `eml`, `pwd`, `c_id`, `card`) foram **mantidas** — o
mapeamento para nomes de domínio acontece uma única vez, na fronteira, em
`src/middlewares/validate.js`.

## Mudanças de contrato

Corpos de sucesso preservados byte a byte, exceto onde indicado:

- **Erros agora são JSON** (`{"error": "..."}`) em vez de texto puro. Os status codes e as
  mensagens são idênticos aos originais (`Bad Request`, `Curso não encontrado`,
  `Pagamento recusado`).
- **`DELETE /api/users/:id`** devolve `"Usuário deletado, junto com suas matrículas e
  pagamentos."` — a mensagem anterior avisava que os registros ficavam órfãos, o que deixou de
  ser verdade com o `ON DELETE CASCADE`.
- **`DELETE` de um id inexistente** responde 404 em vez de 200 (antes o erro do banco era
  ignorado e a resposta era sempre 200).
- **`POST /api/checkout` sem `pwd`** responde 400 em vez de criar a conta com a senha padrão
  `123456`.
