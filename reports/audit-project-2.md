```
================================
PHASE 1: PROJECT ANALYSIS
================================
Language:      JavaScript (Node.js v22, CommonJS)
Framework:     Express ^4.18.2
Dependencies:  sqlite3 ^5.1.6 (driver callback-based)
Domain:        LMS / plataforma de cursos com checkout (users, courses, enrollments,
               payments, audit_logs) — matrícula com cobrança em cartão e relatório
               financeiro administrativo
Architecture:  God Class — `AppManager` abre o banco, cria o schema, semeia dados,
               registra as rotas e implementa as regras de checkout e relatório
Source files:  3 files analyzed (~180 lines)
DB tables:     users, courses, enrollments, payments, audit_logs (SQLite :memory:)
Entry point:   src/app.js
Endpoints:     3 routes
================================
```

================================
ARCHITECTURE AUDIT REPORT
================================
Project: ecommerce-api-legacy
Stack:   JavaScript (Node.js 22) + Express ^4.18.2
Files:   3 analyzed | ~180 lines of code
Date:    2026-08-03

## Summary

| Severity | Count |
|---|---|
| CRITICAL | 4 |
| HIGH     | 6 |
| MEDIUM   | 4 |
| LOW      | 3 |
| **Total**| **17** |

Poucas linhas, densidade altíssima de problemas. Toda a aplicação vive em uma classe
`AppManager` que acumula infraestrutura, roteamento e regra de negócio — o caso de escola de God
Class descrito na definição de CRITICAL do desafio. O fluxo de checkout está escrito como uma
pirâmide de callbacks de cinco níveis, sem transação: entre matricular o aluno, registrar o
pagamento e gravar o log de auditoria não há nenhuma garantia de atomicidade, e as escritas
seguem mesmo quando o passo anterior falha silenciosamente. As credenciais de produção — senha
do banco, chave `pk_live_` do gateway de pagamento — estão literais em `utils.js`, e o número do
cartão é impresso no log junto com essa chave. A Fase 3 precisa dissolver o `AppManager` em
camadas, promisificar o driver para eliminar os callbacks aninhados e envolver o checkout em uma
transação real.

## Findings

### F01 · [CRITICAL] Hardcoded production credentials `AP-02`

- **File:** `src/utils.js:1-7`
- **Occurrences:** `src/utils.js:3` (senha do banco), `src/utils.js:4` (chave live do gateway
  de pagamento), `src/utils.js:5` (usuário SMTP), `src/AppManager.js:18` (senha `'123'` no seed)

**Description:** O objeto `config` carrega, em texto puro no código-fonte, a senha do usuário
master do banco e uma chave de API de produção do gateway de pagamento (prefixo `pk_live_`,
indicando ambiente real, não sandbox).

**Evidence:**
```js
const config = {
    dbUser: "admin_master",
    dbPass: "senha_super_secreta_prod_123", 
    paymentGatewayKey: "pk_live_1234567890abcdef",
```

**Impact:** Qualquer pessoa com acesso ao repositório — incluindo o histórico do Git, forks e
clones de CI — possui a credencial de produção do gateway de pagamento e pode emitir cobranças
em nome da empresa. Rotacionar exige mudança de código e deploy. Como a chave também é impressa
no log (F03), ela vaza uma segunda vez para qualquer sistema de agregação de logs.

**Recommendation:** `src/config/index.js` lendo de `process.env` com validação de presença no
boot em produção, `.env.example` versionado e `.env` no `.gitignore` — playbook P2. **Todas as
credenciais acima devem ser tratadas como comprometidas e rotacionadas imediatamente**, o que é
uma ação de operação, não de código.

### F02 · [CRITICAL] God Class — `AppManager` acumula infraestrutura, rotas e negócio `AP-03`

- **File:** `src/AppManager.js:1-141`
- **Occurrences:** `src/AppManager.js:4-8` (abre o banco no construtor), `src/AppManager.js:10-23`
  (DDL + seed), `src/AppManager.js:25-137` (registra rotas), `src/AppManager.js:43-64`
  (regra de pagamento e matrícula), `src/AppManager.js:80-129` (agregação do relatório)

