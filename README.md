# refactor-arch — Skill de Auditoria e Refatoração Arquitetural

Uma Claude Code Skill que audita uma codebase de backend em busca de anti-patterns de
arquitetura, segurança e qualidade, e a refatora para o padrão MVC — **agnóstica de tecnologia**.

Validada em três projetos legados com stacks e níveis de organização diferentes:

| Projeto | Stack | Estado inicial | Findings | Resultado |
|---|---|---|---|---|
| [`code-smells-project/`](code-smells-project/) | Python 3.10 + Flask 3.1.1 | 4 arquivos, camadas só no nome | **23** (7 CRITICAL) | ✅ 17/17 endpoints |
| [`ecommerce-api-legacy/`](ecommerce-api-legacy/) | Node.js 22 + Express 4 | God Class de 141 linhas | **17** (4 CRITICAL) | ✅ 3/3 endpoints |
| [`task-manager-api/`](task-manager-api/) | Python 3.10 + Flask 3.0.0 | Camadas existentes mas não usadas | **21** (4 CRITICAL) | ✅ 22/22 endpoints |

**Total: 61 findings · 59/59 checks de validação verdes.**

Relatórios completos em [`reports/`](reports/). A skill vive em
`<projeto>/.claude/skills/refactor-arch/` (uma cópia idêntica em cada um dos três projetos).

---

## A) Análise Manual

Leitura manual do código dos três projetos, antes de escrever a skill. Os problemas abaixo são
os que definiram o catálogo de anti-patterns; a lista completa (com evidência e `file:line`
exatos) está nos relatórios.

### Projeto 1 — `code-smells-project` (Python/Flask, API de E-commerce)

| # | Severidade | Problema | Onde | Por que importa |
|---|---|---|---|---|
| 1 | **CRITICAL** | SQL Injection em 19 statements — toda a camada de dados concatena entrada do usuário na string SQL | [`models.py:109-111`](reports/audit-project-1.md) e outros 18 | A query de login concatena `email` e `senha`: `{"email": "x' OR '1'='1' --"}` autentica como o primeiro usuário da tabela, que no seed é o **admin**. Comprometimento total sem credenciais. |
| 2 | **CRITICAL** | Endpoint que executa SQL arbitrário do cliente | `app.py:59-78` (`POST /admin/query`) | Qualquer pessoa com acesso de rede executa `DROP TABLE` ou lê senhas. `POST /admin/reset-db` apaga as 4 tabelas, também sem autenticação. |
| 3 | **CRITICAL** | Senhas em texto puro, comparadas dentro do SQL | `models.py:126-129`, `database.py:31` | Qualquer leitura da tabela — pela injeção, pelo `/admin/query` ou pelo próprio `GET /usuarios` — entrega credenciais utilizáveis. Usuários reutilizam senhas: o dano extrapola a aplicação. |
| 4 | **CRITICAL** | `GET /health` devolve `secret_key`, `db_path` e `debug`; `GET /usuarios` devolve a coluna `senha` | `controllers.py:285-289`, `models.py:83` | Endpoints não autenticados. Um `curl` anônimo obtém a chave de assinatura da aplicação e a lista de e-mails com senhas. É o vazamento mais barato de explorar do projeto. |
| 5 | **HIGH** | Conexão singleton global com `check_same_thread=False` | `database.py:4-11` | Remove exatamente a proteção que impediria uso concorrente indevido. Com o servidor multi-thread, duas requisições compartilham cursor e transação — e o `commit()` de uma confirma a escrita parcial da outra. |
| 6 | **HIGH** | `criar_pedido` faz 4 escritas dependentes sem transação nem rollback | `models.py:133-169` | Uma exceção no meio deixa pedido sem itens ou estoque decrementado sem pedido. Combinado com o item 5, o estado parcial vaza para outra requisição. |
| 7 | **MEDIUM** | N+1: `1 + N + (N×M)` queries nas listagens de pedidos | `models.py:171-201`, `203-233` | 100 pedidos de 3 itens = 401 round-trips. É o gargalo natural do sistema. |
| 8 | **MEDIUM** | Validação divergente entre create e update | `controllers.py:52-54` vs `72-90` | A checagem de categoria existe no POST e não no PUT: um `PUT` grava uma categoria inválida que o `POST` rejeitaria. Prova de que a duplicação já divergiu. |
| 9 | **LOW** | Magic numbers nas faixas de desconto | `models.py:256-262` | `10000/5000/1000` e `0.1/0.05/0.02` sem nome: alterar uma regra de negócio vira caça a literais. |
| 10 | **LOW** | `cursor2`/`cursor3`, parâmetro `id` sombreando o builtin, e nomes de arquivo que mentem | `models.py:24, 187-193` | `models.py` não contém modelos: contém repositórios **e** serviços. Quem procura a regra de desconto não olha lá. |

