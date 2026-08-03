```
================================
PHASE 1: PROJECT ANALYSIS
================================
Language:      Python 3.10
Framework:     Flask 3.1.1
Dependencies:  flask-cors 5.0.1, sqlite3 (stdlib)
Domain:        E-commerce API (produtos, usuários, pedidos, itens_pedido) — catálogo,
               cadastro/login de clientes, criação de pedidos com baixa de estoque e
               relatório de vendas
Architecture:  Flat / layered-by-accident — 4 arquivos nomeados por camada, mas com SQL,
               regra de negócio, validação e formatação misturados dentro de cada um
Source files:  4 files analyzed (~780 lines)
DB tables:     produtos, usuarios, pedidos, itens_pedido
Entry point:   app.py
Endpoints:     19 routes
================================
```

================================
ARCHITECTURE AUDIT REPORT
================================
Project: code-smells-project
Stack:   Python 3.10 + Flask 3.1.1
Files:   4 analyzed | ~780 lines of code
Date:    2026-08-03

## Summary

| Severity | Count |
|---|---|
| CRITICAL | 7 |
| HIGH     | 6 |
| MEDIUM   | 6 |
| LOW      | 4 |
| **Total**| **23** |

O projeto não tem camadas reais: os nomes dos arquivos (`models.py`, `controllers.py`) sugerem
MVC, mas `models.py` concentra SQL, regra de negócio, validação e formatação de resposta para
quatro domínios diferentes, e `controllers.py` repete validação e dispara notificações. O
problema mais grave é que **todas as queries são construídas por concatenação de string com
entrada do usuário** — inclusive a query de login, o que torna a autenticação burlável com
`' OR '1'='1`. Somando-se a isso, o endpoint `POST /admin/query` executa SQL arbitrário enviado
pelo cliente, sem autenticação. A Fase 3 precisa extrair configuração para fora do código,
transformar `models.py` em repositórios parametrizados, criar uma camada de serviços para as
regras de pedido/relatório, reduzir os controllers a parse→delegate→respond e centralizar o
tratamento de erros.

## Findings

### F01 · [CRITICAL] SQL Injection via string-built queries `AP-01`

- **File:** `models.py:109-111`
- **Occurrences:** `models.py:28`, `models.py:47-50`, `models.py:57-61`, `models.py:68`,
  `models.py:92`, `models.py:109-111`, `models.py:126-129`, `models.py:140`,
  `models.py:148-151`, `models.py:155`, `models.py:157-161`, `models.py:163-166`,
  `models.py:174`, `models.py:188`, `models.py:192`, `models.py:220`, `models.py:224`,
  `models.py:279-281`, `models.py:289-297` — 19 statements, ou seja, **toda** a camada de dados

**Description:** Nenhuma query usa placeholders. Todo valor vindo da requisição é concatenado
diretamente na string SQL, incluindo `email` e `senha` na autenticação e o termo de busca
livre em `buscar_produtos`.

**Evidence:**
```python
cursor.execute(
    "SELECT * FROM usuarios WHERE email = '" + email + "' AND senha = '" + senha + "'"
)
```

**Impact:** Um cliente que envie `{"email": "x' OR '1'='1' --", "senha": "qualquer"}` para
`POST /login` autentica como o primeiro usuário da tabela — que neste seed é o `admin`. O mesmo
formato em `buscar_produtos` (`models.py:291`) permite `UNION SELECT` para exfiltrar a tabela
`usuarios` inteira (que guarda senhas em texto puro, ver F04), e em `deletar_produto`
(`models.py:68`) permite executar comandos destrutivos. É comprometimento total do banco sem
credenciais.

**Recommendation:** Mover toda a persistência para classes de repositório e reescrever cada
statement com placeholders `?` e tupla de parâmetros; filtros dinâmicos montam a lista de
cláusulas, nunca os valores — playbook P1.

### F02 · [CRITICAL] Arbitrary SQL execution endpoint `AP-04`

- **File:** `app.py:59-78`
- **Occurrences:** `app.py:59-78` (`POST /admin/query`), `app.py:47-57` (`POST /admin/reset-db`)

**Description:** `POST /admin/query` recebe uma string SQL no corpo da requisição e a executa
sem nenhuma restrição, autenticação ou allowlist. `POST /admin/reset-db` apaga as quatro
tabelas, também sem autenticação.

