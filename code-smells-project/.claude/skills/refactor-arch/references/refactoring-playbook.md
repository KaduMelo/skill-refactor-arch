# Reference — Refactoring Playbook (Phase 3)

28 transformation patterns, each keyed to the catalog ID it resolves. Examples alternate
Python/Flask and Node/Express — the *shape* of the transformation is the point, not the syntax.

**Order of application:** P2 → P1 → P3/P9 → P8 → P11/P10 → P19/P15 → the rest. Extract config
first (everything else imports it), then make persistence safe, then split layers, then
polish. Re-run the app after each group.

---

## P1 · Parameterized queries in a repository — resolves AP-01

**Before**
```python
def get_produto_por_id(id):
    cursor.execute("SELECT * FROM produtos WHERE id = " + str(id))
```
**After**
```python
class ProdutoRepository:
    def __init__(self, connection):
        self._conn = connection

    def find_by_id(self, produto_id: int) -> Produto | None:
        row = self._conn.execute(
            "SELECT * FROM produtos WHERE id = ?", (produto_id,)
        ).fetchone()
        return Produto.from_row(row) if row else None
```
Dynamic filters stay parameterized — build the clause list, never the values:
```python
clauses, params = ["1=1"], []
if termo:
    clauses.append("(nome LIKE ? OR descricao LIKE ?)")
    params += [f"%{termo}%", f"%{termo}%"]
if categoria:
    clauses.append("categoria = ?")
    params.append(categoria)
rows = self._conn.execute(f"SELECT * FROM produtos WHERE {' AND '.join(clauses)}", params)
```
Column/table names can never come from user input; validate them against an allowlist.

## P2 · Externalized configuration — resolves AP-02, AP-21

**Before**
```python
app.config["SECRET_KEY"] = "minha-chave-super-secreta-123"
app.config["DEBUG"] = True
```
**After** — `src/config/settings.py`
```python
import os
from dataclasses import dataclass, field

@dataclass(frozen=True)
class Settings:
    secret_key: str = field(default_factory=lambda: os.getenv("SECRET_KEY", "dev-only-insecure"))
    database_path: str = field(default_factory=lambda: os.getenv("DATABASE_PATH", "loja.db"))
    debug: bool = field(default_factory=lambda: os.getenv("DEBUG", "false").lower() == "true")
    env: str = field(default_factory=lambda: os.getenv("APP_ENV", "development"))
    cors_origins: tuple[str, ...] = field(
        default_factory=lambda: tuple(o for o in os.getenv("CORS_ORIGINS", "*").split(",") if o)
    )

    def __post_init__(self):
        if self.env == "production" and self.secret_key == "dev-only-insecure":
            raise RuntimeError("SECRET_KEY must be set in production")

settings = Settings()
```
Ship a `.env.example` listing every key with a placeholder, and add `.env` to `.gitignore`.
Rotate any secret that was committed — removing it from HEAD does not remove it from history.

## P3 · Splitting a God Class — resolves AP-03

**Before** — `AppManager` opens the DB, seeds it, and registers routes.
**After** — one responsibility per module:

| Old responsibility | New home |
|---|---|
| `new sqlite3.Database(...)`, `initDb()` | `infrastructure/database.js` — `connect()`, `migrate()`, `seed()` |
| SQL statements | `models/<entity>Repository.js` |
| Business flow (checkout, reporting) | `services/<flow>Service.js` |
| `req`/`res` handling | `controllers/<entity>Controller.js` |
| `setupRoutes(app)` | `routes/index.js` (declarative) |
| Object graph assembly | `app.js` — `buildApp()` |

Work outside-in: first move SQL to repositories (behavior unchanged), then lift the flow into a
service, then reduce the handler to parse→delegate→respond. Run the app between steps.

## P4 · Removing an arbitrary-execution endpoint — resolves AP-04

**Before**
```python
@app.route("/admin/query", methods=["POST"])
def executar_query():
    cursor.execute(request.get_json().get("sql", ""))
```
**After** — delete the endpoint. There is no safe parameterization of "run this SQL"; an
allowlist of statements is just a worse API for queries you could expose properly.
Destructive maintenance routes (`/admin/reset-db`) become a CLI script guarded by an explicit
environment check:
```python
# scripts/reset_db.py — never routed
if settings.env == "production":
    raise SystemExit("refusing to reset a production database")
```
Because this removes routes, list them under "Endpoints proposed for removal" in the Phase 2
report so the human approves at the gate.