### Projeto 2 — `ecommerce-api-legacy` (Node.js/Express, LMS com checkout)

| # | Severidade | Problema | Onde | Por que importa |
|---|---|---|---|---|
| 1 | **CRITICAL** | Chave `pk_live_` do gateway de pagamento e senha do banco de produção literais no código | `src/utils.js:3-4` | Qualquer um com acesso ao repositório (ou ao histórico, ou a um fork de CI) pode emitir cobranças em nome da empresa. |
| 2 | **CRITICAL** | God Class: `AppManager` abre o banco, cria o schema, semeia, registra rotas e implementa as regras | `src/AppManager.js:1-141` | Exercitar a regra "cartão começando com 4 é aprovado" exige subir Express e SQLite. É o caso de escola da definição de CRITICAL do desafio. |
| 3 | **CRITICAL** | Número do cartão impresso no log junto com a chave do gateway | `src/AppManager.js:45` | Violação direta de PCI-DSS 3.4 e de LGPD. Logs vão para agregadores e backups com controle de acesso muito mais frouxo que o do banco. |
| 4 | **CRITICAL** | `badCrypto` não é hash: concatena 10.000× os 2 primeiros caracteres do base64 da senha | `src/utils.js:17-23` | O resultado depende só dos ~2 primeiros caracteres: `"senhaforte"` e `"senhaX"` produzem o mesmo valor. Colisão massiva, reversível por base64-decode, sem salt. Pior que texto puro, porque simula proteção. |
| 5 | **HIGH** | Callback hell de 5 níveis com contadores manuais (`coursesPending`, `enrPending`) | `src/AppManager.js:80-129` | Os `err` internos são ignorados → relatório incompleto com status 200. Se `db.all` falhar, `enrollments.length` lança TypeError dentro de um callback e **derruba o processo**. E o contador só decrementa no sucesso: qualquer erro pendura a requisição. |
| 6 | **HIGH** | Checkout sem transação: 3 escritas dependentes encadeadas por callback | `src/AppManager.js:50-62` | Falha no `INSERT` de `payments` deixa a matrícula gravada — aluno com acesso ao curso sem pagamento registrado, e o relatório financeiro diverge da realidade permanentemente. |
| 7 | **MEDIUM** | Nenhum middleware de erro; `res.status(500).send('Erro DB')` inline | `src/AppManager.js:38, 41, 51...` | Erro de banco na busca do curso vira `404 "Curso não encontrado"`, mascarando falha de infra como erro de dados. |
| 8 | **MEDIUM** | Validação só de presença, sem tipo | `src/AppManager.js:29-35` | `card` numérico faz `cc.startsWith` lançar TypeError e derruba o processo. Checkout sem `pwd` cria conta com a senha `"123456"`. |
| 9 | **LOW** | `totalRevenue` exportado, importado e nunca lido nem escrito | `src/utils.js:10, 25` | Sugere que existe uma soma de receita em memória. Não existe — e como números são exportados por valor em CommonJS, nem funcionaria. |
| 10 | **LOW** | `u, e, p, cid, cc` para dados de domínio | `src/AppManager.js:29-33` | `e` é a convenção universal para `error` em JS e aqui guarda um e-mail. `p` e `cc` escondem que são dados sensíveis — o que ajuda a explicar como o vazamento do item 3 passou despercebido. |

### Projeto 3 — `task-manager-api` (Python/Flask, Task Manager parcialmente organizado)