**Evidence:**
```python
dados = request.get_json()
query = dados.get("sql", "")
...
cursor.execute(query)
```

**Impact:** Qualquer pessoa com acesso de rede à API executa `DROP TABLE`, lê senhas, altera
preços ou insere um usuário admin. `/admin/reset-db` permite apagar toda a base com um único
POST vazio. São dois caminhos de comprometimento total que não dependem sequer de encontrar a
injeção do F01.

**Recommendation:** Remover os dois endpoints. Não existe parametrização segura para "execute
este SQL"; a manutenção destrutiva vira um script de CLI com checagem explícita de ambiente —
playbook P4. **Remoção de endpoint: requer aprovação no gate da Fase 2.**

### F03 · [CRITICAL] Hardcoded credentials & secrets `AP-02`

- **File:** `app.py:7`
- **Occurrences:** `app.py:7` (`SECRET_KEY`), `app.py:8` (`DEBUG`), `database.py:5`
  (caminho do banco), `database.py:76-78` (senhas de seed em texto puro),
  `controllers.py:289` (a mesma `SECRET_KEY` repetida na resposta de `/health`)

**Description:** A chave de assinatura da aplicação está literal no código-fonte e duplicada no
handler de health check. O caminho do banco e o modo debug também são literais, sem leitura de
variáveis de ambiente.

**Evidence:**
```python
app.config["SECRET_KEY"] = "minha-chave-super-secreta-123"
app.config["DEBUG"] = True
```

**Impact:** O segredo vaza junto com o repositório e permanece no histórico do Git mesmo se
removido depois; qualquer rotação exige alteração de código e novo deploy. Como a mesma chave é
devolvida por `GET /health` (F05), ela também vaza para qualquer cliente anônimo.

**Recommendation:** Criar `src/config/settings.py` lendo de variáveis de ambiente com defaults
apenas de desenvolvimento, `.env.example` versionado, `.env` no `.gitignore`, e falha rápida no
boot quando `APP_ENV=production` sem `SECRET_KEY` — playbook P2. A chave atual deve ser
considerada comprometida e rotacionada.

### F04 · [CRITICAL] Plaintext password storage `AP-05`

- **File:** `models.py:126-129`
- **Occurrences:** `database.py:31` (coluna `senha TEXT`), `database.py:75-79` (seed com senhas
  legíveis), `models.py:126-129` (gravação sem hash), `models.py:109-111` (comparação em SQL)

**Description:** Senhas são gravadas exatamente como chegam na requisição e a verificação de
login compara o texto puro dentro da própria query SQL. Não há hash, salt nem KDF em nenhum
ponto do fluxo.

**Evidence:**
```python
cursor.execute(
    "INSERT INTO usuarios (nome, email, senha, tipo) VALUES ('" +
    nome + "', '" + email + "', '" + senha + "', '" + tipo + "')"
)
```

**Impact:** Qualquer leitura da tabela — via a injeção do F01, via `POST /admin/query` (F02),
via `GET /usuarios` (F05) ou via cópia do arquivo `loja.db` — entrega credenciais utilizáveis.
Como usuários reutilizam senhas, o impacto extrapola esta aplicação.

**Recommendation:** Usar `werkzeug.security.generate_password_hash` / `check_password_hash`
(scrypt com salt por usuário) no repositório de usuários, e comparar em Python e não em SQL —
playbook P5. Hashes não podem ser convertidos: as senhas do seed serão regeradas.

### F05 · [CRITICAL] Sensitive data exposure in responses `AP-06`

- **File:** `controllers.py:285-289`
- **Occurrences:** `controllers.py:285-289` (`/health` devolve `secret_key`, `db_path`,
  `debug` e `ambiente`), `models.py:79-86` e `models.py:95-102` (mapeamento de usuário inclui
  `senha`), servidos por `GET /usuarios` (`controllers.py:128-134`) e
  `GET /usuarios/<id>` (`controllers.py:136-144`)

**Description:** O health check devolve a chave secreta da aplicação, o caminho do banco e o
flag de debug. As rotas de usuário devolvem a coluna `senha` no corpo da resposta.

**Evidence:**
```python
"db_path": "loja.db",
"debug": True,
"secret_key": "minha-chave-super-secreta-123"
```

