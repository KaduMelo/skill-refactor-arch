# Reference — Anti-Pattern Catalog (Phase 2)

29 anti-patterns with concrete detection signals and fixed severities. Each entry has a stable
ID used by the report and by `refactoring-playbook.md`.

**Severity scale** (from the challenge brief):

| Level | Meaning |
|---|---|
| **CRITICAL** | Architecture or security failure that breaks correctness, exposes sensitive data (hardcoded credentials, SQL injection) or completely destroys separation of concerns (a God Class holding DB + business rules + routing). |
| **HIGH** | Strong MVC/SOLID violation that badly hurts maintainability and testability (heavy business logic trapped in controllers, tight coupling without DI, mutable global state). |
| **MEDIUM** | Standardization, duplication or moderate performance problems (N+1 queries, misused middleware, missing route validation). |
| **LOW** | Readability, naming, magic numbers. |

**Rules for use**
- A finding needs a real `file:line`. No line, no finding.
- One finding per distinct problem; list repeat occurrences inside that single finding.
- When two IDs both fit, report the more specific one (raw SQL string concatenation is AP-01,
  not "generic bad code"). Report both only if they need different fixes.
- Severity is fixed by this catalog. Do not downgrade a CRITICAL because "it's just a demo".
- Language-agnostic by design: signals are described as *shapes* with per-stack examples.

---

## CRITICAL

### AP-01 — SQL Injection via string-built queries
**Signals**
- String concatenation or interpolation of a variable into SQL: `"... WHERE id = " + str(id)`,
  f-strings/template literals inside `execute(`, `.query(`, `.run(`, `.all(`.
- A query assembled incrementally from request input (`query += " AND categoria = '" + cat + "'"`).
- `LIKE '%" + termo + "%'`.
- ORM escape hatches fed with raw input: `text(f"...")`, `sequelize.query(\`...\`)`, `.raw(`.

**Not a hit**: parameterized calls — `execute(sql, (a, b))`, `db.run(sql, [a, b])`,
`WHERE id = ?` / `= %s` / `= :id`.

**Impact** Any client can read, alter or drop the whole database; auth queries built this way
are bypassable with `' OR '1'='1`.
**Fix** AP-01 → playbook P1.

### AP-02 — Hardcoded credentials & secrets
**Signals** Literal assignment of `SECRET_KEY`, `password`, `pass`, `pwd`, `token`, `api_key`,
`*_KEY`, `dbPass`, connection DSNs with inline user:pass, SMTP passwords, payment-gateway keys
(`pk_live_…`, `sk_…`), seeded plaintext admin passwords in code.
**Impact** Secrets leak with the repository; rotation requires a code change and redeploy.
**Fix** AP-02 → playbook P2.

### AP-03 — God Class / God Module
**Signals** One file or class that owns three or more of: DB connection/schema, SQL or ORM
queries, business rules, route registration, validation, response formatting, notifications.
Typical shapes: a 300-line `models.py` covering four domains; a class named
`*Manager`/`*Helper`/`*Service` with an `initDb()` **and** a `setupRoutes(app)`.
**Impact** Nothing can be tested in isolation; every change has blast radius across all domains.
**Fix** AP-03 → playbook P3.

### AP-04 — Arbitrary query / command execution endpoint
**Signals** A route that takes SQL, a shell command or a file path from the body and executes
it: `cursor.execute(request.json["sql"])`, `eval(`, `exec(`, `child_process.exec(req.body…)`,
`os.system(`. Also destructive admin routes with no auth (`POST /admin/reset-db` that
`DELETE`s every table).
**Impact** Full remote compromise of the database or host.
**Fix** AP-04 → playbook P4.

### AP-05 — Broken password storage
**Signals** Passwords stored as plaintext; `hashlib.md5(`, `hashlib.sha1(`, `sha256` with no
salt for passwords; homegrown "crypto" (a loop concatenating base64, XOR, `substring` of a
digest); password compared with `==` against a stored digest.
**Impact** A database leak yields usable credentials — rainbow tables break unsalted MD5/SHA1
instantly, and homegrown hashes are usually trivially reversible.
**Fix** AP-05 → playbook P5.