| # | Severidade | Problema | Onde | Por que importa |
|---|---|---|---|---|
| 1 | **CRITICAL** | Senhas com MD5 sem salt | `models/user.py:29-32` | O hash de `'1234'` é `81dc9bdb52d04dc20036dbd8313ed055`, um dos valores mais catalogados da internet. Uma GPU comum testa bilhões de MD5/s. |
| 2 | **CRITICAL** | O serializador de `User` inclui `password` — e é usado em 5 endpoints, incluindo `POST /login` | `models/user.py:21` | `GET /users` é público: um chamador anônimo obtém em uma requisição o material para quebrar todas as contas offline. Junto com o item 1, é o par mais grave do projeto. |
| 3 | **CRITICAL** | Token de login é `'fake-jwt-token-' + str(user.id)` e nenhuma rota o verifica | `routes/user_routes.py:210` | Adivinhável e irrelevante ao mesmo tempo. Qualquer anônimo apaga usuários, lê o relatório de produtividade da equipe e se promove a `admin` via `PUT /users/<id>`. |
| 4 | **HIGH** | **Camadas decorativas**: `services/notification_service.py` nunca é importado; `utils/helpers.py` tem 116 linhas e nenhuma função chamada; `Task.is_overdue()`, `User.is_admin()` nunca são invocados | `services/`, `utils/`, `models/` | O pior dos dois mundos: o leitor confia na estrutura e procura a regra em `services/`, onde ela não está. Manutenção feita "no lugar certo" não afeta o comportamento. |
| 5 | **HIGH** | A regra de "tarefa atrasada" reescrita **seis vezes**, sempre com 4 níveis de `if` | `task_routes.py:30-39, 71-80, 283-287`, `user_routes.py:171-180`, `report_routes.py:34-43, 132-135` | Sete implementações da mesma regra (contando o método do model que ninguém chama). Uma mudança de política exige acertar as seis, e a sétima continuará mentindo. |
| 6 | **HIGH** | 46 chamadas ao ORM dentro dos blueprints; `summary_report` faz 17 queries em um handler de 90 linhas | `routes/report_routes.py:12-101` | Nenhum relatório pode ser gerado fora de uma requisição HTTP — nem por agendador, nem por CLI, nem em teste. |
| 7 | **MEDIUM** | N+1: uma query de usuário e uma de categoria **por tarefa** em `GET /tasks` | `routes/task_routes.py:41-57` | `1 + 2N` queries: 201 round-trips para 100 tarefas. |
| 8 | **MEDIUM** | Agregações em Python: `Task.query.all()` para contar atrasadas | `report_routes.py:30-43`, `task_routes.py:275-287` | Carrega a tabela inteira em memória a cada chamada do relatório — custo proporcional ao total, não ao resultado. |
| 9 | **LOW** | Lista de status válidos escrita à mão em **dez** lugares, apesar de `VALID_STATUSES` existir em `utils/helpers.py:110` | `task_routes.py:110, 177, 32...` | As constantes corretas existem e estão desatualizadas por construção, porque ninguém as importa. |
| 10 | **LOW** | `import json, os, sys, time` sem nenhum uso; `marshmallow`, `requests` e `python-dotenv` declaradas e nunca importadas | `task_routes.py:7`, `requirements.txt:4-6` | O manifesto sugere que o projeto valida com marshmallow, faz chamadas HTTP e carrega `.env`. Nada disso acontece. |

---

## B) Construção da Skill

### Decisões de design

**O SKILL.md é orquestração; o conhecimento fica nas referências.** O `SKILL.md` tem 119 linhas
e contém apenas o fluxo das três fases, as regras de operação e o formato exato dos banners. Os
1.464 restantes vivem em cinco arquivos carregados **sob demanda**, um por fase:

```
.claude/skills/refactor-arch/
├── SKILL.md                                 119 linhas — o fluxo
└── references/
    ├── project-analysis.md                  144 — heurísticas de detecção (Fase 1)
    ├── antipattern-catalog.md               328 — 29 anti-patterns + APIs deprecated (Fase 2)
    ├── report-template.md                   141 — formato do relatório (Fase 2)
    ├── architecture-guidelines.md           195 — regras do MVC alvo (Fase 3)
    └── refactoring-playbook.md              656 — 28 transformações antes/depois (Fase 3)
```

Carregar o playbook de 656 linhas durante a Fase 1 é desperdício de contexto — a tabela no topo
do `SKILL.md` diz explicitamente qual arquivo ler em cada fase.

**Regras de operação que mudaram o resultado**, todas no `SKILL.md`:

- *"Never guess a finding. Every finding must cite a real file and real line numbers you have
  read. If you cannot cite a line, drop the finding."* — sem isso o agente produz findings
  plausíveis mas inventados, e o relatório perde o valor.
- *"Behavior is the contract"* — a Fase 3 só pode alterar um endpoint se a mudança estiver
  declarada no relatório e aprovada no gate.
- *"Adapt to what exists"* — foi o que impediu a skill de recriar `services/` do zero no
  projeto 3, onde a pasta já existia (vazia de uso).
- *"Fix anything that regressed and re-validate. Do not report success on a red run."* — a
  validação é para corrigir, não para relatar.

### Anti-patterns incluídos e por quê

29 anti-patterns (o mínimo pedido era 8), distribuídos como a escala do desafio:

| Grupo | IDs | O que cobre |
|---|---|---|
| CRITICAL | AP-01…AP-07 | SQL Injection, credenciais hardcoded, God Class, endpoint de execução arbitrária, hash de senha quebrado, vazamento de dado sensível, ausência de autenticação |
| HIGH | AP-08…AP-16 | Regra de negócio no controller, acesso a dados na apresentação, estado global mutável, dependências fixas, callback hell, ausência de transação, integridade referencial, exceções engolidas, regra duplicada |
| MEDIUM | AP-17…AP-24 | N+1, validação ausente, erro não centralizado, log via `print`, defaults inseguros, contrato inconsistente, coleção sem paginação, agregação ineficiente |
| LOW | AP-25…AP-28 | Magic numbers, código morto, nomenclatura, condicionais redundantes |
| Deprecated | AP-29 | Tabelas por stack (Python/Flask/SQLAlchemy e Node/Express) + regra cross-stack |

