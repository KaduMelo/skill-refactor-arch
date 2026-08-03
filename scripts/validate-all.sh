#!/usr/bin/env bash
# Validação final: boot + replay de todos os endpoints nos 3 projetos refatorados.
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
LOG=$(mktemp -d)
PASS=0; FAIL=0

check() { # nome, esperado, obtido
  if [ "$2" = "$3" ]; then printf "  \033[32mOK\033[0m   %-38s %s\n" "$1" "$3"; PASS=$((PASS+1));
  else printf "  \033[31mFAIL\033[0m %-38s esperado=%s obtido=%s\n" "$1" "$2" "$3"; FAIL=$((FAIL+1)); fi
}
code() { curl -s -o /dev/null -w "%{http_code}" "$@"; }

# ---------------------------------------------------------------- projeto 1
echo "=============================================="
echo "PROJETO 1 — code-smells-project (Python/Flask)"
echo "=============================================="
cd "$ROOT/code-smells-project" || exit 1
rm -f loja.db
./venv/bin/python run.py > "$LOG/final-p1.log" 2>&1 &
P1=$!; sleep 5
if kill -0 $P1 2>/dev/null; then echo "  boot: OK (pid $P1)"; PASS=$((PASS+1)); else echo "  boot: FAIL"; FAIL=$((FAIL+1)); cat "$LOG/final-p1.log"; fi

check "GET /"                    200 "$(code http://localhost:5000/)"
check "GET /health"              200 "$(code http://localhost:5000/health)"
check "GET /produtos"            200 "$(code http://localhost:5000/produtos)"
check "GET /produtos/busca"      200 "$(code 'http://localhost:5000/produtos/busca?q=Mouse')"
check "GET /produtos/1"          200 "$(code http://localhost:5000/produtos/1)"
check "POST /produtos"           201 "$(code -X POST http://localhost:5000/produtos -H 'Content-Type: application/json' -d '{"nome":"Val","preco":9.9,"estoque":5,"categoria":"geral"}')"
check "PUT /produtos/1"          200 "$(code -X PUT http://localhost:5000/produtos/1 -H 'Content-Type: application/json' -d '{"nome":"Notebook Gamer","preco":5999.99,"estoque":10,"categoria":"informatica"}')"
check "DELETE /produtos/11"      200 "$(code -X DELETE http://localhost:5000/produtos/11)"
check "GET /usuarios"            200 "$(code http://localhost:5000/usuarios)"
check "GET /usuarios/1"          200 "$(code http://localhost:5000/usuarios/1)"
check "POST /usuarios"           201 "$(code -X POST http://localhost:5000/usuarios -H 'Content-Type: application/json' -d '{"nome":"Val","email":"val@x.com","senha":"s3nh4"}')"
check "POST /login"              200 "$(code -X POST http://localhost:5000/login -H 'Content-Type: application/json' -d '{"email":"admin@loja.com","senha":"admin123"}')"
check "POST /pedidos"            201 "$(code -X POST http://localhost:5000/pedidos -H 'Content-Type: application/json' -d '{"usuario_id":2,"itens":[{"produto_id":2,"quantidade":2}]}')"
check "GET /pedidos"             200 "$(code http://localhost:5000/pedidos)"
check "GET /pedidos/usuario/2"   200 "$(code http://localhost:5000/pedidos/usuario/2)"
check "PUT /pedidos/1/status"    200 "$(code -X PUT http://localhost:5000/pedidos/1/status -H 'Content-Type: application/json' -d '{"status":"aprovado"}')"
check "GET /relatorios/vendas"   200 "$(code http://localhost:5000/relatorios/vendas)"
check "SQLi login bloqueada"     401 "$(code -X POST http://localhost:5000/login -H 'Content-Type: application/json' -d "{\"email\":\"x' OR '1'='1\",\"senha\":\"y\"}")"
check "/admin/query removido"    404 "$(code -X POST http://localhost:5000/admin/query -H 'Content-Type: application/json' -d '{"sql":"SELECT 1"}')"
check "/admin/reset-db removido" 404 "$(code -X POST http://localhost:5000/admin/reset-db)"
echo -n "  senha vazando em /usuarios? "; curl -s http://localhost:5000/usuarios | grep -q '"senha"' && { echo "SIM (FAIL)"; FAIL=$((FAIL+1)); } || { echo "não (OK)"; PASS=$((PASS+1)); }
echo -n "  secret_key vazando em /health? "; curl -s http://localhost:5000/health | grep -q 'secret_key' && { echo "SIM (FAIL)"; FAIL=$((FAIL+1)); } || { echo "não (OK)"; PASS=$((PASS+1)); }
kill $P1 2>/dev/null; wait $P1 2>/dev/null; sleep 1