### AP-06 — Sensitive data exposure in responses
**Signals** Serializers/`to_dict()` including `password`/`pass`/`senha`/`token`; a
`/health` or debug endpoint echoing `secret_key`, DB path, env or debug flag; user-list
endpoints returning the full row including credential columns; logging card numbers, tokens or
API keys (`console.log(\`… ${cc} … ${config.paymentGatewayKey}\`)`).
**Impact** Credentials and infrastructure secrets are handed to any unauthenticated caller or
to anyone with log access.
**Fix** AP-06 → playbook P6.

### AP-07 — Missing authentication / authorization on privileged routes
**Signals** Routes under `/admin`, `/internal`, `/reports`, or any destructive verb
(`DELETE /users/:id`, `PUT /orders/:id/status`) with no token check, no session check, no
role check anywhere in the handler or in middleware. Also: a login endpoint that returns a
fake/predictable token (`'fake-jwt-token-' + user.id`) which therefore cannot be validated.
**Impact** Any anonymous caller performs administrative operations.
**Fix** AP-07 → playbook P7.

---

## HIGH

### AP-08 — Business logic in the controller / route handler
**Signals** Inside a route handler: pricing/discount/tax math, status-machine rules, stock
checks, notification dispatch, multi-entity orchestration, report aggregation loops. Rule of
thumb — a handler longer than ~25 lines, or one containing arithmetic on domain values.
**Impact** The rule cannot be reused or unit-tested without an HTTP request; duplicated rules
drift apart.
**Fix** AP-08 → playbook P8.

### AP-09 — Data access in the presentation layer
**Signals** `cursor.execute(`, `db.run(`, `db.get(`, `Model.query…`, `db.session.…` appearing
inside a file whose job is routing (`app.py`, `routes/*.py`, `app.js`, `*_routes.py`).
**Impact** Routes are coupled to the schema; swapping storage or adding caching means editing
every route; the query layer has no single owner.
**Fix** AP-09 → playbook P9.

### AP-10 — Mutable global state / global singleton connection
**Signals** Module-level mutable objects reassigned at runtime: `db_connection = None` +
`global db_connection`, `let globalCache = {}`, `let totalRevenue = 0`, a counter or cache
mutated from request handlers. Also a single shared DB handle created at import time
(`sqlite3.connect(path, check_same_thread=False)`).
**Impact** Requests interfere with each other; state leaks between tests; `check_same_thread=False`
on a shared handle is a race under concurrency.
**Fix** AP-10 → playbook P10.

### AP-11 — Hardcoded dependencies (no injection)
**Signals** A class instantiating its own collaborators (`this.db = new sqlite3.Database(...)`
in a constructor, `NotificationService()` built inline inside a handler), modules importing a
concrete global (`from database import get_db`) instead of receiving it, config read via a
module-level import deep inside business code.
**Impact** No seam for a fake/in-memory double, so units cannot be tested; the composition of
the app is scattered across the codebase instead of living at one root.
**Fix** AP-11 → playbook P11.

### AP-12 — Callback hell / hand-rolled async orchestration
**Signals** Three or more nested callbacks; manual completion counters (`let pending = n; …
pending--; if (pending === 0) res.json(...)`); `forEach` with async work inside and a response
sent from the innermost callback; `self = this` aliasing to escape callback scope.
**Impact** Errors are dropped on inner levels, responses can be sent twice or never, and the
flow is unreadable; the counter pattern breaks on an empty or erroring branch.
**Fix** AP-12 → playbook P12.