A escolha não foi genérica: **cada ID saiu de um problema observado na análise manual**. AP-12
(callback hell com contador manual) existe por causa do relatório financeiro do projeto 2;
AP-16 (regra duplicada) por causa da regra de atraso reescrita seis vezes no projeto 3; AP-04
(endpoint de execução arbitrária) por causa do `POST /admin/query` do projeto 1. Um catálogo
montado a partir de uma lista genérica de code smells teria perdido os três.

Os sinais de detecção são **acionáveis, não adjetivos**. Em vez de "código mal organizado":

> `AP-17` — *"query dentro de um laço sobre o resultado de outra query"*, *"acesso lazy a
> relacionamento por item (`len(u.tasks)` dentro de `for u in users`)"*.

E cada entrada diz também o que **não** é hit, para reduzir falso positivo:

> `AP-01` — *"Not a hit: chamadas parametrizadas — `execute(sql, (a, b))`, `WHERE id = ?`."*

**Detecção de APIs deprecated (AP-29)** é uma varredura obrigatória, com tabelas por stack e
versão. É o único item do catálogo que a skill precisa reportar explicitamente como
`none detected` quando limpo — silêncio não é resposta aceitável. Foi o que produziu o achado
mais volumoso do projeto 3 (18 `datetime.utcnow()` + 46 usos da Legacy Query API do SQLAlchemy)
e uma resposta honesta de "nenhuma" no projeto 1.

### Como a skill é agnóstica de tecnologia

Quatro mecanismos:

1. **Detecção por manifesto, confirmada por import.** `project-analysis.md` mapeia
   `requirements.txt` / `package.json` / `go.mod` / `composer.json` / `pom.xml` / `Gemfile` /
   `Cargo.toml` → linguagem, e um sinal de import → framework (11 frameworks tabelados). Uma
   dependência declarada e nunca importada não é o framework — é código morto (AP-26).
2. **Anti-patterns descritos como *forma*, com exemplos por stack.** AP-10 (estado global) é
   *"objeto mutável no escopo do módulo, reatribuído em runtime"* — e então mostra
   `global db_connection` **e** `let globalCache = {}`. A forma é a regra; a sintaxe é
   ilustração.
3. **Camadas, não diretórios.** `architecture-guidelines.md` define responsabilidades e a regra
   de dependência (dependências apontam só para dentro), e depois dá o layout concreto por
   stack. O alvo é o mesmo; os nomes de arquivo seguem a convenção da linguagem
   (`produto_repository.py` vs `productRepository.js`).
4. **O playbook alterna as linguagens de propósito.** Dos 28 padrões, uns são exemplificados em
   Python e outros em Node — para o agente não ancorar em uma stack só.

O teste real foi copiar a pasta sem alterar um byte e rodar nos outros dois projetos. Os três
`.claude/skills/refactor-arch/` do repositório são idênticos:

```bash
$ diff -r code-smells-project/.claude/skills/refactor-arch \
          ecommerce-api-legacy/.claude/skills/refactor-arch   # sem diferenças
$ diff -r code-smells-project/.claude/skills/refactor-arch \
          task-manager-api/.claude/skills/refactor-arch       # sem diferenças
```

### Desafios encontrados

**1. Preservar o contrato quando o contrato *é* o bug.**
`DELETE /api/users/:id` do projeto 2 respondia `"Usuário deletado, mas as matrículas e
pagamentos ficaram sujos no banco."` — a mensagem documentava o defeito. Corrigir a cascata
obriga a mudar a mensagem. A regra que resolveu: **toda alteração de contrato precisa estar
listada no relatório da Fase 2 e ser aprovada no gate**, nunca aplicada em silêncio. Cinco
mudanças foram declaradas e aprovadas; todas as outras respostas são idênticas byte a byte.

**2. Migrar `datetime.utcnow()` sem quebrar comparações.**
A substituição óbvia — `datetime.now(timezone.utc)` — devolve um datetime *aware*, e as colunas
`DateTime` do projeto 3 (e todos os registros já gravados) são *naive*. Comparar
`task.due_date < datetime.now(timezone.utc)` lançaria `TypeError` em `GET /tasks`,
`/tasks/stats`, `/reports/summary` e `/users/<id>/tasks`. A solução foi um único
`now_utc()` em `models/constants.py` devolvendo naive-UTC, com a razão documentada no código. A
armadilha entrou no playbook como aviso explícito (P28), para não ser redescoberta na próxima
execução.