**Description:** Uma única classe é responsável por conexão, criação de schema, carga de dados,
roteamento HTTP, regra de cobrança, matrícula, auditoria e agregação de relatório. O nome
`AppManager` descreve a ausência de responsabilidade definida, e `setupRoutes(app)` recebe o
`app` do Express para registrar handlers inline de até 50 linhas.

**Evidence:**
```js
class AppManager {
    constructor() { this.db = new sqlite3.Database(':memory:'); }
    initDb() { this.db.serialize(() => { this.db.run("CREATE TABLE users ..."); }); }
    setupRoutes(app) { app.post('/api/checkout', (req, res) => { /* 50 linhas */ }); }
}
```

**Impact:** Nada é testável isoladamente: exercitar a regra de "cartão começando com 4 é
aprovado" exige subir Express e SQLite. Trocar o banco, o gateway ou a política de cobrança
significa editar a mesma classe que serve HTTP. É a violação completa de separação de
responsabilidades — banco, lógica e roteamento no mesmo arquivo.

**Recommendation:** Dissolver em `infrastructure/database.js` (conexão, migração, seed),
`models/*Repository.js` (SQL), `services/checkoutService.js` e `services/reportService.js`
(regras), `controllers/*` (HTTP) e `routes/index.js` (declarativo), montados em
`app.js::buildApp()` — playbook P3.

### F03 · [CRITICAL] Card number and payment key written to the log `AP-06`

- **File:** `src/AppManager.js:45`

**Description:** O handler de checkout imprime o número completo do cartão recebido na
requisição junto com a chave de produção do gateway de pagamento.

**Evidence:**
```js
console.log(`Processando cartão ${cc} na chave ${config.paymentGatewayKey}`);
```

**Impact:** Dados de cartão em log são violação direta de PCI-DSS (requisito 3.4) e de LGPD.
Logs são copiados para agregadores, backups e ferramentas de observabilidade com controle de
acesso muito mais frouxo que o do banco — o PAN vaza para toda essa cadeia, junto com a chave
que permite usá-lo. Um incidente aqui é notificável a titulares e a autoridade.

**Recommendation:** Nunca logar PAN nem chaves; se um identificador for necessário, registrar
apenas os 4 últimos dígitos e um id de transação. Logger estruturado com redação de campos
sensíveis — playbook P6 + P20.

### F04 · [CRITICAL] Broken password hashing `AP-05`

- **File:** `src/utils.js:17-23`
- **Occurrences:** `src/utils.js:17-23` (definição), `src/AppManager.js:68` (uso no cadastro),
  `src/AppManager.js:18` (seed com senha em texto puro)

**Description:** `badCrypto` não é uma função de hash: concatena 10.000 vezes os dois primeiros
caracteres do base64 da senha e devolve os 10 primeiros caracteres do resultado. Base64 é
codificação reversível, não hash — e o laço de 10.000 iterações não adiciona entropia alguma,
apenas repete os mesmos 2 caracteres.

**Evidence:**
```js
function badCrypto(pwd) {
    let hash = "";
    for(let i = 0; i < 10000; i++) {
        hash += Buffer.from(pwd).toString('base64').substring(0, 2);
    }
    return hash.substring(0, 10);
}
```

**Impact:** O resultado depende apenas dos ~2 primeiros caracteres da senha: `"senhaforte"` e
`"senhaX"` produzem o mesmo "hash" (`c2VuaGE...` → `"c2c2c2c2c2"`). Isso significa colisão
massiva — qualquer senha começando com os mesmos caracteres autentica em qualquer conta — e
reversão trivial por base64-decode. Além disso não há salt. É pior que armazenar texto puro,
porque cria uma falsa sensação de proteção.

**Recommendation:** `bcrypt.hash(senha, 12)` / `bcrypt.compare` num `PasswordHasher` injetado —
playbook P5. Os hashes existentes não são convertíveis; como o banco é `:memory:` e recriado a
cada boot, basta atualizar o seed.

### F05 · [HIGH] Callback hell com contador manual de conclusão `AP-12`

- **File:** `src/AppManager.js:80-129`
- **Occurrences:** `src/AppManager.js:80-129` (relatório financeiro, 5 níveis de aninhamento e
  dois contadores manuais), `src/AppManager.js:28-78` (checkout, 5 níveis)