## P5 · Real password hashing — resolves AP-05

**Before**
```python
def set_password(self, pwd):
    self.password = hashlib.md5(pwd.encode()).hexdigest()
```
**After**
```python
from werkzeug.security import generate_password_hash, check_password_hash

def set_password(self, raw: str) -> None:
    self.password_hash = generate_password_hash(raw)   # scrypt + per-user salt

def check_password(self, raw: str) -> bool:
    return check_password_hash(self.password_hash, raw)
```
Node: `bcrypt.hash(raw, 12)` / `bcrypt.compare`. Never write your own KDF.
**Migration**: existing digests cannot be converted. Either keep a `hash_scheme` column and
upgrade each hash on next successful login, or re-seed. Whichever you choose, say so in the
Phase 3 summary — silently invalidating credentials is a behavior change.

## P6 · Serializers that cannot leak credentials — resolves AP-06

**Before**
```python
def to_dict(self):
    return {"id": self.id, "email": self.email, "password": self.password, "role": self.role}
```
**After**
```python
_PUBLIC_FIELDS = ("id", "name", "email", "role", "active", "created_at")

def to_dict(self) -> dict:
    return {f: _serialize(getattr(self, f)) for f in _PUBLIC_FIELDS}
```
Allowlist, never denylist — a new column must not become public by default. Apply the same rule
to health/debug endpoints (never echo `secret_key`, DSNs or `debug`) and to logs (mask card
numbers to the last 4 digits, never log API keys).

## P7 · Auth as middleware — resolves AP-07

**Before** — `app.delete('/api/users/:id', handler)` with no check.
**After**
```js
// middlewares/auth.js
const requireAuth = (req, res, next) => {
  const token = (req.headers.authorization || '').replace('Bearer ', '');
  const claims = verifyToken(token);            // real signature verification
  if (!claims) return next(new AuthenticationError());
  req.user = claims;
  next();
};
const requireRole = (...roles) => (req, res, next) =>
  roles.includes(req.user?.role) ? next() : next(new AuthorizationError());

// routes/index.js
router.delete('/users/:id', requireAuth, requireRole('admin'), userController.remove);
```
If the legacy app has no token infrastructure, introducing full auth may exceed the refactor's
scope — then implement the middleware, apply it to privileged routes behind a config flag
defaulting to the legacy behavior, and state clearly in the summary that authentication is
staged. Do not report AP-07 as resolved when it is only scaffolded.

## P8 · Business rule → service — resolves AP-08, AP-16

**Before** (in a route handler)
```python
desconto = 0
if faturamento > 10000: desconto = faturamento * 0.1
elif faturamento > 5000: desconto = faturamento * 0.05
elif faturamento > 1000: desconto = faturamento * 0.02
```
**After**
```python
# services/relatorio_service.py
FAIXAS_DESCONTO = ((10_000, 0.10), (5_000, 0.05), (1_000, 0.02))

class RelatorioService:
    def __init__(self, pedido_repository):
        self._pedidos = pedido_repository

    def desconto_para(self, faturamento: float) -> float:
        for minimo, taxa in self.FAIXAS_DESCONTO:
            if faturamento > minimo:
                return round(faturamento * taxa, 2)
        return 0.0
```
The controller becomes `return jsonify(service.relatorio_vendas())`. When the same rule was
duplicated across files (AP-16), every copy now calls this one method — delete the copies.

## P9 · Data access out of the presentation layer — resolves AP-09

**Before** (`routes/task_routes.py`)
```python
@task_bp.route('/tasks/stats')
def task_stats():
    total = Task.query.count()
    all_tasks = Task.query.all()
    for t in all_tasks: ...
```
**After**
```python
# models/task_repository.py
class TaskRepository:
    def __init__(self, session):
        self._session = session
    def count_by_status(self) -> dict[str, int]:
        rows = self._session.execute(
            db.select(Task.status, func.count()).group_by(Task.status)
        ).all()
        return {status: n for status, n in rows}

# views/task_routes.py
task_bp.add_url_rule("/tasks/stats", view_func=task_controller.stats, methods=["GET"])
```
The route names a controller method; the controller calls the service; the service calls the
repository. Grep the finished route files for `execute|query|session` — a hit means the move is
incomplete.