**3. Um projeto com camadas que não eram camadas.**
No projeto 3 a heurística "existe `services/`, logo o projeto é em camadas" daria a resposta
errada. `project-analysis.md` passou a exigir julgamento por **onde as responsabilidades de
fato moram**, com um aviso direto: *"A `services/` directory whose files are never imported does
not make a project layered"*. A verificação prática é um grep de import — foi assim que
`notification_service.py` (48 linhas, zero importações) e `utils/helpers.py` (116 linhas, zero
chamadas) apareceram como o achado HIGH central do projeto.

**4. Autenticação não cabe num refactor sem quebrar clientes.**
Os três projetos não têm autenticação em rota nenhuma, e dois nem emitem token. Ligar isso
quebraria todos os clientes existentes. A saída foi entregar o middleware **funcional e
aplicado** às rotas privilegiadas, atrás de `AUTH_ENABLED` com default `false`, e — o ponto
importante — **manter o finding como parcialmente resolvido no relatório**. Reportar AP-07 como
resolvido porque o código existe, sem estar ativo, seria mentir no relatório. O playbook (P7)
diz isso explicitamente.

**5. Validação que corrige em vez de relatar.**
A primeira versão do `SKILL.md` mandava "validar e reportar". Isso produz um `✗ endpoints
respondem` e um encerramento. A redação final é *"Fix anything that regressed and re-validate.
Do not report success on a red run."* — e a Fase 3 imprime `✗` honestamente quando algo falha,
em vez de arredondar para verde.

---

## C) Resultados

### Resumo dos relatórios

| Projeto | CRITICAL | HIGH | MEDIUM | LOW | Total | Deprecated (AP-29) |
|---|---|---|---|---|---|---|
| `code-smells-project` | 7 | 6 | 6 | 4 | **23** | nenhuma (varredura limpa) |
| `ecommerce-api-legacy` | 4 | 6 | 4 | 3 | **17** | 4 (sqlite3 `verbose()`, Express 4, callbacks sem `next(err)`, `self = this`) |
| `task-manager-api` | 4 | 6 | 7 | 4 | **21** | 6 (18× `utcnow()`, 46× Legacy Query API, MD5, 2 versões desatualizadas, config redundante) |
| **Total** | **15** | **18** | **17** | **11** | **61** | |

### Antes / depois

**Projeto 1 — `code-smells-project`**

```
ANTES  (4 arquivos, 780 linhas)          DEPOIS (28 arquivos, 1.635 linhas)
app.py         rotas + 2 endpoints admin  run.py                 entry point
controllers.py validação + notificação    src/app.py             create_app()
models.py      SQL + regra + formatação   src/config/            settings via ambiente
database.py    conexão global singleton   src/infrastructure/    database, schema, logging
                                          src/models/            entidades + 3 repositórios
19 queries por concatenação               src/services/          5 serviços
16 try/except copiados                    src/controllers/       4 controllers
0 transações                              src/views/             blueprints, schemas, responses
                                          src/middlewares/       error handler, auth
                                          scripts/reset_db.py    ex-/admin/reset-db
```

**Projeto 2 — `ecommerce-api-legacy`**

```
ANTES  (3 arquivos, 180 linhas)           DEPOIS (26 arquivos, 1.141 linhas)
src/app.js       6 linhas de bootstrap    server.js              entry point
src/AppManager.js  God Class 141 linhas   src/app.js             buildApp()
src/utils.js     segredos + estado global src/config/            env-driven
                                          src/infrastructure/    db promisificado, migrations, logger
5 níveis de callback aninhado             src/models/            5 repositórios
2 contadores manuais de conclusão         src/services/          checkout, report, gateway, hasher, cache
0 transações, 0 FKs declaradas            src/controllers/       3 controllers
                                          src/routes/index.js    declarativo
                                          src/middlewares/       error, validate, auth
```

**Projeto 3 — `task-manager-api`** (estrutura preservada, camadas preenchidas)

```
ANTES  (15 arquivos, 1.158 linhas)        DEPOIS (30 arquivos, 1.773 linhas)
models/     entidades + métodos não usados models/         + constants.py, + repositories/ (3)
routes/     809 linhas com 46 queries ORM  routes/         blueprints declarativos + schemas.py
services/   48 linhas nunca importadas     services/       4 serviços em uso + notification refatorado
utils/      116 linhas nunca chamadas      utils/          reduzido ao que é usado
app.py      app no escopo do módulo        app.py          create_app()
                                           config/, controllers/, middlewares/, errors.py, run.py
```

### Validação

Script reproduzível: [`scripts/validate-all.sh`](scripts/validate-all.sh) — sobe cada projeto do
zero e refaz todas as requisições, comparando com o baseline capturado **antes** da refatoração.