### AP-13 — Missing transaction boundary
**Signals** A sequence of dependent writes (insert order → insert items → decrement stock;
insert enrollment → insert payment → insert audit log) with no `BEGIN`/`commit`/`rollback`
wrapping the whole sequence, or a `commit()` only at the end with no `rollback` on the error
paths, or an early `return` between two writes.
**Impact** A failure mid-sequence leaves half-written data — orders without items, stock
decremented for a payment that never landed.
**Fix** AP-13 → playbook P13.

### AP-14 — Orphaned records / missing referential integrity
**Signals** `DELETE FROM parent` with no cascade, no FK constraint on the child table, and no
child cleanup; child rows deleted manually in one route but not in another; a schema whose
`CREATE TABLE` declares `user_id INTEGER` with no `REFERENCES`.
**Impact** Dangling children corrupt every aggregate and report that joins them.
**Fix** AP-14 → playbook P14.

### AP-15 — Swallowed / over-broad exception handling
**Signals** `except:` or `except Exception:` with only a `return`/`pass`; `catch (err) {}`;
error callbacks that ignore `err` and answer 200 anyway; `try/except` returning `str(e)` to the
client (which leaks internals — pair with AP-06).
**Impact** Real failures are invisible; bugs surface as generic 500s or, worse, as silent
success.
**Fix** AP-15 → playbook P15.

### AP-16 — Duplicated business rule
**Signals** The same rule expressed in more than one place: an overdue/eligibility computation
copy-pasted across route files, validation limits repeated per handler, the same row→dict
mapping written out in several functions, identical status lists inline in multiple files.
**Impact** Fixes land in one copy only; the copies diverge and produce inconsistent answers.
**Fix** AP-16 → playbook P8/P16.

---

## MEDIUM

### AP-17 — N+1 query
**Signals** A query inside a loop over the results of another query (`for row in rows:
cursor.execute("SELECT … WHERE id = " + row["x"])`), lazy relationship access per item
(`len(u.tasks)` inside `for u in users`), a nested `forEach` issuing one lookup per element.
**Impact** Latency grows linearly with row count; a 500-row listing becomes 1000+ round trips.
**Fix** AP-17 → playbook P17.

### AP-18 — Missing or inconsistent input validation
**Signals** `request.get_json()` fields used without presence/type/range checks; `req.body.x`
used unvalidated; some routes validating a field and others not; validation rules inline and
duplicated instead of declared in one schema; no `Content-Type`/payload check before parsing.
**Impact** 500s on malformed input, corrupt rows, and negative/absurd domain values persisted.
**Fix** AP-18 → playbook P18.

### AP-19 — No centralized error handling
**Signals** A `try/except`→`jsonify({"erro": str(e)}), 500` block copy-pasted in every handler;
Express handlers with `res.status(500).send("Erro DB")` repeated inline and no
`app.use((err, req, res, next) => …)`; no `@app.errorhandler` / 404 / 405 handler.
**Impact** Error contracts drift per route, and a new route silently ships with none.
**Fix** AP-19 → playbook P19.

### AP-20 — Debug logging instead of structured logging
**Signals** `print(` / `console.log(` used for operational events (request logs, "email sent",
"user created"), string-concatenated log lines, no log levels, no way to silence them.
**Impact** No severity filtering, no correlation ids, unusable in production; frequently leaks
PII or secrets (see AP-06).
**Fix** AP-20 → playbook P20.

### AP-21 — Insecure/inappropriate production defaults
**Signals** `debug=True`, `app.config["DEBUG"] = True`, `FLASK_ENV=development` committed;
`CORS(app)` or `cors()` with no origin allowlist; `app.run(host="0.0.0.0")` hardcoded; stack
traces returned to clients.
**Impact** Flask's debug mode exposes an interactive console (RCE with the pin, and the pin is
derivable); open CORS lets any origin call the API with the user's credentials.
**Fix** AP-21 → playbook P21.

### AP-22 — Inconsistent response contract
**Signals** Some routes return `{"dados": …, "sucesso": true}`, others a bare array, others a
plain string (`res.send("Usuário deletado…")`); mixed error keys (`erro` vs `error` vs `msg`);
the same logical error returning 400 in one route and 500 in another.
**Impact** Every client needs per-endpoint special cases; error handling on the client is
unreliable.
**Fix** AP-22 → playbook P22.