**Impact:** `GET /health` e `GET /usuarios` são endpoints não autenticados: um `curl` anônimo
obtém a chave de assinatura da aplicação e a lista completa de e-mails com senhas em texto
puro. É o vazamento mais barato de explorar do projeto — não exige nenhum payload especial.

**Recommendation:** Serializadores com allowlist de campos públicos (nunca denylist), health
check restrito a `status` + conectividade do banco, e a mesma allowlist aplicada aos logs —
playbook P6.

### F06 · [CRITICAL] God module — `models.py` acumula quatro responsabilidades `AP-03`

- **File:** `models.py:1-314`
- **Occurrences:** `models.py:1-314`, `controllers.py:1-292`

**Description:** `models.py` não contém modelos: contém acesso a dados (19 queries), regra de
negócio (validação de estoque, cálculo de total do pedido, faixas de desconto), formatação de
resposta (montagem manual de dicionários) e orquestração multi-entidade, para os quatro
domínios do sistema — produtos, usuários, pedidos e relatórios. `controllers.py` acumula
validação, orquestração e disparo de notificações.

**Evidence:**
```python
def criar_pedido(usuario_id, itens):      # models.py:133 — SQL + regra + orquestração
    for item in itens:
        cursor.execute("SELECT * FROM produtos WHERE id = " + str(item["produto_id"]))
        if produto["estoque"] < item["quantidade"]:
            return {"erro": "Estoque insuficiente para " + produto["nome"]}
```

**Impact:** Nenhuma regra pode ser testada sem banco e sem requisição HTTP; qualquer mudança em
produtos toca o mesmo arquivo que pedidos e relatórios, com raio de impacto sobre todo o
sistema. É a violação de separação de responsabilidades que sustenta quase todos os outros
achados deste relatório.

**Recommendation:** Quebrar por responsabilidade: `models/` (repositórios por entidade),
`services/` (regras de pedido e relatório), `controllers/` (fronteira HTTP), `views/`
(blueprints declarativos), `config/`, `middlewares/` — playbook P3.

### F07 · [CRITICAL] Missing authentication and authorization `AP-07`

- **File:** `app.py:11-30`
- **Occurrences:** `app.py:47` e `app.py:59` (rotas `/admin/*`), `app.py:16`
  (`DELETE /produtos/<id>`), `app.py:15` (`PUT /produtos/<id>`), `app.py:18`
  (`GET /usuarios`), `app.py:24` (`GET /pedidos`), `app.py:26`
  (`PUT /pedidos/<id>/status`), `app.py:28` (`GET /relatorios/vendas`)

**Description:** Nenhuma rota tem verificação de autenticação ou de papel. Não existe
middleware, decorator ou checagem de token em lugar algum do projeto — e o `POST /login`
(`controllers.py:167`) sequer emite um token, apenas devolve o usuário, de modo que não haveria
o que validar.

**Evidence:**
```python
app.add_url_rule("/produtos/<int:id>", "deletar_produto", controllers.deletar_produto, methods=["DELETE"])
app.add_url_rule("/relatorios/vendas", "relatorio_vendas", controllers.relatorio_vendas, methods=["GET"])
```

**Impact:** Qualquer chamador anônimo apaga produtos, aprova pedidos, lê o faturamento da loja e
lista todos os usuários com suas senhas. O `tipo` de usuário (`admin`/`cliente`) existe no
schema mas nunca é consultado.

**Recommendation:** Middleware `require_auth` / `require_role` aplicado às rotas privilegiadas
com emissão real de token no login — playbook P7. Introduzir autenticação completa muda o
contrato dos endpoints; a Fase 3 entrega o middleware pronto e desativado por flag de
configuração, e o achado permanece **parcialmente resolvido** até a decisão do time sobre o
formato do token.

### F08 · [HIGH] Business logic outside any service layer `AP-08`

- **File:** `models.py:133-169`
- **Occurrences:** `models.py:133-169` (regra de pedido: estoque, total, baixa),
  `models.py:235-273` (faixas de desconto e ticket médio),
  `controllers.py:208-210` (disparo de e-mail/SMS/push dentro do controller),
  `controllers.py:247-250` (regra de transição de status no controller)