```
==============================================
PROJETO 1 — code-smells-project (Python/Flask)
==============================================
  boot: OK (pid 1226429)
  OK   GET /                                  200      OK   POST /login                   200
  OK   GET /health                            200      OK   POST /pedidos                 201
  OK   GET /produtos                          200      OK   GET /pedidos                  200
  OK   GET /produtos/busca                    200      OK   GET /pedidos/usuario/2        200
  OK   GET /produtos/1                        200      OK   PUT /pedidos/1/status         200
  OK   POST /produtos                         201      OK   GET /relatorios/vendas        200
  OK   PUT /produtos/1                        200      OK   SQLi login bloqueada          401
  OK   DELETE /produtos/11                    200      OK   /admin/query removido         404
  OK   GET /usuarios                          200      OK   /admin/reset-db removido      404
  OK   GET /usuarios/1                        200      senha vazando em /usuarios? não (OK)
  OK   POST /usuarios                         201      secret_key vazando em /health? não (OK)

==============================================
PROJETO 2 — ecommerce-api-legacy (Node/Express)
==============================================
  boot: OK (pid 1226605)
  OK   POST /api/checkout (aprovado)          200
  OK   POST /api/checkout (recusado)          400
  OK   POST /api/checkout (bad req)           400
  OK   POST /api/checkout (404 curso)         404
  OK   GET /api/admin/financial-report        200
  OK   DELETE /api/users/1                    200
  OK   DELETE /api/users/999                  404
  cartão redigido no log? sim (OK)
  processo sobreviveu? sim (OK)

==============================================
PROJETO 3 — task-manager-api (Python/Flask)
==============================================
  boot: OK (pid 1226691)
  OK   GET /                    200    OK   POST /users              201
  OK   GET /health              200    OK   PUT /users/4             200
  OK   GET /tasks               200    OK   DELETE /users/4          200
  OK   GET /tasks/1             200    OK   POST /login              200
  OK   GET /tasks/search        200    OK   GET /categories          200
  OK   GET /tasks/stats         200    OK   POST /categories         201
  OK   POST /tasks              201    OK   PUT /categories/5        200
  OK   PUT /tasks/11            200    OK   DELETE /categories/5     200
  OK   DELETE /tasks/11         200    OK   GET /reports/summary     200
  OK   GET /users               200    OK   GET /reports/user/1      200
  OK   GET /users/1             200    OK   PUT priority invalida    400
  OK   GET /users/1/tasks       200    password vazando em /users? não (OK)
                                       password vazando em /login? não (OK)

==============================================
TOTAL: 59 OK / 0 FAIL
==============================================
```

Comparação de corpo, e não só de status — `GET /relatorios/vendas` antes e depois:

```jsonc
// baseline (antes da refatoração)                    // depois — idêntico
{"dados":{"desconto_aplicavel":0,                     {"dados":{"desconto_aplicavel":0,
  "faturamento_bruto":179.8,                            "faturamento_bruto":179.8,
  "faturamento_liquido":179.8,                          "faturamento_liquido":179.8,
  "pedidos_aprovados":1,"pedidos_cancelados":0,         "pedidos_aprovados":1,"pedidos_cancelados":0,
  "pedidos_pendentes":0,"ticket_medio":179.8,           "pedidos_pendentes":0,"ticket_medio":179.8,
  "total_pedidos":1},"sucesso":true}                    "total_pedidos":1},"sucesso":true}
```

Correções verificadas por comportamento, não por inspeção:

```
$ curl -X POST localhost:5000/login -d '{"email":"x'"'"' OR '"'"'1'"'"'='"'"'1","senha":"y"}'
  {"erro":"Email ou senha inválidos","sucesso":false}          401   # antes: 200 como admin

$ curl -X DELETE localhost:3000/api/users/1 && curl localhost:3000/api/admin/financial-report
  [{"course":"Clean Architecture","revenue":0,"students":[]}, ...]   # antes: student "Unknown" com receita contabilizada

# rollback do checkout recusado (projeto 2)
  pagamento recusado -> 400 {"error":"Pagamento recusado"}
  usuario orfao criado: 0 (esperado 0 — rollback funcionou)          # antes: usuário criado e mantido
  matriculas          : 1 (esperado 1 — apenas a do seed)

$ grep '"card"' logs   →  {"card":"****4444", ...}                   # antes: PAN completo + pk_live_
```

Re-scan dos anti-patterns após a refatoração (ocorrências fora de docstrings):

| Verificação | P1 | P2 | P3 |
|---|---|---|---|
| SQL por concatenação | 0 | 0 | 0 |
| Segredo literal | 0 | 0 | 0 |
| `print()` / `console.log` no código de aplicação | 0 | 0 | 0 |
| Estado global mutável | 0 | 0 | 0 |
| SQL/ORM em views/controllers/rotas | 0 | 0 | 0 |
| `except:` nu / `catch` vazio | 0 | 0 | 0 |
| APIs deprecated | 0 | 0 | 0 |
| Arquivos legados removidos | ✓ | ✓ | ✓ |

### Checklist de validação