## P10 · Global state → injected instance — resolves AP-10

**Before**
```python
db_connection = None
def get_db():
    global db_connection
    if db_connection is None:
        db_connection = sqlite3.connect(db_path, check_same_thread=False)
    return db_connection
```
**After**
```python
# infrastructure/database.py
class Database:
    def __init__(self, path: str):
        self._path = path
    @contextmanager
    def connection(self):
        conn = sqlite3.connect(self._path)
        conn.row_factory = sqlite3.Row
        try:
            yield conn
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()
```
One instance is created at the composition root and passed to repositories. Same treatment for
`globalCache`/`totalRevenue`: they become instance state of an injected cache/service object, so
two requests can no longer corrupt each other.

## P11 · Dependency injection at a composition root — resolves AP-11

**Before** — `class AppManager { constructor() { this.db = new sqlite3.Database(':memory:'); } }`
**After**
```js
// app.js
function buildApp({ database = createDatabase(config.databaseUrl) } = {}) {
  const app = express();
  app.use(express.json());

  const users     = new UserRepository(database);
  const courses   = new CourseRepository(database);
  const checkout  = new CheckoutService({ users, courses, payments: new PaymentGateway(config) });
  const controller = new CheckoutController(checkout);

  app.use('/api', buildRoutes({ checkout: controller }));
  app.use(errorHandler);
  return app;
}
module.exports = { buildApp };
```
`server.js` does `buildApp().listen(config.port)` and nothing else. Tests call `buildApp({
database: inMemoryDatabase() })`. No `new` outside this function.

## P12 · Callback pyramid → async/await — resolves AP-12

**Before** — nested `db.get`/`db.run` callbacks with a manual `pending--` counter.
**After**
```js
// infrastructure/database.js — promisify once
const run = (sql, params = []) => new Promise((resolve, reject) =>
  db.run(sql, params, function (err) { err ? reject(err) : resolve({ lastID: this.lastID }); }));
const all = (sql, params = []) => new Promise((resolve, reject) =>
  db.all(sql, params, (err, rows) => (err ? reject(err) : resolve(rows))));

// services/reportService.js — the counter disappears
async function financialReport() {
  const courses = await courseRepo.findAll();
  return Promise.all(courses.map(async (course) => {
    const enrollments = await enrollmentRepo.findByCourse(course.id);
    return { course: course.title, ...aggregate(enrollments) };
  }));
}
```
`Promise.all` replaces hand-rolled counters and fixes the empty-collection and error branches
the counter silently skipped. Controllers become `async` and must forward rejections to the
error middleware (`next(err)`, or an `asyncHandler` wrapper in Express 4).

## P13 · Explicit transaction boundary — resolves AP-13

**Before** — insert order, insert items, decrement stock, then a single `commit()` at the end
with no rollback on the error paths.
**After**
```python
def criar_pedido(self, usuario_id: int, itens: list[ItemPedido]) -> Pedido:
    with self._db.connection() as conn:          # commits on success, rolls back on exception
        for item in itens:
            produto = self._produtos.find_by_id(conn, item.produto_id)
            if produto is None:
                raise NotFoundError(f"produto {item.produto_id}")
            if produto.estoque < item.quantidade:
                raise BusinessRuleError(f"estoque insuficiente para {produto.nome}")
        pedido_id = self._pedidos.insert(conn, usuario_id, total)
        self._pedidos.insert_itens(conn, pedido_id, itens)
        self._produtos.decrement_stock(conn, itens)
        return Pedido(id=pedido_id, total=total, ...)
```
All writes of one business operation share one connection/transaction. Validation happens
*before* the first write. Node: `BEGIN` / `COMMIT` / `ROLLBACK` around the awaited sequence.

## P14 · Referential integrity — resolves AP-14