**Description:** As regras de negócio estão distribuídas entre a camada de dados e a de
apresentação, sem uma camada de domínio. `criar_pedido` valida estoque, soma o total e dá baixa
no meio das queries; o cálculo de desconto vive dentro da função que faz os `SELECT`s; e o
disparo de notificações acontece no controller, depois da resposta ser montada.

**Evidence:**
```python
desconto = 0
if faturamento > 10000:
    desconto = faturamento * 0.1
elif faturamento > 5000:
    desconto = faturamento * 0.05
```

**Impact:** Nenhuma dessas regras pode ser exercitada em teste unitário sem banco e sem HTTP.
Reaproveitar "criar pedido" em um worker ou em um comando de CLI exigiria duplicar a regra — e
a duplicação já começou (ver F13).

**Recommendation:** Criar `services/pedido_service.py` e `services/relatorio_service.py`
recebendo repositórios por injeção, livres de `flask`; notificações viram um
`NotificationService` chamado pelo serviço — playbook P8.

### F09 · [HIGH] Mutable global state — conexão singleton compartilhada `AP-10`

- **File:** `database.py:4-11`
- **Occurrences:** `database.py:4-5` (`db_connection`, `db_path` no escopo do módulo),
  `database.py:8-10` (`global db_connection`, `check_same_thread=False`)

**Description:** A conexão é um singleton de módulo, criado por lazy-init com `global` e
compartilhado por todas as requisições, com a verificação de thread do SQLite desligada.

**Evidence:**
```python
db_connection = None
db_path = "loja.db"

def get_db():
    global db_connection
    if db_connection is None:
        db_connection = sqlite3.connect(db_path, check_same_thread=False)
```

**Impact:** `check_same_thread=False` remove justamente a proteção que impediria uso concorrente
indevido: com o servidor multi-thread do Flask, duas requisições simultâneas compartilham
cursor e transação, e um `commit()` de uma requisição confirma a escrita parcial de outra —
exatamente o cenário do F11. O estado também vaza entre testes.

**Recommendation:** Uma classe `Database` com um context manager por requisição
(`connect → yield → commit/rollback → close`), instanciada uma vez no composition root e
injetada nos repositórios — playbook P10.

### F10 · [HIGH] Hardcoded dependencies — sem injeção `AP-11`

- **File:** `models.py:1`
- **Occurrences:** `models.py:1` + `get_db()` chamado em 15 funções,
  `controllers.py:2-3` (importa `models` e `database` como módulos globais),
  `app.py:3-4`

**Description:** Cada função obtém a conexão importando um singleton global em vez de recebê-la.
Controllers importam o módulo de models diretamente. Não existe ponto único de composição do
grafo de objetos.

**Evidence:**
```python
from database import get_db

def get_todos_produtos():
    db = get_db()
```

**Impact:** Não há costura para injetar um banco em memória ou um dublê: testar
`relatorio_vendas` exige um arquivo SQLite real e populado. A composição da aplicação está
espalhada por 15 funções em vez de viver em um `create_app()`.

**Recommendation:** Injeção por construtor em repositórios e serviços, montados em
`src/app.py::create_app()` — playbook P11.

### F11 · [HIGH] Missing transaction boundary on order creation `AP-13`

- **File:** `models.py:133-169`

**Description:** `criar_pedido` executa quatro escritas dependentes — inserir pedido, inserir
cada item, decrementar estoque — e só chama `commit()` na linha 168. Não há `rollback` em
nenhum caminho de erro, e a validação de estoque roda em um laço separado antes das escritas,
lendo o estoque em um momento e gravando em outro.

**Evidence:**
```python
    pedido_id = cursor.lastrowid
    for item in itens:
        cursor.execute("INSERT INTO itens_pedido ...")
        cursor.execute("UPDATE produtos SET estoque = estoque - ...")
    db.commit()
```

**Impact:** Uma exceção no meio do laço (produto removido entre a validação e a escrita, erro de
disco) deixa a transação pendente na conexão global compartilhada — e o próximo `commit()` de
**outra requisição** confirma esse estado parcial: pedidos sem itens, ou estoque decrementado
sem pedido. Além disso, a leitura-e-escrita não atômica permite estoque negativo sob
concorrência.

**Recommendation:** Envolver a operação inteira em uma transação explícita com rollback
automático em exceção, validando dentro da mesma transação — playbook P13.

### F12 · [HIGH] Swallowed exceptions leaking internals `AP-15`