### AP-23 — Unbounded collection endpoint
**Signals** `SELECT *` / `Model.query.all()` returned directly with no `limit`/`offset`, no
pagination parameters, no cap; a report endpoint materializing every row to compute a count.
**Impact** Response size and memory grow without bound; one large table takes the service down.
**Fix** AP-23 → playbook P23.

### AP-24 — Missing indexes / inefficient aggregation
**Signals** Aggregates computed in Python/JS by loading all rows (`for t in Task.query.all():
if …: count += 1`) instead of `COUNT`/`SUM` in SQL; repeated `COUNT(*)` queries that could be
one `GROUP BY`; filtering on an unindexed column used in every query.
**Impact** Report endpoints scale badly and hold whole tables in memory.
**Fix** AP-24 → playbook P17.

---

## LOW

### AP-25 — Magic numbers and magic strings
**Signals** Bare literals with domain meaning: discount tiers `0.1 / 0.05 / 0.02` and
thresholds `10000 / 5000 / 1000`; status strings `'pending' | 'done'` repeated inline;
priority bounds `1`/`5`; ports, timeouts, page sizes inline; `'#000000'` defaults.
**Impact** Meaning lives in the reader's head; changing a rule means grepping for a literal.
**Fix** AP-25 → playbook P24.

### AP-26 — Dead code and unused imports
**Signals** `import os, sys, json, datetime` where only `datetime` is used; exported symbols
never imported anywhere (`totalRevenue`); functions defined and never called
(`generate_id`, `sanitize_string`); commented-out blocks; declared deps never imported.
**Impact** Misleads readers about what the module needs and hides the real dependency surface.
**Fix** AP-26 → playbook P25.

### AP-27 — Poor naming
**Signals** Single-letter or cryptic identifiers for domain data (`u`, `e`, `p`, `cid`, `cc`,
`t`, `c`); abbreviated payload keys (`usr`, `eml`, `pwd`, `c_id`); `data`/`result`/`temp` for
domain objects; a class named `AppManager`/`Helper`/`Utils` that owns real behavior; names
that lie (`models.py` containing controllers).
**Impact** Readers must re-derive meaning from usage; review and onboarding slow down.
**Fix** AP-27 → playbook P26.

### AP-28 — Redundant conditionals and verbose branching
**Signals** `if cond: return True else: return False`; deeply nested `if` chains that compute
one boolean (`if due: if due < now: if status != 'done': overdue = True`); `x = x + 1` instead
of `+=`; `if type(t) == list` instead of `isinstance`; `if len(xs) == 0` instead of `if not xs`.
**Impact** Hides a simple predicate inside four levels of nesting; invites divergent copies.
**Fix** AP-28 → playbook P27.

---

## AP-29 — Deprecated / obsolete API usage
**Severity: MEDIUM by default; HIGH when the API is already removed in the pinned version, or
when the deprecation is a security one (weak crypto, unsafe parser).**

This sweep is **mandatory** in Phase 2. Determine the pinned runtime/framework versions in
Phase 1, then check the tables below. Report as a single finding listing every occurrence,
each with `file:line`, the deprecated call, and the modern replacement. If the sweep is clean,
state `AP-29: none detected` in the report — silence is not an acceptable answer.

### Python

