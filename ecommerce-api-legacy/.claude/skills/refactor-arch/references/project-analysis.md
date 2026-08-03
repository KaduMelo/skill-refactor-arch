# Reference — Project Analysis Heuristics (Phase 1)

Goal: build an accurate factual picture of the project *before* judging it. Every claim in
Phase 1 must come from a file you actually read.

---

## 1. Language detection

Detect by manifest first, confirm by file extensions and shebangs. Manifest beats extension
count — a Python project with 40 `.html` files is still a Python project.

| Signal file | Language | Version source |
|---|---|---|
| `requirements.txt`, `pyproject.toml`, `Pipfile`, `setup.py` | Python | `python_requires`, `.python-version`, `runtime.txt` |
| `package.json` | JavaScript / TypeScript | `engines.node`, presence of `tsconfig.json` → TypeScript |
| `go.mod` | Go | `go` directive |
| `composer.json` | PHP | `require.php` |
| `pom.xml`, `build.gradle` | Java / Kotlin | `maven.compiler.source` |
| `Gemfile` | Ruby | `.ruby-version` |
| `*.csproj` | C# | `TargetFramework` |
| `Cargo.toml` | Rust | `rust-version` |

If no manifest exists, count source extensions and read the entry point's imports.

## 2. Framework detection

Read the declared dependency *and* confirm with an import/usage in the code. A dependency
listed but never imported is dead weight (report as AP-26), not the framework.