- **File:** `controllers.py:10-12`
- **Occurrences:** 16 blocos `try/except Exception` em `controllers.py` — linhas 10, 21, 60,
  95, 108, 125, 133, 143, 164, 185, 218, 227, 234, 254, 261, 291

**Description:** Todo handler é envolvido em um `try/except Exception` que devolve
`str(e)` ao cliente com status 500, sem log estruturado e sem distinguir erro de negócio de
falha inesperada.

**Evidence:**
```python
    except Exception as e:
        print("ERRO: " + str(e))
        return jsonify({"erro": str(e)}), 500
```

**Impact:** A mensagem de exceção do SQLite chega ao cliente e revela nomes de tabelas, colunas
e fragmentos da query — reconhecimento gratuito para explorar o F01. Ao mesmo tempo, erros de
validação viram 500 em vez de 400, e falhas reais só aparecem no stdout do processo.

**Recommendation:** Hierarquia de erros de domínio (`ValidationError`, `NotFoundError`,
`BusinessRuleError`) levantada pelos serviços, com um único handler central traduzindo para
HTTP e logando o detalhe — playbook P15 + P19.

### F13 · [HIGH] Duplicated mapping and validation logic `AP-16`

- **File:** `models.py:12-21`
- **Occurrences:** mapeamento de produto idêntico em `models.py:12-21`, `models.py:31-40` e
  `models.py:304-313`; mapeamento de usuário em `models.py:79-86` e `models.py:95-102`;
  `get_pedidos_usuario` (`models.py:171-201`) e `get_todos_pedidos` (`models.py:203-233`)
  são o mesmo código com um `WHERE` a mais; validação de produto duplicada em
  `controllers.py:28-54` e `controllers.py:72-90`

**Description:** A mesma lógica aparece copiada em pares ou trios: três mapeamentos row→dict de
produto, dois de usuário, duas listagens de pedido praticamente idênticas e dois blocos de
validação de produto.

**Evidence:**
```python
# models.py:203-233 é models.py:171-201 sem o filtro por usuário
cursor.execute("SELECT * FROM pedidos")            # vs "... WHERE usuario_id = " + str(usuario_id)
```

**Impact:** As cópias já divergiram: a validação de categoria existe em `criar_produto`
(`controllers.py:52-54`) e não existe em `atualizar_produto`, então um PUT grava uma categoria
inválida que um POST rejeitaria. Toda correção precisa ser aplicada N vezes e uma será
esquecida.

**Recommendation:** Um mapeador por entidade no repositório, uma listagem parametrizada por
filtro opcional e um schema de validação por recurso reutilizado em create e update —
playbook P8/P16/P18.

### F14 · [MEDIUM] N+1 queries nas listagens de pedidos `AP-17`

- **File:** `models.py:171-201`
- **Occurrences:** `models.py:171-201` (`GET /pedidos/usuario/<id>`),
  `models.py:203-233` (`GET /pedidos`)

**Description:** Para cada pedido é feita uma query de itens e, para cada item, mais uma query
de produto — usando três cursores distintos sobre a mesma conexão.

**Evidence:**
```python
for row in rows:
    cursor2.execute("SELECT * FROM itens_pedido WHERE pedido_id = " + str(row["id"]))
    for item in itens:
        cursor3.execute("SELECT nome FROM produtos WHERE id = " + str(item["produto_id"]))
```

**Impact:** Custo `1 + N + (N × M)` queries. Com 100 pedidos de 3 itens são 401 round-trips para
montar uma resposta; o endpoint degrada linearmente e é o gargalo natural do sistema.

**Recommendation:** Um único `SELECT` com `LEFT JOIN` entre `pedidos`, `itens_pedido` e
`produtos`, agrupando em memória — playbook P17.

### F15 · [MEDIUM] No centralized error handling `AP-19`

- **File:** `controllers.py:1-292`
- **Occurrences:** 16 blocos `try/except` idênticos em `controllers.py`; nenhum
  `@app.errorhandler` em `app.py`; sem handler de 404/405

**Description:** O tratamento de erro é copiado por rota em vez de existir em um único ponto.
Uma rota nova nasce sem nenhum tratamento, e uma URL inexistente devolve o HTML padrão do Flask
em vez de JSON.

**Evidence:**
```python
    except Exception as e:
        return jsonify({"erro": str(e)}), 500        # repetido 16 vezes
```