| Deprecated | Since | Replacement |
|---|---|---|
| `datetime.utcnow()` / `datetime.utcfromtimestamp()` | Python 3.12 | `datetime.now(timezone.utc)` / `datetime.fromtimestamp(ts, timezone.utc)` |
| `hashlib.md5()` / `sha1()` for passwords | always unsafe | `hashlib.scrypt`, `bcrypt`, `argon2`, or `werkzeug.security.generate_password_hash` |
| Implicit sqlite3 date/datetime adapters | Python 3.12 | Explicit `register_adapter` / store ISO strings |
| `imp`, `distutils`, `cgi`, `asyncore`, `telnetlib` | 3.4 / 3.10 / 3.11 | `importlib`, `setuptools`/`packaging`, `email`+`multipart`, `asyncio` |
| `@app.before_first_request` | Flask 2.2, **removed 2.3** | Run at the composition root or use `with app.app_context():` |
| `flask.json.JSONEncoder` / `JSONDecoder` | Flask 2.2, **removed 2.3** | `app.json` provider (`DefaultJSONProvider`) |
| `flask.Markup`, `flask.escape` | Flask 2.3 | `markupsafe.Markup`, `markupsafe.escape` |
| `Flask.__version__` | Flask 3.0, removed 3.2 | `importlib.metadata.version("flask")` |
| `Model.query` / `Query.get(pk)` (legacy Query API) | SQLAlchemy 2.0 legacy | `db.session.get(Model, pk)`, `db.session.execute(db.select(Model))` |
| `Query.get()` returning stale identity-map rows | SQLAlchemy 1.4 | `db.session.get()` |
| `SQLALCHEMY_TRACK_MODIFICATIONS` left unset | Flask-SQLAlchemy | set `False` explicitly (already default-off in 3.x) |
| `datetime.strptime` without timezone for stored timestamps | — | timezone-aware parsing |
| `werkzeug.urls.url_encode` etc. | Werkzeug 2.3 | `urllib.parse` |

### Node.js / JavaScript

| Deprecated | Since | Replacement |
|---|---|---|
| `new Buffer(x)` / `Buffer(x)` | Node 6, runtime warning | `Buffer.from(x)` / `Buffer.alloc(n)` |
| `url.parse()` | Node 11 (legacy) | `new URL()` |
| `util.isArray`, `util.isNullOrUndefined`, … | Node 4 | `Array.isArray`, direct checks |
| `crypto.createCipher` / `createDecipher` | Node 10 | `createCipheriv` / `createDecipheriv` |
| `domain` module | Node 4 | `AsyncLocalStorage` |
| `fs.exists` | Node 1 | `fs.access` / `fs.promises.access` |
| `process.binding` | Node 10 | public APIs |
| `sqlite3.verbose()` callback API for new code | — | `node:sqlite` (Node 22+), or promisified `sqlite`/`better-sqlite3` |
| `res.send(status, body)`, `res.json(status, obj)` | Express 3, **removed in 4** | `res.status(status).send(body)` |
| `app.del()` | Express 3, removed in 4 | `app.delete()` |
| `req.param(name)` | Express 4 | `req.params` / `req.query` / `req.body` |
| `bodyParser.json()` from the `body-parser` dep | Express 4.16+ | built-in `express.json()` |
| `res.sendfile`, `res.jsonp` signature changes | Express 4 | `res.sendFile` |
| `app.configure()` | Express 3, removed in 4 | plain `if (env === …)` |
| Callback-style handlers without `next(err)` | Express 4 | `next(err)` + central error middleware; async handlers in Express 4 must catch their own rejections |

### Cross-stack
- Pinned dependencies with known CVEs or long-unmaintained majors (`request`, `moment` in
  maintenance mode, `md5` packages) — report with the maintained replacement.
- Deprecated config: `SECRET_KEY` in source instead of env, `SQLALCHEMY_*` legacy keys.
- Framework version pinned below the current security-supported major.

---

## Severity distribution check

Before rendering the report, sanity-check the distribution. On a legacy codebase, a report with
zero CRITICAL/HIGH almost always means the sweep was too shallow — re-read the persistence
layer, the auth/login path, and the largest file.

| Group | IDs |
|---|---|
| CRITICAL | AP-01 … AP-07 |
| HIGH | AP-08 … AP-16 |
| MEDIUM | AP-17 … AP-24, AP-29 (default) |
| LOW | AP-25 … AP-28 |