**Description:** O relatório financeiro percorre cursos, matrículas, usuários e pagamentos com
callbacks aninhados e controla a conclusão com os contadores `coursesPending` e `enrPending`,
decrementados dentro do callback mais interno. O checkout usa a mesma estrutura, com
`const self = this` (`src/AppManager.js:26`) para escapar do escopo.

**Evidence:**
```js
enrollments.forEach(enr => {
    this.db.get("SELECT name, email FROM users WHERE id = ?", [enr.user_id], (err, user) => {
        this.db.get("SELECT amount, status FROM payments WHERE enrollment_id = ?", [enr.id], (err, payment) => {
            enrPending--;
            if (enrPending === 0) { report.push(courseData); coursesPending--;
                if (coursesPending === 0) res.json(report); }
```

**Impact:** Os `err` das linhas 104 e 106 são recebidos e ignorados: uma falha de leitura produz
um relatório silenciosamente incompleto, com status 200. Se `this.db.all` da linha 92 falhar,
`enrollments` é `undefined` e `enrollments.length` lança um `TypeError` dentro de um callback —
sem handler, isso derruba o processo Node inteiro. E como `coursesPending` só é decrementado nos
caminhos de sucesso, qualquer erro faz a requisição pendurar até o timeout do cliente, sem
resposta.

**Recommendation:** Promisificar o driver uma única vez em `infrastructure/database.js` e
reescrever com `async/await` + `Promise.all`, que elimina os contadores e trata os casos de
coleção vazia e de erro — playbook P12.

### F06 · [HIGH] Missing transaction boundary no checkout `AP-13`

- **File:** `src/AppManager.js:50-62`

**Description:** O checkout executa três escritas dependentes — `INSERT INTO enrollments`,
`INSERT INTO payments`, `INSERT INTO audit_logs` — cada uma no callback da anterior, sem
`BEGIN`/`COMMIT`/`ROLLBACK` em volta e sem compensação nos caminhos de erro.

**Evidence:**
```js
this.db.run("INSERT INTO enrollments (user_id, course_id) VALUES (?, ?)", [userId, cid], function(err) {
    if (err) return res.status(500).send("Erro Matrícula");
    let enrId = this.lastID;
    self.db.run("INSERT INTO payments (enrollment_id, amount, status) VALUES (?, ?, ?)", [enrId, course.price, status], function(err) {
        if (err) return res.status(500).send("Erro Pagamento");
```

**Impact:** Se o `INSERT` de `payments` falhar, a matrícula já gravada permanece: o aluno fica
com acesso ao curso sem pagamento registrado, e o relatório financeiro (`students` com
`paid: 0`) passa a divergir da realidade permanentemente. O inverso — cobrança processada e
matrícula perdida — também é possível, já que o "pagamento" acontece antes de qualquer escrita.
Não existe caminho de reversão.

**Recommendation:** Envolver a operação inteira em uma transação (`BEGIN` … `COMMIT` / `ROLLBACK`
em `catch`) dentro de um `CheckoutService`, com a chamada ao gateway isolada e idempotente —
playbook P13.

### F07 · [HIGH] Business logic dentro do route handler `AP-08`

- **File:** `src/AppManager.js:43-64`
- **Occurrences:** `src/AppManager.js:43-64` (regra de aprovação de pagamento, criação implícita
  de usuário, matrícula e auditoria), `src/AppManager.js:80-129` (agregação de receita)

**Description:** Toda a regra de negócio está dentro dos callbacks do handler HTTP: decisão de
aprovação do pagamento, criação de usuário quando o e-mail não existe, matrícula, registro do
pagamento, auditoria e cache. O handler de checkout tem 50 linhas e o de relatório, 49.

**Evidence:**
```js
console.log(`Processando cartão ${cc} na chave ${config.paymentGatewayKey}`);
let status = cc.startsWith("4") ? "PAID" : "DENIED";
if (status === "DENIED") return res.status(400).send("Pagamento recusado");
```

**Impact:** A "integração com o gateway" é um `startsWith("4")` embutido no handler — nenhuma
chamada externa acontece, e a regra não pode ser substituída por um gateway real sem reescrever
o handler. Nada disso é testável sem HTTP, e reaproveitar o checkout em um worker ou numa
importação em lote exigiria duplicar as 50 linhas.