**Impact:** O contrato de erro varia por rota e um cliente não consegue tratar falhas de forma
uniforme; `GET /rota-inexistente` responde `text/html` numa API JSON.

**Recommendation:** `middlewares/error_handler.py` com `@app.errorhandler(AppError)`,
`@app.errorhandler(Exception)` e handlers de 404/405, removendo os 16 blocos — playbook P19.

### F16 · [MEDIUM] print() como log de operação `AP-20`

- **File:** `controllers.py:208-210`
- **Occurrences:** `controllers.py:8, 11, 57, 61, 106, 161, 179, 182, 208, 209, 210, 219, 248,
  250`; `app.py:56, 83-86`

**Description:** Eventos de negócio e de erro são registrados com `print()`, sem níveis, sem
timestamp e sem possibilidade de filtro ou desligamento.

**Evidence:**
```python
print("ENVIANDO EMAIL: Pedido " + str(resultado["pedido_id"]) + " criado para usuario " + str(usuario_id))
print("Login bem-sucedido: " + email)
```

**Impact:** Não há como separar erro de informação em produção nem correlacionar requisições. Os
prints também vazam PII: `controllers.py:161` e `179` registram e-mails de usuários no stdout.
Pior, os `print` de `criar_pedido` **substituem** o envio real de notificações — a
funcionalidade não existe, só o log.

**Recommendation:** `logging` configurado no composition root, injetado como dependência, com
níveis e sem PII — playbook P20.

### F17 · [MEDIUM] Insecure production defaults `AP-21`

- **File:** `app.py:8`
- **Occurrences:** `app.py:8` (`DEBUG = True`), `app.py:9` (`CORS(app)` sem allowlist),
  `app.py:88` (`app.run(host="0.0.0.0", debug=True)`)

**Description:** Debug ligado no código, CORS liberado para qualquer origem e bind em todas as
interfaces, tudo fixo, sem depender de ambiente.

**Evidence:**
```python
app.config["DEBUG"] = True
CORS(app)
...
app.run(host="0.0.0.0", port=5000, debug=True)
```

**Impact:** O modo debug do Flask expõe o console interativo do Werkzeug — execução remota de
código para quem obtiver o PIN, que é derivável de dados do host. O CORS aberto permite que
qualquer site chame a API a partir do navegador da vítima. O bind em `0.0.0.0` expõe o servidor
de desenvolvimento na rede.

**Recommendation:** `debug`, `host`, `port` e `cors_origins` vindos de `Settings`, com `debug`
default `False` — playbook P21.

### F18 · [MEDIUM] Missing and inconsistent input validation `AP-18`

- **File:** `controllers.py:146-165`
- **Occurrences:** `controllers.py:146-165` (`criar_usuario` sem formato de e-mail, sem força de
  senha, sem checagem de e-mail duplicado), `controllers.py:64-96` (`atualizar_produto` sem a
  validação de categoria que o create tem), `controllers.py:188-203` (`criar_pedido` não valida
  a estrutura de `itens`), `controllers.py:111-126` (`preco_min`/`preco_max` convertidos com
  `float()` sem tratamento)

**Description:** A validação é manual, inline e desigual entre rotas: campos obrigatórios são
checados um a um com `if`, e regras presentes em uma rota faltam na equivalente.

**Evidence:**
```python
if not nome or not email or not senha:
    return jsonify({"erro": "Nome, email e senha são obrigatórios"}), 400
id = models.criar_usuario(nome, email, senha)     # nenhuma validação de formato ou duplicidade
```

**Impact:** É possível criar usuários com e-mail `"aaa"` e senha `"1"`, e dois usuários com o
mesmo e-mail (a coluna não é `UNIQUE`), o que torna o login ambíguo. Um `itens` malformado em
`POST /pedidos` estoura `KeyError` e vira 500 (F12). `preco_min=abc` também vira 500.

**Recommendation:** Um schema declarativo por recurso, aplicado por decorator na fronteira HTTP
e reutilizado em create/update — playbook P18.

### F19 · [MEDIUM] Unbounded collection endpoints `AP-23`

- **File:** `models.py:7`
- **Occurrences:** `models.py:7` (`GET /produtos`), `models.py:75` (`GET /usuarios`),
  `models.py:206` (`GET /pedidos`), `models.py:299` (`GET /produtos/busca`)