| Language | Import / usage signal | Framework |
|---|---|---|
| Python | `from flask import Flask`, `Flask(__name__)` | Flask |
| Python | `from fastapi import FastAPI` | FastAPI |
| Python | `django.setup`, `manage.py`, `settings.py` with `INSTALLED_APPS` | Django |
| Python | `@app.task`, `celery` | Celery (worker, not web) |
| Node | `require('express')`, `express()` | Express |
| Node | `fastify()` | Fastify |
| Node | `@nestjs/core`, `@Module()` | NestJS |
| Node | `Koa`, `ctx.body` | Koa |
| Go | `gin.Default()` | Gin |
| PHP | `Illuminate\`, `artisan` | Laravel |
| Ruby | `Rails::Application` | Rails |
| Java | `@SpringBootApplication` | Spring Boot |

Record the **exact pinned version** from the manifest (`flask==3.1.1` → "Flask 3.1.1";
`"express": "^4.18.2"` → "Express ^4.18.2"). The version drives the deprecated-API sweep in
Phase 2 — a `^4` Express project and a `5.x` Express project have different deprecations.

Also note middleware/plugin dependencies separately (`flask-cors`, `flask-sqlalchemy`,
`body-parser`, `cors`, `helmet`, `marshmallow`) — they hint at cross-cutting concerns that
belong in the middleware layer after refactoring.

## 3. Persistence detection

Two questions: **which engine** and **raw driver or ORM**. The answer decides whether Phase 3
builds repository classes (raw) or keeps model classes and adds repositories/services (ORM).

| Signal | Engine | Access style |
|---|---|---|
| `import sqlite3`, `sqlite3.connect(` | SQLite | raw driver |
| `require('sqlite3')`, `new sqlite3.Database(` | SQLite | raw driver (callback API) |
| `psycopg2`, `asyncpg`, `pg`, `Pool({` | PostgreSQL | raw driver |
| `mysql.connector`, `mysql2` | MySQL | raw driver |
| `SQLAlchemy()`, `db.Model`, `db.Column` | any | ORM (SQLAlchemy / Flask-SQLAlchemy) |
| `mongoose.Schema`, `MongoClient` | MongoDB | ODM / raw |
| `PrismaClient`, `schema.prisma` | any | ORM (Prisma) |
| `sequelize.define`, `Model.init` | any | ORM (Sequelize) |
| `models.Model` (Django) | any | ORM (Django ORM) |

**Enumerating tables/models:**
- Raw SQL: grep `CREATE TABLE\s+(\w+)` and also `FROM (\w+)` / `INTO (\w+)` / `UPDATE (\w+)`
  to catch tables created elsewhere (migrations, an external DB).
- ORM: grep `__tablename__`, `class \w+\((db\.)?Model\)`, `sequelize.define('`, `model \w+ {`.
- Also note the connection target: a hardcoded path/DSN (`"loja.db"`, `':memory:'`,
  `postgres://user:pass@…`) is Phase 2 evidence for AP-02.

## 4. Route / endpoint mapping

Build a complete route table `METHOD path → handler → file:line`. It is both the Phase 1
endpoint count and the **behavioral contract** that Phase 3 validation replays.

| Stack | Route signals |
|---|---|
| Flask | `@app.route(`, `@<bp>.route(`, `app.add_url_rule(`, `Blueprint(`, `register_blueprint(` |
| FastAPI | `@app.get(`, `@router.post(`, `include_router(` |
| Express | `app.get(`, `app.post(`, `router.<verb>(`, `app.use('/path', router)` |
| NestJS | `@Controller(`, `@Get(`, `@Post(` |
| Django | `urlpatterns`, `path(`, `re_path(` |
| Rails | `config/routes.rb` |

Watch for routes registered indirectly — `add_url_rule` calls, a `setupRoutes(app)` method,
routes attached inside a class or a loop. Missing them undercounts endpoints and, worse,
lets Phase 3 drop an endpoint silently.

Also record for each route: does it read `request.body`/`request.args`? Does it write to the
DB? Is there any auth check? These feed AP-07, AP-18 and AP-13 in Phase 2.

## 5. Domain inference

Infer from the *nouns*, not the framework. Combine three sources:

1. **Table/model names** — `produtos, pedidos, itens_pedido, usuarios` → e-commerce ordering.
2. **Route paths** — `/api/checkout`, `/api/admin/financial-report` → payment/checkout flow.
3. **Identifier language** — the code may be in Portuguese, Spanish, etc. Name the domain in
   the language the user is speaking, but keep the original entity names verbatim so the
   reader can map them to the code.

Write one sentence: `<domain> (<main entities>)`, e.g.
`E-commerce API (produtos, pedidos, usuários, itens_pedido)` or
`LMS / course platform with checkout (users, courses, enrollments, payments)`.

If two readings are plausible, say so — `courses + enrollments + payments` could be an LMS or
a generic marketplace; state the evidence rather than inventing certainty.

## 6. Current-architecture classification

Judge by *where responsibilities actually live*, not by directory names. A `services/`
directory whose files are never imported does not make a project layered.

| Classification | Signals |
|---|---|
| **Monolithic single-file** | 1–2 files hold routing + business rules + SQL |
| **Flat / layered-by-accident** | Multiple files split by technical noun (`models.py`, `controllers.py`) but with SQL, validation and formatting all mixed inside each |
| **God class** | One class/module > ~200 lines owning DB, routing and business rules (e.g. an `AppManager` that opens the DB *and* registers routes) |
| **Partially layered** | Real `models/`, `routes/`, `services/` directories, but routes still query the DB directly and services are barely used |
| **MVC / layered** | Routes only dispatch; controllers orchestrate; models/repositories own persistence; config is external |
| **Hexagonal / clean** | Domain layer with no framework imports, ports & adapters, DI at a composition root |

Also check, and note explicitly:
- **Config**: externalized (`.env`, `config/`) or hardcoded inline?
- **Error handling**: centralized handler/middleware, or `try/except` copy-pasted per route?
- **Entry point**: does it only wire things up, or does it also declare routes and business rules?
- **Dead scaffolding**: directories that exist but are unused — call these out, they mislead.

## 7. Counting rules

- **Source files**: application code only. Exclude `node_modules/`, `venv/`, `.venv/`,
  `__pycache__/`, `dist/`, `build/`, `.git/`, `.claude/`, lockfiles, and the manifest itself.
  Include seed/migration scripts — they are application code and often carry findings.
- **Lines**: physical lines of those source files (`wc -l`), reported as an approximation.
- **Endpoints**: distinct `METHOD + path` pairs. `GET /produtos/<id>` and
  `DELETE /produtos/<id>` are two endpoints.
- State counts as facts you measured, never as estimates.