**Before**
```js
this.db.run("DELETE FROM users WHERE id = ?", [id], () =>
  res.send("Usuário deletado, mas as matrículas e pagamentos ficaram sujos no banco."));
```
**After** — declare the relationship in the schema *and* delete inside a transaction:
```sql
CREATE TABLE enrollments (
  id INTEGER PRIMARY KEY,
  user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  course_id INTEGER NOT NULL REFERENCES courses(id)
);
```
```js
async remove(userId) {
  await this.db.transaction(async (tx) => {
    await tx.run('PRAGMA foreign_keys = ON');
    await tx.run('DELETE FROM users WHERE id = ?', [userId]);
  });
}
```
SQLite needs `PRAGMA foreign_keys = ON` per connection. Where a soft delete is more appropriate
(audit/financial data), set `deleted_at` and filter it in the repository instead.

## P15 · Domain errors instead of swallowed exceptions — resolves AP-15

**Before**
```python
try:
    ...
except:
    return jsonify({'error': 'Erro interno'}), 500
```
**After**
```python
# errors.py
class AppError(Exception):
    status = 500
    message = "Erro interno"
class NotFoundError(AppError):    status, message = 404, "Recurso não encontrado"
class ValidationError(AppError):  status = 400
class BusinessRuleError(AppError): status = 422
```
Services raise these; controllers do not catch; the error middleware (P19) translates. A bare
`except:` also swallows `KeyboardInterrupt` and `SystemExit` — if you must catch broadly, catch
`Exception`, log with `exc_info=True`, and re-raise as an `AppError`.

## P16 · One source of truth for a rule — resolves AP-16, AP-25

**Before** — the overdue rule pasted in four files, each 8 lines of nested `if`.
**After** — one method on the entity, called everywhere:
```python
class Task(db.Model):
    TERMINAL_STATUSES = frozenset({"done", "cancelled"})

    def is_overdue(self, now: datetime | None = None) -> bool:
        if self.due_date is None or self.status in self.TERMINAL_STATUSES:
            return False
        return self.due_date < (now or datetime.now(timezone.utc))
```
Then grep for the old shape and delete every copy. A rule that still exists in two places has
not been refactored.

## P17 · Killing N+1 — resolves AP-17, AP-24

**Before**
```python
for row in pedidos:
    itens = cursor.execute("SELECT * FROM itens_pedido WHERE pedido_id = " + str(row["id"]))
    for item in itens:
        prod = cursor.execute("SELECT nome FROM produtos WHERE id = " + str(item["produto_id"]))
```
**After** — one join, then group in memory:
```python
rows = conn.execute("""
    SELECT p.id AS pedido_id, p.usuario_id, p.status, p.total, p.criado_em,
           i.produto_id, i.quantidade, i.preco_unitario, pr.nome AS produto_nome
    FROM pedidos p
    LEFT JOIN itens_pedido i ON i.pedido_id = p.id
    LEFT JOIN produtos pr    ON pr.id = i.produto_id
    ORDER BY p.id
""").fetchall()
```
ORM equivalent: `db.select(Task).options(selectinload(Task.user), selectinload(Task.category))`.
Aggregates belong in SQL, not in a Python loop:
```python
self._session.execute(db.select(Task.status, func.count()).group_by(Task.status))
```
Three `2N+1` listings collapsing into three single queries is the typical result.

## P18 · Declarative validation — resolves AP-18

**Before** — 20 lines of `if "nome" not in dados: return …` repeated in create *and* update.
**After**
```python
# views/schemas.py
from marshmallow import Schema, fields, validate

class ProdutoSchema(Schema):
    nome      = fields.Str(required=True, validate=validate.Length(min=2, max=200))
    descricao = fields.Str(load_default="")
    preco     = fields.Float(required=True, validate=validate.Range(min=0))
    estoque   = fields.Int(required=True, validate=validate.Range(min=0))
    categoria = fields.Str(load_default="geral", validate=validate.OneOf(CATEGORIAS_VALIDAS))
```
```python
# middlewares/validation.py
def validated(schema):
    def decorator(fn):
        @wraps(fn)
        def wrapper(*args, **kwargs):
            try:
                payload = schema.load(request.get_json(silent=True) or {})
            except MarshmallowValidationError as exc:
                raise ValidationError(str(exc.messages))
            return fn(*args, payload=payload, **kwargs)
        return wrapper
    return decorator
```
Without a schema library, a plain validator function per resource in the controller layer is
fine — the requirement is *one declaration per resource*, not one library. Partial updates reuse
the same schema with `partial=True`.