**Recommendation:** `CheckoutService.execute({ nome, email, senha, cursoId, cartao })` recebendo
um `PaymentGateway` por injeção, sem conhecer `req`/`res` — playbook P8 + P11.

### F08 · [HIGH] Mutable global state `AP-10`

- **File:** `src/utils.js:9-10`
- **Occurrences:** `src/utils.js:9` (`globalCache`), `src/utils.js:10` (`totalRevenue`),
  `src/utils.js:14` (mutação a partir do handler), `src/AppManager.js:59` (chamada)

**Description:** O módulo `utils` exporta um cache e um acumulador de receita mutáveis no escopo
do módulo, alterados a partir dos handlers de requisição.

**Evidence:**
```js
let globalCache = {};
let totalRevenue = 0;

function logAndCache(key, data) {
    globalCache[key] = data;
}
```

**Impact:** O cache cresce sem limite e sem expiração — uma chave por usuário que faz checkout,
mantida para sempre, o que é um vazamento de memória no processo. Como o estado é do módulo, ele
é compartilhado por todas as requisições e persiste entre testes. `totalRevenue` é exportado por
valor (`module.exports` captura o número, não a variável), então qualquer consumidor sempre lê
`0`: o estado global aqui nem sequer funciona.

**Recommendation:** Transformar em estado de instância de um serviço de cache injetado, com
limite de tamanho e TTL; remover `totalRevenue`, que é código morto (F15) — playbook P10.

### F09 · [HIGH] Missing authentication on all routes `AP-07`

- **File:** `src/AppManager.js:80`
- **Occurrences:** `src/AppManager.js:80` (`GET /api/admin/financial-report`),
  `src/AppManager.js:131` (`DELETE /api/users/:id`)

**Description:** O relatório financeiro administrativo e a exclusão de usuários não têm
verificação de identidade ou de papel. Não existe middleware de autenticação no projeto, nem
sequer um endpoint de login.

**Evidence:**
```js
app.get('/api/admin/financial-report', (req, res) => {
app.delete('/api/users/:id', (req, res) => {
```

**Impact:** Qualquer chamador anônimo lê o faturamento por curso e a lista nominal de alunos
pagantes com os valores pagos — dado comercial e pessoal — e apaga qualquer usuário por id.
A rota está sob o prefixo `/api/admin`, o que sugere uma intenção de restrição que nunca foi
implementada.

**Recommendation:** Middleware `requireAuth` + `requireRole('admin')` aplicado no roteador —
playbook P7. Como o projeto não tem infraestrutura de token, a Fase 3 entrega o middleware
funcional com verificação de token configurável, mantido desativado por flag para não quebrar o
contrato atual; o achado fica **parcialmente resolvido** até a decisão sobre emissão de tokens.

### F10 · [HIGH] Orphaned records — exclusão sem integridade referencial `AP-14`

- **File:** `src/AppManager.js:131-137`
- **Occurrences:** `src/AppManager.js:131-137` (delete sem cascata),
  `src/AppManager.js:12-16` (schema sem `REFERENCES` em nenhuma FK)

**Description:** `DELETE /api/users/:id` apaga a linha de `users` e nada mais. O schema declara
`user_id`, `course_id` e `enrollment_id` como `INTEGER` simples, sem constraint de chave
estrangeira. O próprio código admite o problema na mensagem de resposta.

**Evidence:**
```js
this.db.run("DELETE FROM users WHERE id = ?", [id], (err) => {
    res.send("Usuário deletado, mas as matrículas e pagamentos ficaram sujos no banco.");
});
```

**Impact:** Matrículas e pagamentos ficam apontando para um usuário inexistente. O relatório
financeiro (`src/AppManager.js:104`) lê esse usuário, recebe `undefined` e reporta
`student: 'Unknown'` — a receita continua contabilizada, mas sem dono identificável, corrompendo
permanentemente a conciliação financeira. O `err` do delete também é ignorado: a resposta é 200
mesmo em falha.

**Recommendation:** Declarar `REFERENCES ... ON DELETE CASCADE` no schema, ligar
`PRAGMA foreign_keys = ON` por conexão e executar a exclusão em transação; para dados
financeiros, preferir soft delete (`deleted_at`) preservando o histórico — playbook P14.