# ---------------------------------------------------------------- projeto 2
echo
echo "=============================================="
echo "PROJETO 2 — ecommerce-api-legacy (Node/Express)"
echo "=============================================="
cd "$ROOT/ecommerce-api-legacy" || exit 1
node server.js > "$LOG/final-p2.log" 2>&1 &
P2=$!; sleep 3
if kill -0 $P2 2>/dev/null; then echo "  boot: OK (pid $P2)"; PASS=$((PASS+1)); else echo "  boot: FAIL"; FAIL=$((FAIL+1)); cat "$LOG/final-p2.log"; fi

check "POST /api/checkout (aprovado)"  200 "$(code -X POST http://localhost:3000/api/checkout -H 'Content-Type: application/json' -d '{"usr":"Guilherme","eml":"gui@fullcycle.com.br","pwd":"senhaforte","c_id":2,"card":"4111222233334444"}')"
check "POST /api/checkout (recusado)"  400 "$(code -X POST http://localhost:3000/api/checkout -H 'Content-Type: application/json' -d '{"usr":"Joao","eml":"joao@teste.com","pwd":"123","c_id":1,"card":"5111222233334444"}')"
check "POST /api/checkout (bad req)"   400 "$(code -X POST http://localhost:3000/api/checkout -H 'Content-Type: application/json' -d '{}')"
check "POST /api/checkout (404 curso)" 404 "$(code -X POST http://localhost:3000/api/checkout -H 'Content-Type: application/json' -d '{"usr":"A","eml":"a@b.com","pwd":"123","c_id":99,"card":"4111222233334444"}')"
check "GET /api/admin/financial-report" 200 "$(code http://localhost:3000/api/admin/financial-report)"
check "DELETE /api/users/1"            200 "$(code -X DELETE http://localhost:3000/api/users/1)"
check "DELETE /api/users/999"          404 "$(code -X DELETE http://localhost:3000/api/users/999)"
echo -n "  cartão redigido no log? "; grep -q '"card":"\*\*\*\*' "$LOG/final-p2.log" && { echo "sim (OK)"; PASS=$((PASS+1)); } || { echo "NÃO (FAIL)"; FAIL=$((FAIL+1)); }
echo -n "  processo sobreviveu? "; kill -0 $P2 2>/dev/null && { echo "sim (OK)"; PASS=$((PASS+1)); } || { echo "NÃO (FAIL)"; FAIL=$((FAIL+1)); }
kill $P2 2>/dev/null; wait $P2 2>/dev/null; sleep 1

# ---------------------------------------------------------------- projeto 3
echo
echo "=============================================="
echo "PROJETO 3 — task-manager-api (Python/Flask)"
echo "=============================================="
cd "$ROOT/task-manager-api" || exit 1
rm -f instance/tasks.db tasks.db
./venv/bin/python seed.py > "$LOG/final-p3-seed.log" 2>&1
./venv/bin/python run.py > "$LOG/final-p3.log" 2>&1 &
P3=$!; sleep 5
if kill -0 $P3 2>/dev/null; then echo "  boot: OK (pid $P3)"; PASS=$((PASS+1)); else echo "  boot: FAIL"; FAIL=$((FAIL+1)); cat "$LOG/final-p3.log"; fi