**Description:** As quatro listagens fazem `SELECT *` sem `LIMIT`, sem paginação e sem teto,
materializando a tabela inteira em memória a cada chamada.

**Evidence:**
```python
cursor.execute("SELECT * FROM produtos")
rows = cursor.fetchall()
```

**Impact:** O tempo de resposta e o consumo de memória crescem sem limite com o volume de dados;
combinado com o N+1 do F14, `GET /pedidos` é o endpoint que derruba o serviço primeiro.

**Recommendation:** Parâmetros `limit`/`offset` com clamp no repositório e envelope de paginação,
mantendo o default compatível com o volume atual — playbook P23.

### F20 · [LOW] Magic numbers e magic strings `AP-25`

- **File:** `models.py:256-262`
- **Occurrences:** `models.py:256-262` (limiares 10000/5000/1000 e taxas 0.1/0.05/0.02),
  `controllers.py:47-50` (2 e 200 como limites de nome), `controllers.py:52`
  (lista de categorias inline), `controllers.py:242` (lista de status inline),
  `app.py:88` (porta 5000)

**Description:** Regras de negócio expressas como literais soltos, sem nome, repetidos entre
arquivos.

**Evidence:**
```python
if faturamento > 10000:
    desconto = faturamento * 0.1
elif faturamento > 5000:
    desconto = faturamento * 0.05
```

**Impact:** O significado dos números só existe na cabeça de quem escreveu; alterar uma faixa de
desconto exige caçar literais, e a lista de status válidos pode divergir da que o banco aceita.

**Recommendation:** Constantes nomeadas junto à regra que as usa (`FAIXAS_DESCONTO`,
`STATUS_PEDIDO`, `CATEGORIAS_VALIDAS`) — playbook P24.

### F21 · [LOW] Dead code e imports não utilizados `AP-26`

- **File:** `models.py:2`
- **Occurrences:** `models.py:2` (`import sqlite3` nunca usado), `database.py:2`
  (`import os` nunca usado), `controllers.py:3` (`get_db` importado e usado só no health check)

**Description:** Imports declarados e nunca referenciados.

**Evidence:**
```python
from database import get_db
import sqlite3          # models.py:2 — nenhuma referência a sqlite3 no arquivo
```

**Impact:** Sugere ao leitor que o módulo fala com o driver diretamente quando não fala, e
polui a superfície real de dependências do arquivo.

**Recommendation:** Remover — playbook P25.

### F22 · [LOW] Poor naming `AP-27`

- **File:** `models.py:24`
- **Occurrences:** `models.py:24, 54, 65, 89` (parâmetro `id` sombreia o builtin),
  `models.py:187-193` (`cursor2`, `cursor3`), nomes de arquivo que mentem sobre o conteúdo
  (`models.py` contém repositórios + serviços; `controllers.py` contém validação + notificação)

**Description:** Identificadores genéricos e nomes de módulo que não correspondem à
responsabilidade que carregam.

**Evidence:**
```python
def get_produto_por_id(id):
    ...
    cursor2 = db.cursor()
    cursor3 = db.cursor()
```

**Impact:** `cursor2`/`cursor3` não dizem o que consultam; `id` sombreia o builtin dentro da
função. O maior custo é o nome dos arquivos: quem procura a regra de desconto não olha em
`models.py`.

**Recommendation:** `produto_id`, cursores nomeados pelo que consultam, e arquivos renomeados
para a camada que de fato implementam — playbook P26.

### F23 · [LOW] Redundant conditionals e concatenação em strings `AP-28`

- **File:** `controllers.py:17-20`
- **Occurrences:** `controllers.py:17-20` e `controllers.py:139-142` (`if x: return A else:
  return B` onde um retorno direto basta), `models.py:244-245`
  (`if faturamento is None: faturamento = 0`), `controllers.py:200`
  (`if not itens or len(itens) == 0`), concatenação `"..." + str(x)` em vez de f-string em
  todos os `print` e mensagens de erro

**Description:** Condicionais verbosos e construção de string por concatenação com `str()`.

**Evidence:**
```python
if not itens or len(itens) == 0:      # len(itens) == 0 é redundante com not itens
```

**Impact:** Ruído de leitura; o `len(...) == 0` redundante sugere ao leitor que `itens` poderia
ser algo cuja verdade difere do tamanho, o que não é o caso.