### F11 · [MEDIUM] No centralized error handling `AP-19`

- **File:** `src/AppManager.js:38`
- **Occurrences:** `src/AppManager.js:38, 41, 51, 55, 70, 84` (`res.status(...).send(...)`
  inline), `src/AppManager.js:57` e `104` e `106` (callbacks que ignoram `err`),
  `src/app.js:1-14` (nenhum `app.use((err, req, res, next) => ...)`)

**Description:** Cada callback trata erro do seu jeito, com mensagens ad-hoc em texto puro, e
não existe middleware de erro registrado em `app.js`. Vários callbacks recebem `err` e não o
consultam.

**Evidence:**
```js
if (err || !course) return res.status(404).send("Curso não encontrado");
...
this.db.run("INSERT INTO audit_logs ...", [...], (err) => {     // err ignorado
    logAndCache(`last_checkout_${userId}`, course.title);
    res.status(200).json({ msg: "Sucesso", enrollment_id: enrId });
```

**Impact:** Um erro de banco na busca do curso vira 404 "Curso não encontrado", mascarando falha
de infraestrutura como erro de dados e mandando o cliente pelo caminho errado. A falha do
`INSERT` de auditoria é engolida e o checkout responde 200. Sem middleware de erro, uma exceção
não capturada em qualquer handler derruba o processo.

**Recommendation:** `errors/AppError.js` + `middlewares/errorHandler.js` registrado por último
em `buildApp()`, com handler de 404, e `next(err)` nos handlers assíncronos — playbook P19.

### F12 · [MEDIUM] Missing input validation `AP-18`

- **File:** `src/AppManager.js:29-35`

**Description:** A única validação do checkout é a presença de quatro campos. Não há verificação
de tipo, formato de e-mail, formato do cartão, nem validação de que `c_id` é numérico. A senha
(`pwd`) sequer é exigida — há um default `"123456"` na linha 68.

**Evidence:**
```js
let u = req.body.usr;
let e = req.body.eml;
let cc = req.body.card;
if (!u || !e || !cid || !cc) return res.status(400).send("Bad Request");
```

**Impact:** `card` como número em vez de string faz `cc.startsWith` lançar `TypeError` dentro de
um callback — sem handler de erro (F11), isso derruba o processo. Um usuário criado sem senha
recebe silenciosamente `"123456"`, gerando conta com credencial previsível. E-mails inválidos
entram no banco sem restrição.

**Recommendation:** Schema de validação por rota aplicado como middleware, com coerção de tipo e
mensagens padronizadas — playbook P18.

### F13 · [MEDIUM] `console.log` como log de operação `AP-20`

- **File:** `src/utils.js:13`
- **Occurrences:** `src/utils.js:13`, `src/AppManager.js:45`, `src/app.js:13`

**Description:** Log via `console.log` com template strings, sem níveis, sem timestamp e sem
possibilidade de redação de campos sensíveis.

**Evidence:**
```js
console.log(`[LOG] Salvando no cache: ${key}`);
```

**Impact:** Impossível filtrar por severidade ou correlacionar requisições em produção. É
também o mecanismo pelo qual o cartão e a chave do gateway vazam (F03) — um logger estruturado
com redação teria evitado o achado CRITICAL.

**Recommendation:** `pino` ou `winston` configurado no composition root e injetado, com
serializers que redigem `card`, `pwd` e chaves — playbook P20.

### F14 · [MEDIUM] Inconsistent response contract `AP-22`

- **File:** `src/AppManager.js:60`
- **Occurrences:** `src/AppManager.js:60` (`{ msg, enrollment_id }`), `src/AppManager.js:135`
  (string pura), `src/AppManager.js:98` (array pelado), `src/AppManager.js:35, 38, 48`
  (strings de erro em texto puro)

**Description:** Os três endpoints devolvem formatos diferentes: um objeto JSON com `msg`, um
array JSON sem envelope e uma string de texto puro. Os erros também são strings, não JSON.

**Evidence:**
```js
res.status(200).json({ msg: "Sucesso", enrollment_id: enrId });   // objeto
res.json(report);                                                  // array
res.send("Usuário deletado, mas ...");                             // texto puro
res.status(400).send("Pagamento recusado");                        // erro em texto puro
```