## P19 · Centralized error handling — resolves AP-19, AP-22

**Flask**
```python
# middlewares/error_handler.py
def register_error_handlers(app, logger):
    @app.errorhandler(AppError)
    def handle_app_error(exc):
        return jsonify({"erro": exc.message, "sucesso": False}), exc.status

    @app.errorhandler(Exception)
    def handle_unexpected(exc):
        logger.exception("unhandled error")
        return jsonify({"erro": "Erro interno do servidor", "sucesso": False}), 500
```
**Express** (must be registered last, and must take four arguments)
```js
const errorHandler = (err, req, res, _next) => {
  if (err instanceof AppError) return res.status(err.status).json({ error: err.message });
  logger.error({ err }, 'unhandled error');
  res.status(500).json({ error: 'Erro interno do servidor' });
};
```
Add a 404 handler for unmatched routes. Delete every per-route `try/except → 500` afterwards —
leaving them means the handler never runs.

## P20 · Structured logging — resolves AP-20

**Before** `print("Produto criado com ID: " + str(id))`
**After**
```python
# infrastructure/logging.py
import logging
def configure_logging(level: str = "INFO"):
    logging.basicConfig(level=level, format='%(asctime)s %(levelname)s %(name)s %(message)s')
    return logging.getLogger("app")

# usage
logger.info("produto criado", extra={"produto_id": produto.id})
```
Node: `pino`/`winston` injected like any other dependency. Levels: `debug` for flow, `info` for
business events, `warning` for handled anomalies, `error` for failures. Never log passwords,
tokens, card numbers or full request bodies.

## P21 · Safe defaults — resolves AP-21

**Before** `app.run(host="0.0.0.0", port=5000, debug=True)` + bare `CORS(app)`
**After**
```python
CORS(app, origins=list(settings.cors_origins), supports_credentials=False)
...
# run.py
app.run(host=settings.host, port=settings.port, debug=settings.debug)   # debug from env, default False
```
Debug defaults to `False`; `0.0.0.0` stays only if it is deliberate (containers) and comes from
config. In production, serve behind a real WSGI/Node process manager rather than the dev server
— note that in the summary rather than silently changing the run command.

## P22 · Consistent response envelope — resolves AP-22

Pick the envelope the majority of endpoints already use and apply it everywhere *without
changing existing shapes clients depend on*:
```python
# views/responses.py
def ok(dados=None, mensagem=None, status=200):
    body = {"sucesso": True}
    if dados is not None:    body["dados"] = dados
    if mensagem is not None: body["mensagem"] = mensagem
    return jsonify(body), status
```
Where the legacy contract is inconsistent (one route returning a bare array, another an
envelope), **keep the legacy shape** and record the inconsistency in the report. Normalizing an
API contract is a breaking change and needs a version bump, not a refactor commit.

## P23 · Pagination — resolves AP-23

```python
@dataclass(frozen=True)
class Page:
    items: list; total: int; limit: int; offset: int

def list_produtos(self, limit: int = 50, offset: int = 0) -> Page:
    limit = max(1, min(limit, 200))       # clamp — never trust the client
    rows = self._conn.execute(
        "SELECT * FROM produtos LIMIT ? OFFSET ?", (limit, offset)).fetchall()
    total = self._conn.execute("SELECT COUNT(*) FROM produtos").fetchone()[0]
    return Page([Produto.from_row(r) for r in rows], total, limit, offset)
```
If the legacy endpoint returns a bare array, add `?limit=&offset=` with a default that
preserves current behavior for existing data volumes, and document the new parameters.

## P24 · Named constants — resolves AP-25

**Before** `if faturamento > 10000: desconto = faturamento * 0.1`
**After**
```python
# domain/constants.py
FAIXAS_DESCONTO: tuple[tuple[int, float], ...] = ((10_000, 0.10), (5_000, 0.05), (1_000, 0.02))
STATUS_PEDIDO = ("pendente", "aprovado", "enviado", "entregue", "cancelado")
CATEGORIAS_VALIDAS = ("informatica", "moveis", "vestuario", "geral", "eletronicos", "livros")
```
Constants live next to the rule that uses them (in the service or the entity), not in a shared
`utils` grab-bag. Enums are better than string tuples when the language has them.