check "GET /"                    200 "$(code http://localhost:5000/)"
check "GET /health"              200 "$(code http://localhost:5000/health)"
check "GET /tasks"               200 "$(code http://localhost:5000/tasks)"
check "GET /tasks/1"             200 "$(code http://localhost:5000/tasks/1)"
check "GET /tasks/search"        200 "$(code 'http://localhost:5000/tasks/search?q=API')"
check "GET /tasks/stats"         200 "$(code http://localhost:5000/tasks/stats)"
check "POST /tasks"              201 "$(code -X POST http://localhost:5000/tasks -H 'Content-Type: application/json' -d '{"title":"Val task","priority":2,"user_id":1,"category_id":1,"tags":["a"],"due_date":"2020-01-01"}')"
check "PUT /tasks/11"            200 "$(code -X PUT http://localhost:5000/tasks/11 -H 'Content-Type: application/json' -d '{"status":"done"}')"
check "DELETE /tasks/11"         200 "$(code -X DELETE http://localhost:5000/tasks/11)"
check "GET /users"               200 "$(code http://localhost:5000/users)"
check "GET /users/1"             200 "$(code http://localhost:5000/users/1)"
check "GET /users/1/tasks"       200 "$(code http://localhost:5000/users/1/tasks)"
check "POST /users"              201 "$(code -X POST http://localhost:5000/users -H 'Content-Type: application/json' -d '{"name":"Val","email":"val@x.com","password":"1234","role":"user"}')"
check "PUT /users/4"             200 "$(code -X PUT http://localhost:5000/users/4 -H 'Content-Type: application/json' -d '{"name":"Val 2"}')"
check "DELETE /users/4"          200 "$(code -X DELETE http://localhost:5000/users/4)"
check "POST /login"              200 "$(code -X POST http://localhost:5000/login -H 'Content-Type: application/json' -d '{"email":"joao@email.com","password":"1234"}')"
check "GET /categories"          200 "$(code http://localhost:5000/categories)"
check "POST /categories"         201 "$(code -X POST http://localhost:5000/categories -H 'Content-Type: application/json' -d '{"name":"QA"}')"
check "PUT /categories/5"        200 "$(code -X PUT http://localhost:5000/categories/5 -H 'Content-Type: application/json' -d '{"name":"QA2"}')"
check "DELETE /categories/5"     200 "$(code -X DELETE http://localhost:5000/categories/5)"
check "GET /reports/summary"     200 "$(code http://localhost:5000/reports/summary)"
check "GET /reports/user/1"      200 "$(code http://localhost:5000/reports/user/1)"
check "PUT priority invalida"    400 "$(code -X PUT http://localhost:5000/tasks/1 -H 'Content-Type: application/json' -d '{"priority":"abc"}')"
echo -n "  password vazando em /users? "; curl -s http://localhost:5000/users | grep -q '"password"' && { echo "SIM (FAIL)"; FAIL=$((FAIL+1)); } || { echo "não (OK)"; PASS=$((PASS+1)); }
echo -n "  password vazando em /login? "; curl -s -X POST http://localhost:5000/login -H 'Content-Type: application/json' -d '{"email":"joao@email.com","password":"1234"}' | grep -q '"password"' && { echo "SIM (FAIL)"; FAIL=$((FAIL+1)); } || { echo "não (OK)"; PASS=$((PASS+1)); }
kill $P3 2>/dev/null; wait $P3 2>/dev/null

echo
echo "=============================================="
printf "TOTAL: \033[32m%d OK\033[0m / \033[31m%d FAIL\033[0m\n" $PASS $FAIL
echo "=============================================="
[ $FAIL -eq 0 ]
