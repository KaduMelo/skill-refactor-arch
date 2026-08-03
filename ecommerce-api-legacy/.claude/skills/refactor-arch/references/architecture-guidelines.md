# Reference — Target Architecture Guidelines (Phase 3)

The target is **MVC for HTTP APIs**: a request travels
`route → controller → service → repository/model → database` and the response travels back the
same way. Each layer has exactly one reason to change.

---

## 1. Layer responsibilities

### Config (`config/`)
**Owns** every value that varies by environment: secrets, DSNs, ports, feature flags, CORS
allowlists, log level.
**Rules** Read from environment variables with safe defaults for development. Never a literal
secret. Expose one typed settings object; everything else imports *that*, never `os.environ`
directly. Fail fast at boot when a required production secret is missing.

### Models / Repositories (`models/`, `repositories/`)
**Owns** the shape of the data and all persistence. Table schema, entity classes, queries,
mapping rows → domain objects, transaction boundaries.
**Rules** All SQL/ORM calls live here and nowhere else. Every statement is parameterized.
Methods speak the domain (`find_by_email`, `decrement_stock`), not SQL (`run_query`).
Receives its connection/session by injection. Knows nothing about HTTP — no `request`, no
`jsonify`, no status codes.

*Raw-driver projects* get repository classes (`ProdutoRepository`) wrapping a connection.
*ORM projects* keep entity classes as models and add repositories only where query logic is
non-trivial; simple CRUD may call the session from the service.

### Services (`services/`) — the domain layer
**Owns** business rules: pricing, discounts, stock validation, state machines, multi-entity
orchestration, notification triggers, report aggregation.
**Rules** Pure of framework: no `request`, no `res`, no HTTP status codes, no `jsonify`.
Raises domain errors (`NotFoundError`, `ValidationError`, `BusinessRuleError`); the HTTP layer
translates those to status codes. Receives repositories via constructor injection.

> Services are the "M" of MVC in its wide sense (the model *layer*, not just the data class).
> Keeping them separate from repositories is what makes the rules testable without a database.

### Controllers (`controllers/`)
**Owns** the HTTP↔domain boundary for one resource: parse and validate input, call one service
method, map the result to a response body and status code.
**Rules** No SQL, no business math, no cross-entity orchestration. A controller method should
read as: validate → delegate → respond, and stay under ~20 lines. Never catches generic
exceptions to build an error body — that is the error middleware's job.

### Views / Routes (`views/`, `routes/`)
For a JSON API the "View" is the route table plus the serialization contract.
**Owns** the URL→controller mapping and the response envelope.
**Rules** Declarative only: a route file lists paths, methods and the controller method they
call. No logic, no `if`, no DB access. One route module per resource, mounted by the composition
root. Serializers/presenters (`to_dict`, DTOs) live here or beside the models, and must never
emit credential fields.

### Middlewares (`middlewares/`)
**Owns** cross-cutting concerns: centralized error handling, request logging, auth, CORS,
validation decorators.
**Rules** One error handler owns the mapping domain-error → HTTP status and the response
envelope. It never leaks stack traces or `str(e)` to the client; it logs the detail and returns
a generic message with a correlation id.

### Composition root (`app.py` / `src/app.js` / `server.js`)
**Owns** wiring only: load config → open the connection → build repositories → build services
with those repositories → build controllers with those services → register routes and
middleware → return the app.
**Rules** No route bodies, no business rules, no SQL. An `create_app()` / `buildApp()` factory
that returns the configured app makes the whole graph swappable in tests. The `if __name__ ==
"__main__"` / `listen()` block is separate from the factory.

---

## 2. Dependency rule

```
routes ──► controllers ──► services ──► repositories/models ──► driver
   │            │              │                 │
   └────────────┴──────────────┴─────────────────┴──► config (leaf)
```

- Dependencies point **inward/downward only**. A service importing a controller, or a
  repository importing `request`, is a layering violation.