## P25 · Dead code removal — resolves AP-26

**Before** `import os, sys, json, datetime` with only `datetime` used; `totalRevenue` exported
and never read; `generate_id()` never called.
**After** Delete them. Verify before deleting: `grep -rn "generate_id" --include='*.py' .`
returns only the definition. Also drop manifest dependencies that nothing imports. Deleted code
is recoverable from git; commented-out code is not documentation.

## P26 · Meaningful names — resolves AP-27

| Before | After | Why |
|---|---|---|
| `u, e, p, cid, cc` | `nome, email, senha, curso_id, cartao` | single letters carry no domain meaning |
| `req.body.usr / eml / pwd / c_id` | keep the wire contract, map once at the boundary | renaming payload keys breaks clients |
| `AppManager` | `CheckoutService`, `CourseRepository` | a name that describes the responsibility |
| `models.py` holding controllers | `models/`, `controllers/` | names must not lie about content |

Rename in the code; do **not** rename request/response keys — map them once in the controller:
```js
const { usr: nome, eml: email, pwd: senha, c_id: cursoId, card: cartao } = req.body;
```

## P27 · Simplified conditionals — resolves AP-28

```python
# before                                  # after
if self.role == 'admin':                  return self.role == 'admin'
    return True
else:
    return False

if due: 
    if due < now:                         return due is not None and due < now and \
        if status != 'done':                     status not in TERMINAL_STATUSES
            overdue = True

if type(tags) == list:                    tags_str = ",".join(tags) if isinstance(tags, list) else tags
count = count + 1                         count += 1
if len(itens) == 0:                       if not itens:
```
Guard clauses over nesting: validate and `return`/`raise` early, keep the happy path unindented.

## P28 · Deprecated API migration — resolves AP-29

Replace each occurrence found in the Phase 2 sweep, then re-grep to confirm zero hits.

```python
# Python
datetime.utcnow()                    → datetime.now(timezone.utc)
hashlib.md5(pwd.encode()).hexdigest()→ generate_password_hash(pwd)
Task.query.get(task_id)              → db.session.get(Task, task_id)
Task.query.filter_by(x=1).all()      → db.session.scalars(db.select(Task).filter_by(x=1)).all()
@app.before_first_request            → with app.app_context(): ...   (removed in Flask 2.3)
```
```js
// Node
new Buffer(str)          → Buffer.from(str)
url.parse(u)             → new URL(u)
crypto.createCipher(...) → crypto.createCipheriv(...)
res.send(400, 'Bad')     → res.status(400).send('Bad')
bodyParser.json()        → express.json()
```
**Timezone caution:** switching `datetime.utcnow()` (naive) to `datetime.now(timezone.utc)`
(aware) breaks comparisons against naive values already stored in the database. Either make both
sides aware, or compare with an explicitly naive UTC value, and verify with a real request that
date-dependent fields (`overdue`, `days_overdue`) still compute correctly.

---

## Validation checklist for Phase 3

Run these after the transformation, and fix — do not merely report — what fails.

```bash
# 1. dependencies resolve
pip install -r requirements.txt      # or: npm ci

# 2. the app boots (no traceback, process stays up)
python run.py &                      # or: node server.js &

# 3. every endpoint from the Phase 1 route table answers as before
curl -s -o /dev/null -w '%{http_code} %{url_effective}\n' http://localhost:PORT/<each route>

# 4. the findings are actually gone
grep -rn "execute(.*+\|SECRET_KEY *= *['\"]\|md5(\|utcnow()\|print(\|console\.log(" src/
grep -rln "cursor\.\|db\.session\|\.query\." src/views/ src/routes/     # must be empty

# 5. superseded files are deleted
ls models.py controllers.py database.py 2>/dev/null    # must be empty for a monolith refactor
```
A refactor is complete when the same requests produce the same responses and the anti-patterns
no longer appear in a re-scan.