| | P1 | P2 | P3 |
|---|:--:|:--:|:--:|
| **Fase 1 — Análise** | | | |
| Linguagem detectada corretamente | ✅ Python 3.10 | ✅ Node.js 22 | ✅ Python 3.10 |
| Framework detectado corretamente | ✅ Flask 3.1.1 | ✅ Express ^4.18.2 | ✅ Flask 3.0.0 + SQLAlchemy |
| Domínio descrito corretamente | ✅ E-commerce | ✅ LMS com checkout | ✅ Task Manager |
| Nº de arquivos condiz com a realidade | ✅ 4 | ✅ 3 | ✅ 15 |
| **Fase 2 — Auditoria** | | | |
| Relatório segue o template | ✅ | ✅ | ✅ |
| Cada finding tem arquivo e linhas exatos | ✅ | ✅ | ✅ |
| Findings ordenados CRITICAL → LOW | ✅ | ✅ | ✅ |
| Mínimo de 5 findings | ✅ 23 | ✅ 17 | ✅ 21 |
| Detecção de APIs deprecated | ✅ (limpa, declarada) | ✅ 4 | ✅ 6 |
| Pausa e pede confirmação antes da Fase 3 | ✅ | ✅ | ✅ |
| **Fase 3 — Refatoração** | | | |
| Estrutura de diretórios segue MVC | ✅ | ✅ | ✅ |
| Configuração extraída, sem hardcoded | ✅ | ✅ | ✅ |
| Models criados para abstrair dados | ✅ 3 repos | ✅ 5 repos | ✅ 3 repos |
| Views/Routes separadas para roteamento | ✅ 4 blueprints | ✅ `routes/index.js` | ✅ 4 blueprints |
| Controllers concentram o fluxo | ✅ 4 | ✅ 3 | ✅ 5 |
| Error handling centralizado | ✅ | ✅ | ✅ |
| Entry point claro | ✅ `run.py` | ✅ `server.js` | ✅ `run.py` |
| Aplicação inicia sem erros | ✅ | ✅ | ✅ |
| Endpoints originais respondem | ✅ 17/17 | ✅ 3/3 | ✅ 22/22 |

### Comportamento da skill em stacks diferentes

- **A Fase 1 acertou as três stacks** sem nenhuma dica no prompt. O caso interessante foi o
  projeto 3: `marshmallow`, `requests` e `python-dotenv` estavam no `requirements.txt` mas
  nunca eram importadas — a regra "confirmar a dependência por um import real" evitou descrever
  o projeto como algo que ele não era, e virou o finding F20.
- **A Fase 2 produziu contagens parecidas em volumes muito diferentes de código**: 17 findings
  em 180 linhas (projeto 2) contra 23 em 780 (projeto 1). Densidade de problema não acompanha
  tamanho, e o catálogo por *forma* capturou isso.
- **A Fase 3 se comportou de forma bem diferente nos três**, que era o objetivo do requisito de
  adaptação: extração completa no projeto 1 (monolito plano), dissolução de God Class +
  promisificação no projeto 2 (o único cujo problema estrutural era a forma do fluxo assíncrono,
  não a distribuição das responsabilidades), e **preenchimento** no projeto 3 — onde mover
  diretórios teria sido puro ruído, porque as pastas certas já existiam e o problema era estarem
  vazias de uso.
- **O único ajuste que a skill exigiu entre projetos foi zero.** As mesmas cinco referências,
  copiadas sem alteração, cobriram Python raw-SQL, Node callback-based e Python ORM.

### Findings deliberadamente não resolvidos

Honestidade de relatório importa mais que um número redondo:

| Finding | Projetos | Estado | Motivo |
|---|---|---|---|
| Autenticação/autorização (AP-07) | P1 F07, P2 F09, P3 F04 | **Parcial** | Middleware implementado, aplicado às rotas privilegiadas e testado, mas atrás de `AUTH_ENABLED=false`. Ligar quebra todos os clientes atuais — é decisão de produto, não de refatoração. |
| Contrato de resposta inconsistente (AP-22) | P2 F14 | **Parcial** | Erros foram padronizados em JSON; os corpos de sucesso divergentes (objeto, array, texto puro) foram **mantidos**. Normalizá-los é breaking change e pede versionamento de API. |
| Paginação (AP-23) | P1 F19, P3 F18 | **Resolvido com default compatível** | `limit`/`offset` com clamp no repositório, mas o default preserva o comportamento atual — clientes que não passam parâmetro continuam recebendo o que recebiam. |

Além disso, **as credenciais que estavam versionadas continuam comprometidas**: removê-las do
HEAD não as remove do histórico do Git. A chave `pk_live_` do projeto 2, as `SECRET_KEY` dos
projetos 1 e 3 e a senha SMTP do projeto 3 precisam ser rotatadas na infraestrutura — é ação de
operação, fora do alcance de qualquer refatoração de código.