**Impact:** O cliente precisa de tratamento específico por endpoint e não consegue distinguir
erro de sucesso de forma uniforme — `res.send` de string devolve `Content-Type: text/html`, então
um cliente que faça `response.json()` quebra no caminho de erro.

**Recommendation:** Padronizar erros em JSON via o handler central. **Os corpos de sucesso atuais
devem ser preservados** — normalizá-los é breaking change e exige versionamento; a divergência
fica registrada aqui — playbook P22.

### F15 · [LOW] Dead code e export inútil `AP-26`

- **File:** `src/utils.js:10`
- **Occurrences:** `src/utils.js:10` e `src/utils.js:25` (`totalRevenue` exportado, nunca lido
  nem atualizado), `src/AppManager.js:2` (`totalRevenue` importado e não usado),
  `src/utils.js:25` (`globalCache` exportado e nunca consumido de fora)

**Description:** `totalRevenue` é declarado, exportado, importado — e nunca lido nem escrito por
ninguém. Como números são exportados por valor em CommonJS, mesmo que fosse atualizado o valor
exportado permaneceria `0`.

**Evidence:**
```js
const { config, logAndCache, badCrypto, totalRevenue } = require('./utils');   // AppManager.js:2
```

**Impact:** Sugere ao leitor que existe uma soma de receita mantida em memória, quando o
relatório financeiro recalcula tudo do banco a cada requisição. Induz erro em quem for
manter o código.

**Recommendation:** Remover — playbook P25.

### F16 · [LOW] Poor naming `AP-27`

- **File:** `src/AppManager.js:29-33`
- **Occurrences:** `src/AppManager.js:29-33` (`u`, `e`, `p`, `cid`, `cc`),
  `src/AppManager.js:26` (`self = this`), `src/AppManager.js:89-90` (`c`, `enr`),
  `src/utils.js:17` (`badCrypto` — o nome admite o defeito em vez de corrigi-lo),
  `src/AppManager.js:4` (`AppManager`)

**Description:** Variáveis de domínio nomeadas com uma letra e uma classe cujo nome não descreve
responsabilidade alguma.

**Evidence:**
```js
let u = req.body.usr;
let e = req.body.eml;
let p = req.body.pwd;
let cid = req.body.c_id;
let cc = req.body.card;
```

**Impact:** `e` é especialmente perigoso: é a convenção usual para `error` em JavaScript, e aqui
guarda um e-mail — um leitor apressado inverte o significado. `p` (senha) e `cc` (cartão)
escondem que são dados sensíveis, o que ajuda a explicar como o F03 passou despercebido.

**Recommendation:** Renomear para `nome`, `email`, `senha`, `cursoId`, `cartao` no código,
**mantendo as chaves do payload** (`usr`, `eml`, `pwd`, `c_id`, `card`) e mapeando uma única vez
na fronteira, para não quebrar clientes — playbook P26.

### F17 · [LOW] Magic values inline `AP-25`

- **File:** `src/AppManager.js:46`
- **Occurrences:** `src/AppManager.js:46` (`"4"`, `"PAID"`, `"DENIED"`),
  `src/AppManager.js:108` (`'PAID'` repetido), `src/utils.js:6` (porta 3000),
  `src/utils.js:19` (`10000`), `src/utils.js:22` (`10`), `src/AppManager.js:68` (`"123456"`)

**Description:** Regras e limites expressos como literais soltos, alguns repetidos entre
arquivos.

**Evidence:**
```js
let status = cc.startsWith("4") ? "PAID" : "DENIED";
```

**Impact:** `'PAID'` aparece em dois arquivos; se um for alterado o relatório passa a ignorar
pagamentos válidos silenciosamente. O `"4"` codifica a regra "bandeira Visa aprovada" sem dizer
isso em lugar nenhum.

**Recommendation:** `PAYMENT_STATUS = Object.freeze({ PAID: 'PAID', DENIED: 'DENIED' })` junto à
regra, e porta vinda de config — playbook P24.

## Deprecated API Sweep `AP-29`

Varredura executada contra Node.js v22, Express ^4.18.2 e sqlite3 ^5.1.6.