- Inner layers never import the framework. If `services/pedido_service.py` needs `flask`, the
  responsibility is in the wrong place.
- **No layer skipping for writes**: a route must not call a repository directly. Read-only
  passthroughs may skip the service *only* when there is genuinely no rule to apply, and the
  controller still calls the repository, never the route.
- Everything a layer needs is passed in (constructor injection). No module-level singletons, no
  `global`, no imported mutable state.

---

## 3. Directory layout

Adapt names to the stack's conventions; keep the *layers* identical.

### Python / Flask
```
src/
├── config/
│   └── settings.py          # env-driven Settings object
├── models/                  # entities / repositories (all SQL lives here)
│   ├── __init__.py
│   ├── produto_repository.py
│   └── usuario_repository.py
├── services/                # business rules
│   └── pedido_service.py
├── controllers/             # HTTP boundary
│   └── produto_controller.py
├── views/                   # blueprints: url → controller
│   └── produto_routes.py
├── middlewares/
│   ├── error_handler.py
│   └── request_logger.py
├── infrastructure/          # connection factory, migrations, external clients
│   └── database.py
└── app.py                   # create_app() composition root
run.py                       # entry point: create_app().run(...)
```

### Node.js / Express
```
src/
├── config/index.js
├── models/                  # repositories / entities
│   └── userRepository.js
├── services/
│   └── checkoutService.js
├── controllers/
│   └── checkoutController.js
├── routes/
│   └── index.js
├── middlewares/
│   ├── errorHandler.js
│   └── validate.js
├── infrastructure/
│   └── database.js
├── errors/AppError.js
└── app.js                   # buildApp() — exported, not listening
server.js                    # entry point: buildApp().listen(port)
```

### Already-layered projects
Do **not** relocate directories that already carry the right responsibility. Improve in place:
add the missing `services/` and `controllers/` layers, move queries out of routes into
repositories, and leave `models/` where it is if it already holds entities. Structure churn
without a responsibility change is noise.

---

## 4. Naming conventions

| Layer | Python | Node |
|---|---|---|
| File | `produto_repository.py`, `pedido_service.py` | `productRepository.js`, `checkoutService.js` |
| Class | `ProdutoRepository`, `PedidoService` | `ProductRepository`, `CheckoutService` |
| Route module | `produto_routes.py` (blueprint `produto_bp`) | `productRoutes.js` (`express.Router()`) |

Keep the original domain vocabulary — if the codebase says `produtos`/`pedidos`, the new files
say `produto`/`pedido`. Translating domain nouns during a refactor destroys traceability
against the audit report.

---

## 5. Error handling contract

One catalogue of domain errors, one translator.

| Domain error | HTTP |
|---|---|
| `ValidationError` | 400 |
| `AuthenticationError` | 401 |
| `AuthorizationError` | 403 |
| `NotFoundError` | 404 |
| `ConflictError` (duplicate, state conflict) | 409 |
| `BusinessRuleError` (insufficient stock, payment declined) | 422 (or the endpoint's documented code) |
| anything else | 500, generic message, full detail logged |

Rules: services raise, controllers do not catch, the middleware translates. `str(e)` never
reaches the client. Preserve the *existing* status codes of legacy endpoints even when a
different code would be more correct — the contract is the constraint; note the discrepancy in
the report instead of silently changing it.

---

## 6. Definition of done

- [ ] No SQL/ORM call outside `models/` or `repositories/`.
- [ ] No business rule outside `services/`.
- [ ] No route file containing logic beyond `path → controller.method`.
- [ ] No secret literal anywhere; config comes from the environment.
- [ ] One centralized error handler; no per-route `try/except → 500`.
- [ ] No module-level mutable state; dependencies injected at one composition root.
- [ ] Superseded legacy files deleted, not left beside the new tree.
- [ ] Every original endpoint answers with its original status code and body shape.
- [ ] The app boots from a clean checkout with the documented commands.