---

## D) Como Executar

### Pré-requisitos

- [Claude Code](https://docs.anthropic.com/en/docs/claude-code/overview) instalado e autenticado
- Python 3.10+ (projetos 1 e 3) e Node.js 18+ (projeto 2)
- `curl` para validar os endpoints

### Executar a skill

A skill já está em `.claude/skills/refactor-arch/` nos três projetos. Basta invocá-la a partir
da raiz do projeto que se quer auditar:

```bash
cd code-smells-project     && claude "/refactor-arch"
cd ../ecommerce-api-legacy && claude "/refactor-arch"
cd ../task-manager-api     && claude "/refactor-arch"
```

A skill executa as três fases em sequência e **pausa após a Fase 2**, imprimindo o relatório e
perguntando `Proceed with refactoring (Phase 3)? [y/n]`. Nenhum arquivo é criado, alterado ou
removido antes de uma resposta afirmativa. Respondendo `n`, o relatório em
`reports/audit-<projeto>.md` é o entregável e o código fica intacto.

Para usar em **outro** projeto, copie a pasta — ela não tem nada acoplado a estes três:

```bash
cp -r code-smells-project/.claude/skills/refactor-arch /caminho/do/projeto/.claude/skills/
```

### Rodar os projetos refatorados

```bash
# Projeto 1 — Python/Flask, http://localhost:5000
cd code-smells-project
python -m venv venv && source venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
python run.py

# Projeto 2 — Node/Express, http://localhost:3000
cd ecommerce-api-legacy
npm install && cp .env.example .env
npm start

# Projeto 3 — Python/Flask, http://localhost:5000
cd task-manager-api
python -m venv venv && source venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
python seed.py       # rode antes do primeiro boot
python run.py
```

> Os projetos 1 e 3 usam a porta 5000 — rode um de cada vez, ou ajuste `PORT` no `.env`.

### Validar que a refatoração funcionou

O jeito mais rápido é o script que sobe cada projeto do zero e refaz todas as requisições:

```bash
./scripts/validate-all.sh
```

Saída esperada: `TOTAL: 59 OK / 0 FAIL`. O script depende dos venvs dos projetos 1 e 3 e do
`node_modules` do projeto 2 (comandos de instalação acima).

Para validar manualmente:

```bash
# 1. a aplicação sobe sem erro
cd code-smells-project && python run.py

# 2. os endpoints respondem com o contrato original
curl -s localhost:5000/produtos | head -c 120
curl -s -X POST localhost:5000/pedidos -H 'Content-Type: application/json' \
     -d '{"usuario_id":2,"itens":[{"produto_id":2,"quantidade":2}]}'

# 3. as vulnerabilidades foram fechadas
curl -s -X POST localhost:5000/login -H 'Content-Type: application/json' \
     -d '{"email":"x'"'"' OR '"'"'1'"'"'='"'"'1","senha":"y"}'   # 401, não 200
curl -s localhost:5000/usuarios | grep -c '"senha"'              # 0
curl -s localhost:5000/health   | grep -c 'secret_key'           # 0

# 4. os anti-patterns não voltam num re-scan
grep -rnE "execute\(.*\+" src/                                   # vazio
grep -rnE "SECRET_KEY *= *['\"]" src/                            # vazio
grep -rlnE "cursor\.|db\.session" src/views/ src/controllers/    # vazio
```

O projeto 2 tem exemplos prontos em [`ecommerce-api-legacy/api.http`](ecommerce-api-legacy/api.http),
incluindo os casos de erro e de rollback.

---

## Estrutura do repositório

```
skill-refactor-arch/
├── README.md                          este arquivo
├── scripts/validate-all.sh            validação reproduzível dos 3 projetos
│
├── code-smells-project/               Projeto 1 — Python/Flask (E-commerce)
│   ├── .claude/skills/refactor-arch/  SKILL.md + 5 arquivos de referência
│   ├── run.py, scripts/, src/         código refatorado (MVC)
│   └── .env.example, requirements.txt
│
├── ecommerce-api-legacy/              Projeto 2 — Node.js/Express (LMS + checkout)
│   ├── .claude/skills/refactor-arch/  cópia idêntica da skill
│   ├── server.js, src/                código refatorado (MVC)
│   └── .env.example, api.http, package.json
│
├── task-manager-api/                  Projeto 3 — Python/Flask (Task Manager)
│   ├── .claude/skills/refactor-arch/  cópia idêntica da skill
│   ├── run.py, app.py, seed.py        código refatorado (MVC)
│   ├── config/ models/ services/ controllers/ routes/ middlewares/ utils/
│   └── .env.example, requirements.txt
│
└── reports/
    ├── audit-project-1.md             23 findings
    ├── audit-project-2.md             17 findings
    └── audit-project-3.md             21 findings
```