| API in use | File:line | Status | Modern replacement |
|---|---|---|---|
| `sqlite3.verbose()` + API de callbacks | `src/AppManager.js:1` | Legado — `verbose()` mantém stack traces de debug em produção; o driver de callbacks é o motivo direto do F05 | `node:sqlite` (nativo no Node 22+) ou wrapper promisificado; remover `verbose()` fora de desenvolvimento |
| Express `^4.18.2` | `package.json:10` | Express 5 é a linha atual desde 2024; a 4.x está em manutenção | Migrar para Express 5, ou fixar 4.x conscientemente e acompanhar avisos de segurança |
| Handlers de callback sem `next(err)` | `src/AppManager.js:37, 40, 50, 54, 57, 83, 92, 104, 106` | Padrão superado no Express 4 e incompatível com o tratamento de erro de handlers assíncronos | `async` handlers + `next(err)` e middleware de erro de 4 argumentos |
| `const self = this` | `src/AppManager.js:26` | Padrão pré-ES6 para escapar de escopo de `function` | Arrow functions (que preservam `this`) |

Verificados e **ausentes** neste projeto: `new Buffer()` (o código usa `Buffer.from`,
`src/utils.js:20` — correto), `url.parse`, `util.isArray`, `crypto.createCipher`, `fs.exists`,
`app.del()`, `req.param()`, `res.send(status, body)` no estilo Express 3, `bodyParser` externo
(usa `express.json()`, `src/app.js:6` — correto) e `app.configure()`.

## Refactoring Plan (preview of Phase 3)

Target structure:

```
src/
├── config/index.js                 # env-driven, sem segredo literal
├── infrastructure/
│   ├── database.js                 # conexão promisificada + transaction()
│   ├── migrations.js               # DDL
│   ├── seed.js
│   └── logger.js                   # log estruturado com redação
├── models/
│   ├── userRepository.js
│   ├── courseRepository.js
│   ├── enrollmentRepository.js
│   ├── paymentRepository.js
│   └── auditLogRepository.js
├── services/
│   ├── checkoutService.js          # regra de checkout, em transação
│   ├── reportService.js            # agregação com Promise.all
│   ├── userService.js
│   ├── paymentGateway.js           # integração isolada e substituível
│   ├── passwordHasher.js           # bcrypt
│   └── cacheService.js             # ex-globalCache, com limite
├── controllers/
│   ├── checkoutController.js
│   ├── reportController.js
│   └── userController.js
├── routes/index.js                 # declarativo
├── middlewares/
│   ├── errorHandler.js
│   ├── validate.js
│   ├── auth.js
│   └── requestLogger.js
├── errors/AppError.js
└── app.js                          # buildApp() — composition root
server.js                           # entry point
```

| Step | Action | Resolves |
|---|---|---|
| 1 | `config/index.js` lendo `process.env`; `.env.example`; remover literais | F01 |
| 2 | Promisificar o driver e expor `transaction()`; schema com FKs e `PRAGMA foreign_keys` | F05, F06, F10 |
| 3 | Repositórios por entidade; SQL sai do handler | F02 |
| 4 | `CheckoutService` transacional + `PaymentGateway` injetado + `bcrypt` | F04, F06, F07 |
| 5 | `ReportService` com `async/await` + `Promise.all` (fim dos contadores) | F05, F07 |
| 6 | Controllers finos, rotas declarativas, `buildApp()` como composition root | F02, F08 |
| 7 | `AppError` + `errorHandler` + 404; `next(err)` nos handlers | F11, F14 |
| 8 | Middleware de validação por rota | F12 |
| 9 | Logger estruturado com redação de `card`/chaves; middleware de auth (flag) | F03, F09, F13 |
| 10 | Remover `totalRevenue`, renomear identificadores, extrair constantes | F15, F16, F17 |

**Behavioral contract to preserve:** 3 endpoints —
`POST /api/checkout` (200 `{msg, enrollment_id}` / 400 `"Pagamento recusado"` / 400
`"Bad Request"` / 404 `"Curso não encontrado"`),
`GET /api/admin/financial-report` (200, array `[{course, revenue, students[]}]`),
`DELETE /api/users/:id` (200, texto puro).

**Endpoints proposed for removal:** none.

================================
Total: 17 findings
================================

Phase 2 complete. Proceed with refactoring (Phase 3)? [y/n]