**Recommendation:** Guard clauses, `or 0`, e f-strings — playbook P27.

## Deprecated API Sweep `AP-29`

Varredura executada contra Python 3.10, Flask 3.1.1 e flask-cors 5.0.1.

| API in use | File:line | Status | Modern replacement |
|---|---|---|---|
| — | — | — | — |

**No deprecated APIs detected for Python 3.10 / Flask 3.1.1.** As tabelas de Python (`datetime.utcnow`,
`hashlib.md5`, `imp`/`distutils`), de Flask (`before_first_request`, `flask.json.JSONEncoder`,
`flask.Markup`, `Flask.__version__`) e de SQLAlchemy não têm ocorrência neste projeto — ele usa
`sqlite3` puro e uma API de Flask atual. Observações que **não** são deprecações e por isso não
entram como achado aqui: `check_same_thread=False` é uma opção suportada (reportada em F09 como
estado global) e o armazenamento de senha em texto puro é F04, não uso de API obsoleta.

## Refactoring Plan (preview of Phase 3)

Target structure:

```
src/
├── config/settings.py              # env-driven, sem segredo literal
├── infrastructure/
│   ├── database.py                 # Database + context manager transacional
│   └── logging.py
├── models/
│   ├── entities.py                 # Produto, Usuario, Pedido, ItemPedido
│   ├── produto_repository.py
│   ├── usuario_repository.py
│   └── pedido_repository.py
├── services/
│   ├── produto_service.py
│   ├── usuario_service.py
│   ├── pedido_service.py
│   ├── relatorio_service.py
│   └── notification_service.py
├── controllers/
│   ├── produto_controller.py
│   ├── usuario_controller.py
│   ├── pedido_controller.py
│   └── system_controller.py
├── views/
│   ├── produto_routes.py           # blueprints declarativos
│   ├── usuario_routes.py
│   ├── pedido_routes.py
│   ├── system_routes.py
│   ├── schemas.py                  # validação declarativa
│   └── responses.py                # envelope consistente
├── middlewares/
│   ├── error_handler.py
│   └── auth.py
├── errors.py
└── app.py                          # create_app() — composition root
run.py                              # entry point
```

| Step | Action | Resolves |
|---|---|---|
| 1 | Extrair `Settings` lendo variáveis de ambiente; `.env.example`; remover literais | F03, F17 |
| 2 | `Database` com context manager transacional, injetado; fim do singleton global | F09, F11 |
| 3 | Repositórios por entidade com statements parametrizados e mapeamento único | F01, F13, F14, F19 |
| 4 | Hash de senha e serializadores com allowlist | F04, F05 |
| 5 | Camada de serviços com as regras de pedido, desconto e notificação | F06, F08, F16 |
| 6 | Controllers reduzidos a parse→delegate→respond; blueprints declarativos | F06, F10 |
| 7 | Erros de domínio + handler central; remoção dos 16 `try/except` | F12, F15 |
| 8 | Schemas de validação por recurso | F18 |
| 9 | Middleware de auth aplicado às rotas privilegiadas (flag de config) | F07 |
| 10 | Remoção de `/admin/query` e `/admin/reset-db`; constantes nomeadas; limpeza | F02, F20, F21, F22, F23 |

**Behavioral contract to preserve:** 19 endpoints —
`GET /`, `GET /health`,
`GET /produtos`, `GET /produtos/busca`, `GET /produtos/<id>`, `POST /produtos`,
`PUT /produtos/<id>`, `DELETE /produtos/<id>`,
`GET /usuarios`, `GET /usuarios/<id>`, `POST /usuarios`, `POST /login`,
`POST /pedidos`, `GET /pedidos`, `GET /pedidos/usuario/<usuario_id>`,
`PUT /pedidos/<pedido_id>/status`,
`GET /relatorios/vendas`,
`POST /admin/reset-db`, `POST /admin/query`.

**Endpoints proposed for removal:** `POST /admin/query` e `POST /admin/reset-db` (F02) — não há
forma segura de mantê-los; a limpeza de base passa a ser um script de CLI com checagem de
ambiente. Restam 17 endpoints.

================================
Total: 23 findings
================================

Phase 2 complete. Proceed with refactoring (Phase 3)? [y/n]
