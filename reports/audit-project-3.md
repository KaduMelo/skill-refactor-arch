```
================================
PHASE 1: PROJECT ANALYSIS
================================
Language:      Python 3.10
Framework:     Flask 3.0.0 (Blueprints)
Dependencies:  flask-sqlalchemy 3.1.1, flask-cors 4.0.0, marshmallow 3.20.1 (declarada,
               nunca importada), requests 2.31.0 (idem), python-dotenv 1.0.0 (idem)
Domain:        Task Manager / gestão de tarefas (tasks, users, categories) — CRUD de
               tarefas com atribuição a usuários e categorias, busca, estatísticas,
               login e relatórios de produtividade
Architecture:  Parcialmente organizada — existem `models/`, `routes/`, `services/` e
               `utils/`, mas as rotas acessam o ORM diretamente e concentram a regra de
               negócio; `services/` e `utils/` nunca são chamados (camadas decorativas)
Source files:  15 files analyzed (~1158 lines)
DB tables:     tasks, users, categories
Entry point:   app.py
Endpoints:     22 routes
================================
```

================================
ARCHITECTURE AUDIT REPORT
================================
Project: task-manager-api
Stack:   Python 3.10 + Flask 3.0.0 + Flask-SQLAlchemy 3.1.1
Files:   15 analyzed | ~1158 lines of code
Date:    2026-08-03

## Summary

| Severity | Count |
|---|---|
| CRITICAL | 4 |
| HIGH     | 6 |
| MEDIUM   | 7 |
| LOW      | 4 |
| **Total**| **21** |

Este é o projeto mais organizado dos três — e é justamente por isso que o achado central é
diferente: **a estrutura de pastas simula uma arquitetura em camadas que não existe de fato**.
`services/notification_service.py` nunca é importado por ninguém, `utils/helpers.py` tem duas
funções importadas e nenhuma chamada, e os métodos de domínio dos models (`Task.is_overdue`,
`Task.validate_status`, `User.is_admin`) nunca são invocados. Toda a lógica que essas camadas
deveriam conter está copiada inline dentro dos blueprints: a regra de "tarefa atrasada" aparece
reescrita seis vezes em três arquivos, sempre com o mesmo aninhamento de quatro níveis. Do lado
de segurança, senhas usam MD5 sem salt e o hash é devolvido no corpo da resposta de `POST
/login`, `GET /users` e `GET /users/<id>`. A Fase 3 precisa dar conteúdo às camadas que já
existem — repositórios, serviços e controllers reais — em vez de criar uma estrutura nova.

## Findings

### F01 · [CRITICAL] Password hashing com MD5 sem salt `AP-05`

- **File:** `models/user.py:27-32`
- **Occurrences:** `models/user.py:29` (gravação), `models/user.py:32` (verificação),
  `seed.py:19, 26, 33` (senhas de 4 caracteres no seed)

**Description:** `set_password` grava `md5(senha)` sem salt e `check_password` compara os
digests com `==`. MD5 é um hash de propósito geral, projetado para ser rápido — exatamente o
oposto do que se quer em uma função de derivação de senha.

**Evidence:**
```python
def set_password(self, pwd):
    self.password = hashlib.md5(pwd.encode()).hexdigest()

def check_password(self, pwd):
    return self.password == hashlib.md5(pwd.encode()).hexdigest()
```

**Impact:** Sem salt, o digest é diretamente pesquisável em rainbow tables públicas: o hash da
senha `'1234'` do seed é `81dc9bdb52d04dc20036dbd8313ed055`, um dos valores mais catalogados da
internet. Uma GPU comum testa bilhões de MD5 por segundo, então mesmo senhas fortes caem em
tempo viável. Combinado com F02 — que devolve o hash na resposta HTTP — não é sequer preciso
acessar o banco para obtê-lo.

**Recommendation:** `werkzeug.security.generate_password_hash` / `check_password_hash` (scrypt
com salt por usuário), com comparação em tempo constante — playbook P5. Os digests MD5 atuais
não são convertíveis; como o projeto tem `seed.py`, basta regerar.

### F02 · [CRITICAL] Hash de senha exposto nas respostas da API `AP-06`

- **File:** `models/user.py:16-25`
- **Occurrences:** `models/user.py:21` (`to_dict` inclui `password`), servido por
  `user_routes.py:33` (`GET /users/<id>`), `user_routes.py:85-86` (`POST /users`),
  `user_routes.py:129` (`PUT /users/<id>`), `user_routes.py:209` (`POST /login`),
  `report_routes.py:140-141` (relatório por usuário devolve dados do usuário)

**Description:** O serializador padrão de `User` inclui a coluna `password` — o digest MD5 — e
esse serializador é usado em todas as respostas que envolvem usuários, inclusive na resposta de
login bem-sucedido.

**Evidence:**
```python
return {
    'id': self.id,
    'name': self.name,
    'email': self.email,
    'password': self.password,
    ...
```

**Impact:** `GET /users` é público e devolve, para todos os usuários cadastrados, e-mail e hash
de senha. Como o hash é MD5 sem salt (F01), qualquer chamador anônimo obtém em uma requisição o
material necessário para quebrar todas as contas do sistema offline. É o par de achados mais
grave do projeto: um cria credenciais frágeis, o outro as publica.

**Recommendation:** Serializador com allowlist de campos públicos, nunca denylist — o campo de
credencial deve ser impossível de vazar por esquecimento — playbook P6.

### F03 · [CRITICAL] Hardcoded secrets `AP-02`

- **File:** `app.py:13`
- **Occurrences:** `app.py:13` (`SECRET_KEY = 'super-secret-key-123'`), `app.py:11`
  (URI do banco), `services/notification_service.py:7-10` (host, porta, usuário e senha SMTP)

**Description:** A chave de assinatura da aplicação e as credenciais do servidor de e-mail estão
literais no código. `python-dotenv` está declarado em `requirements.txt:6` mas nunca é
importado — a intenção de externalizar a configuração existe, mas não foi implementada.

**Evidence:**
```python
app.config['SECRET_KEY'] = 'super-secret-key-123'
...
self.email_user = 'taskmanager@gmail.com'
self.email_password = 'senha123'
```

**Impact:** Os segredos vazam com o repositório e permanecem no histórico do Git após qualquer
remoção. A credencial SMTP permite envio de e-mail em nome do domínio — vetor de phishing com
remetente legítimo.

**Recommendation:** `src/config/settings.py` com `python-dotenv` (já disponível), `.env.example`
versionado, `.env` no `.gitignore` e falha rápida em produção sem `SECRET_KEY` — playbook P2.
Rotacionar as credenciais expostas.

### F04 · [CRITICAL] Autenticação inexistente e token não verificável `AP-07`

- **File:** `routes/user_routes.py:207-211`
- **Occurrences:** `user_routes.py:210` (token falso), e as 22 rotas do projeto sem verificação —
  destaque para `user_routes.py:134` (`DELETE /users/<id>`), `user_routes.py:92`
  (`PUT /users/<id>`, que permite alterar o próprio `role` para `admin`),
  `report_routes.py:12` (`GET /reports/summary`), `task_routes.py:225`
  (`DELETE /tasks/<id>`)

**Description:** O login devolve um "token" que é a concatenação de uma string fixa com o id do
usuário. Não há assinatura, expiração nem qualquer mecanismo de verificação — e nenhuma rota
verifica token algum. O campo `role` existe e é validado na escrita, mas nunca é consultado para
autorizar nada; `User.is_admin()` (`models/user.py:34`) nunca é chamado.

**Evidence:**
```python
return jsonify({
    'message': 'Login realizado com sucesso',
    'user': user.to_dict(),
    'token': 'fake-jwt-token-' + str(user.id)
}), 200
```

**Impact:** O token é adivinhável por qualquer um (`fake-jwt-token-1`) e, ainda assim,
irrelevante — nenhuma rota o exige. Qualquer chamador anônimo apaga usuários e tarefas, lê o
relatório de produtividade de toda a equipe e se promove a `admin` via `PUT /users/<id>`. A
verificação de `active` no login (`user_routes.py:204`) é contornável simplesmente não fazendo
login.

**Recommendation:** Emissão de JWT assinado com a `SECRET_KEY` de configuração e middleware
`require_auth` / `require_role` nas rotas privilegiadas — playbook P7. Ativar a exigência muda o
contrato dos 22 endpoints; a Fase 3 entrega o middleware funcional atrás de flag de
configuração, e o achado permanece **parcialmente resolvido** até a decisão do time.

### F05 · [HIGH] Camadas decorativas — `services/`, `utils/` e métodos de domínio nunca usados `AP-11` `AP-26`

- **File:** `services/notification_service.py:1-48`
- **Occurrences:** `services/notification_service.py:1-48` (nenhum import em todo o projeto),
  `utils/helpers.py:1-116` (só `format_date` e `calculate_percentage` são importados —
  `report_routes.py:7` — e nenhuma das duas é chamada), `models/task.py:38-60`
  (`validate_status`, `validate_priority`, `is_overdue` nunca chamados),
  `models/user.py:34-38` (`is_admin` nunca chamado)

**Description:** A estrutura de diretórios sugere uma arquitetura em camadas, mas as camadas
estão vazias de uso. O `NotificationService` completo (48 linhas) não é importado por nenhum
arquivo. `utils/helpers.py` tem 116 linhas, incluindo um validador completo de tarefa
(`process_task_data`, linhas 57-108) e sete constantes de domínio (linhas 110-116) — nada disso
é chamado. Os métodos de domínio dos models também não.

**Evidence:**
```python
# utils/helpers.py:110-116 — constantes definidas e nunca importadas
VALID_STATUSES = ['pending', 'in_progress', 'done', 'cancelled']
MAX_TITLE_LENGTH = 200
MIN_TITLE_LENGTH = 3
```
```python
# routes/task_routes.py:110 — a mesma lista, escrita à mão, na rota
if status not in ['pending', 'in_progress', 'done', 'cancelled']:
```

**Impact:** É o pior dos dois mundos: o leitor confia na estrutura e procura a regra em
`services/`, onde ela não está, enquanto a versão que realmente roda está copiada nas rotas.
Manutenção feita "no lugar certo" não tem efeito nenhum no comportamento da aplicação. Também
explica por que a regra de atrasada divergiu (F07): a versão canônica em `Task.is_overdue`
existe e é ignorada.

**Recommendation:** Dar conteúdo às camadas em vez de criar outras: `services/` recebe as regras
que hoje estão nas rotas, os métodos de domínio dos models passam a ser a única implementação, e
`utils/helpers.py` é reduzido ao que é de fato usado — playbook P3 + P16 + P25.

### F06 · [HIGH] Acesso a dados na camada de apresentação `AP-09`

- **File:** `routes/report_routes.py:15-68`
- **Occurrences:** 46 chamadas ao ORM dentro de `routes/` — `task_routes.py:14, 42, 51, 67,
  117, 122, 158, 188, 195, 226, 247, 258, 261, 264, 266, 275-281, 283`;
  `user_routes.py:13, 29, 35, 67, 94, 109, 136, 140, 156, 159, 197`;
  `report_routes.py:15-17, 19-22, 24-28, 30, 46, 48, 53, 56, 109, 159, 163, 192, 213`

**Description:** Os blueprints consultam o ORM diretamente. Não existe repositório nem serviço
entre a rota e o banco: `summary_report` (`report_routes.py:12-101`) executa sozinho 17 queries
distintas dentro do handler HTTP.

**Evidence:**
```python
@report_bp.route('/reports/summary', methods=['GET'])
def summary_report():
    total_tasks = Task.query.count()
    total_users = User.query.count()
    ...
    p1 = Task.query.filter_by(priority=1).count()
```

**Impact:** As rotas estão acopladas ao schema: renomear uma coluna obriga a editar os três
arquivos de rota. Nenhuma consulta pode ser reaproveitada, cacheada ou testada sem subir o
Flask, e a mesma agregação é reescrita em `task_stats` e em `summary_report` com resultados
sutilmente diferentes.

**Recommendation:** `models/*_repository.py` concentrando as consultas, chamados por serviços;
as rotas passam a mapear URL → método de controller — playbook P9.

### F07 · [HIGH] Regra de "tarefa atrasada" duplicada seis vezes `AP-16`

- **File:** `routes/task_routes.py:30-39`
- **Occurrences:** `task_routes.py:30-39`, `task_routes.py:71-80`, `task_routes.py:283-287`,
  `user_routes.py:171-180`, `report_routes.py:34-43`, `report_routes.py:132-135` — e a versão
  canônica não usada em `models/task.py:50-60`

**Description:** A definição de "tarefa atrasada" (tem `due_date`, já passou, e o status não é
terminal) está reescrita seis vezes, sempre com o mesmo aninhamento de quatro níveis de `if`,
enquanto o método `Task.is_overdue()` implementa exatamente a mesma regra e nunca é chamado.

**Evidence:**
```python
if t.due_date:
    if t.due_date < datetime.utcnow():
        if t.status != 'done' and t.status != 'cancelled':
            task_data['overdue'] = True
```

**Impact:** Sete implementações da mesma regra é garantia de divergência. Uma mudança de política
— por exemplo, considerar `in_progress` como não atrasada, ou usar fuso do usuário — precisa ser
aplicada em seis lugares, e o sétimo (o model) continuará mentindo. A migração de
`datetime.utcnow()` (F16) também precisa acertar as seis cópias simultaneamente, sob pena de
`GET /tasks` e `GET /reports/summary` discordarem sobre quais tarefas estão atrasadas.

**Recommendation:** `Task.is_overdue()` como única implementação, chamada por todos os
consumidores; deletar as seis cópias e confirmar com `grep` — playbook P16.

### F08 · [HIGH] Regra de negócio dentro dos route handlers `AP-08`

- **File:** `routes/report_routes.py:12-101`
- **Occurrences:** `report_routes.py:12-101` (90 linhas: agregação, cálculo de atraso, taxa de
  conclusão e produtividade por usuário), `report_routes.py:103-155`,
  `task_routes.py:273-299` (estatísticas), `task_routes.py:85-154` (criação com validação,
  parsing de data e serialização de tags)

**Description:** Os handlers concentram a regra de negócio. `summary_report` tem 90 linhas e
mistura 17 queries, três laços de agregação e a montagem do JSON final. O cálculo de taxa de
conclusão aparece com a mesma fórmula em três handlers diferentes.

**Evidence:**
```python
'completion_rate': round((completed / total) * 100, 2) if total > 0 else 0
```
*(`report_routes.py:67`, `report_routes.py:151`, `task_routes.py:296` — e existe
`calculate_percentage` em `utils/helpers.py:14`, importada em `report_routes.py:7` e nunca
chamada.)*

**Impact:** Nenhum relatório pode ser gerado fora de uma requisição HTTP — nem por um agendador,
nem por um comando de CLI, nem em teste unitário. E a fórmula duplicada convive com a função
utilitária correta, importada e ignorada, o que torna qualquer correção incompleta por
construção.

**Recommendation:** `services/report_service.py`, `services/task_service.py` e
`services/user_service.py` recebendo repositórios por injeção, sem importar `flask` —
playbook P8.

### F09 · [HIGH] Exceções engolidas com `except:` nu `AP-15`

- **File:** `routes/task_routes.py:62-63`
- **Occurrences:** `task_routes.py:62, 137, 204, 236`; `user_routes.py:130, 149`;
  `report_routes.py:186, 207, 221`; `utils/helpers.py:46, 49, 88` — 12 ocorrências

**Description:** Doze blocos usam `except:` nu, sem tipo de exceção, sem log e sem re-raise,
devolvendo uma mensagem genérica.

**Evidence:**
```python
        return jsonify(result), 200
    except:
        return jsonify({'error': 'Erro interno'}), 500
```

**Impact:** `except:` captura também `KeyboardInterrupt` e `SystemExit`, ou seja, o handler
interfere no desligamento do processo. Nenhum detalhe é registrado: `GET /tasks` pode falhar
sistematicamente em produção e a única evidência será um 500 genérico, sem stack trace, sem
nome de exceção, sem linha. É o achado que torna todos os outros mais caros de diagnosticar.

**Recommendation:** Hierarquia de erros de domínio levantada pelos serviços + handler central que
loga com `exc_info=True` e traduz para HTTP; nenhum `try/except` por rota — playbook P15 + P19.

### F10 · [HIGH] Dependências fixas — sem injeção `AP-11`

- **File:** `database.py:1-3`
- **Occurrences:** `database.py:3` (`db` global), importado em `app.py:3`, `models/task.py:1`,
  `models/user.py:1`, `models/category.py:1`, `routes/task_routes.py:2`,
  `routes/user_routes.py:2`, `routes/report_routes.py:2`;
  `services/notification_service.py:15` (instancia `smtplib.SMTP` internamente)

**Description:** Tudo depende do objeto `db` global importado do módulo. O `NotificationService`
constrói sua própria conexão SMTP dentro do método, sem receber um cliente por parâmetro. Não
existe `create_app()`: o `app` é criado no escopo do módulo (`app.py:9`) e as extensões são
ligadas na importação.

**Evidence:**
```python
def send_email(self, to, subject, body):
    server = smtplib.SMTP(self.email_host, self.email_port)
    server.starttls()
    server.login(self.email_user, self.email_password)
```

**Impact:** Não há costura para dublês: testar `send_email` abre uma conexão real com o Gmail;
testar qualquer rota exige o banco global. Como o app é construído na importação
(`app.py:30-31` roda `db.create_all()` como efeito colateral de `import app`), não é possível
instanciar duas configurações no mesmo processo — e `seed.py:2` depende justamente desse efeito
colateral.

**Recommendation:** Factory `create_app(settings)` como composition root, repositórios e serviços
recebendo suas dependências por construtor, cliente SMTP injetado — playbook P11.

### F11 · [MEDIUM] N+1 queries `AP-17`

- **File:** `routes/task_routes.py:41-57`
- **Occurrences:** `task_routes.py:41-57` (uma query de usuário e uma de categoria **por
  tarefa** em `GET /tasks`), `user_routes.py:22` (`len(u.tasks)` dispara lazy load por usuário),
  `report_routes.py:56` (uma query de tarefas por usuário),
  `report_routes.py:163` (um `count` por categoria), `user_routes.py:35-38`

**Description:** Listagens carregam relacionamentos com uma query por item, em vez de usar join
ou eager loading.

**Evidence:**
```python
for t in tasks:
    if t.user_id:
        user = User.query.get(t.user_id)
    if t.category_id:
        cat = Category.query.get(t.category_id)
```

**Impact:** `GET /tasks` custa `1 + 2N` queries — 201 round-trips para 100 tarefas.
`GET /reports/summary` combina 17 queries fixas com mais uma por usuário. O tempo de resposta
cresce linearmente com o volume, e é o primeiro limite prático do serviço.

**Recommendation:** `selectinload(Task.user)` / `selectinload(Task.category)` na consulta do
repositório, ou join explícito — playbook P17.

### F12 · [MEDIUM] Agregação feita em Python em vez de SQL `AP-24`

- **File:** `routes/report_routes.py:19-43`
- **Occurrences:** `report_routes.py:19-28` (nove `count()` separados que caberiam em dois
  `GROUP BY`), `report_routes.py:30-43` (carrega **todas** as tarefas para contar atrasadas),
  `task_routes.py:275-287` (mesmo padrão), `report_routes.py:53-68`

**Description:** Contagens e somas são calculadas iterando resultados em Python. `summary_report`
executa nove `COUNT` distintos e depois materializa a tabela inteira de tarefas só para contar
as atrasadas.

**Evidence:**
```python
all_tasks = Task.query.all()
overdue_count = 0
for t in all_tasks:
    if t.due_date:
        if t.due_date < datetime.utcnow():
```

**Impact:** A tabela inteira de tarefas é carregada em memória a cada chamada do relatório —
custo proporcional ao total de registros, não ao resultado. Com centenas de milhares de tarefas
o endpoint deixa de responder por consumo de memória.

**Recommendation:** `GROUP BY` para as contagens por status e prioridade e um `WHERE` com as
condições de atraso direto no SQL — playbook P17.

### F13 · [MEDIUM] Validação duplicada e inconsistente entre create e update `AP-18` `AP-16`

- **File:** `routes/task_routes.py:96-124`
- **Occurrences:** `task_routes.py:96-124` vs `task_routes.py:166-198` (mesmas regras
  reescritas), `user_routes.py:54-72` vs `user_routes.py:102-125`,
  `utils/helpers.py:57-108` (`process_task_data`, um validador completo que ninguém chama)

**Description:** Cada handler valida manualmente com uma sequência de `if`, e create e update
repetem as mesmas regras com implementações separadas — enquanto existe um validador pronto e
não utilizado em `utils/helpers.py`.

**Evidence:**
```python
# task_routes.py:96 (create)                    # task_routes.py:167 (update)
if len(title) < 3:                              if len(data['title']) < 3:
    return jsonify({'error': 'Título muito curto'}), 400
```

**Impact:** As cópias já divergiram: `POST /tasks` valida `priority` entre 1 e 5 aceitando
apenas `int`, enquanto `PUT /tasks/<id>` compara `data['priority'] < 1` sem converter tipo — um
`"priority": "abc"` no PUT lança `TypeError` e vira 500 em vez de 400. `POST /tasks` também
exige `title` obrigatório e o PUT não, o que é correto, mas nada disso está declarado em lugar
nenhum: a regra só existe na sequência de `if`.

**Recommendation:** Um schema por recurso (marshmallow já está em `requirements.txt`), reutilizado
em create e update com `partial=True` — playbook P18.

### F14 · [MEDIUM] Sem tratamento de erro centralizado `AP-19`

- **File:** `app.py:1-34`
- **Occurrences:** nenhum `@app.errorhandler` em `app.py`; 12 `try/except` por rota
  (ver F09); sem handler de 404/405

**Description:** Não existe handler global de erro na aplicação. Cada rota trata o que lembra de
tratar, e rotas que não tratam (`get_users`, `get_user`, `search_tasks`, `task_stats`,
`summary_report`, `user_report`, `get_categories`) propagam a exceção para o Flask.

**Evidence:**
```python
app.register_blueprint(task_bp)
app.register_blueprint(user_bp)
app.register_blueprint(report_bp)
# nenhum errorhandler registrado
```

**Impact:** Com `debug=True` (F17), uma exceção em `GET /tasks/search` devolve ao cliente a
página de debug do Werkzeug com o código-fonte e o traceback completo. Uma URL inexistente
devolve HTML numa API JSON. E o contrato de erro varia por rota: `{'error': ...}` em algumas,
página HTML em outras.

**Recommendation:** `middlewares/error_handler.py` com handlers para `AppError`, `Exception`,
404 e 405, registrados na factory — playbook P19.

### F15 · [MEDIUM] `print()` como log de operação `AP-20`

- **File:** `routes/task_routes.py:149`
- **Occurrences:** `task_routes.py:149, 153, 219, 234`; `user_routes.py:83, 89, 147`;
  `utils/helpers.py:39, 41`; `services/notification_service.py:21, 24` — 17 ocorrências no
  código de aplicação

**Description:** Eventos de negócio e mensagens de erro são emitidos com `print()`, sem nível,
timestamp ou destino configurável.

**Evidence:**
```python
print(f"Usuário criado: {user.id} - {user.name}")
...
print(f"Erro ao criar task: {str(e)}")
```

**Impact:** Erro e informação vão para o mesmo stream sem distinção, impossibilitando alerta por
severidade. `user_routes.py:83` registra nome de usuário no stdout — PII em log sem controle de
retenção.

**Recommendation:** `logging` configurado na factory e injetado; níveis adequados; sem PII —
playbook P20.

### F16 · [MEDIUM] Sem integridade referencial na exclusão de categoria `AP-14`

- **File:** `routes/report_routes.py:211-223`
- **Occurrences:** `report_routes.py:211-223` (exclusão sem tratar tarefas),
  `models/task.py:14` (FK sem `ondelete`), `models/task.py:13` (idem para `user_id`);
  compare com `user_routes.py:140-142`, que **apaga** as tarefas do usuário

**Description:** `DELETE /categories/<id>` remove a categoria sem tocar nas tarefas que a
referenciam. As FKs em `models/task.py` não declaram `ondelete`, e o comportamento entre as duas
exclusões do sistema é contraditório: apagar um usuário apaga suas tarefas, apagar uma categoria
deixa as tarefas órfãs.

**Evidence:**
```python
    try:
        db.session.delete(cat)
        db.session.commit()
        return jsonify({'message': 'Categoria deletada'}), 200
```

**Impact:** As tarefas ficam com `category_id` apontando para uma linha inexistente. Em
`GET /tasks` (`task_routes.py:50-57`) isso vira `category_name: null` silenciosamente, e o
`task_count` por categoria do relatório passa a não fechar com o total de tarefas. Do outro
lado, apagar um usuário destrói o histórico de tarefas sem confirmação — perda de dados
provavelmente não intencional.

**Recommendation:** Definir a política explicitamente por relacionamento (`ondelete='SET NULL'`
para categoria, `ondelete='RESTRICT'` ou soft delete para usuário) e aplicá-la no repositório
dentro de transação — playbook P14.

### F17 · [MEDIUM] Defaults inseguros de produção `AP-21`

- **File:** `app.py:34`
- **Occurrences:** `app.py:34` (`debug=True`, `host='0.0.0.0'`), `app.py:15`
  (`CORS(app)` sem allowlist), `app.py:30-31` (`db.create_all()` na importação)

**Description:** Debug ligado, CORS liberado para qualquer origem e criação de schema como efeito
colateral da importação do módulo.

**Evidence:**
```python
CORS(app)
...
with app.app_context():
    db.create_all()

if __name__ == '__main__':
    app.run(debug=True, host='0.0.0.0', port=5000)
```

**Impact:** O modo debug expõe o console interativo do Werkzeug — execução remota de código para
quem obtiver o PIN — e, junto com F14, entrega o traceback a qualquer cliente. O CORS aberto
permite que qualquer site chame a API pelo navegador da vítima. `db.create_all()` na importação
faz com que qualquer `import app` (inclusive `seed.py`) escreva no disco.

**Recommendation:** `Settings` com `debug` default `False`, `cors_origins` explícito, e migração
de schema fora da importação — playbook P21.

### F18 · [MEDIUM] Endpoints de coleção sem paginação `AP-23`

- **File:** `routes/task_routes.py:14`
- **Occurrences:** `task_routes.py:14` (`GET /tasks`), `task_routes.py:266`
  (`GET /tasks/search`), `user_routes.py:13` (`GET /users`), `user_routes.py:159`
  (`GET /users/<id>/tasks`), `report_routes.py:30` e `report_routes.py:159`

**Description:** Todas as listagens usam `.all()` sem `limit`/`offset` e devolvem o conjunto
completo.

**Evidence:**
```python
tasks = Task.query.all()
```

**Impact:** Resposta e memória crescem sem limite; combinado com o N+1 do F11, `GET /tasks` é o
endpoint que degrada primeiro. `seed.py` cria 10 tarefas, então o problema é invisível hoje e
aparece só em produção.

**Recommendation:** `limit`/`offset` com clamp no repositório, mantendo default compatível —
playbook P23.

### F19 · [LOW] Magic numbers e magic strings `AP-25`

- **File:** `routes/task_routes.py:110-114`
- **Occurrences:** lista de status inline em `task_routes.py:110`, `task_routes.py:177`,
  `task_routes.py:32`, `task_routes.py:73`, `task_routes.py:286`, `user_routes.py:173`,
  `report_routes.py:36`, `report_routes.py:134`, `models/task.py:39`, `models/task.py:53`;
  limites `3`/`200` em `task_routes.py:96-100` e `167-170`; `1`/`5` em `task_routes.py:113` e
  `182`; `4` em `user_routes.py:64` e `115`; roles em `user_routes.py:71` e `120`;
  `'#000000'` em `report_routes.py:180` e `models/category.py:10`

**Description:** Valores de domínio escritos como literais soltos e repetidos — apesar de
`utils/helpers.py:110-116` já definir `VALID_STATUSES`, `VALID_ROLES`, `MAX_TITLE_LENGTH`,
`MIN_TITLE_LENGTH`, `MIN_PASSWORD_LENGTH`, `DEFAULT_PRIORITY` e `DEFAULT_COLOR`.

**Evidence:**
```python
if status not in ['pending', 'in_progress', 'done', 'cancelled']:
```

**Impact:** A lista de status válidos aparece dez vezes; incluir um novo status exige alterar
todas, e as constantes que existem para isso continuarão desatualizadas.

**Recommendation:** Constantes (ou `Enum`) junto ao model, importadas por serviços e schemas —
playbook P24.

### F20 · [LOW] Imports não utilizados e código morto `AP-26`

- **File:** `routes/task_routes.py:7`
- **Occurrences:** `task_routes.py:7` (`json, os, sys, time` — nenhum usado),
  `app.py:7` (`os, sys, json` não usados), `user_routes.py:6` (`hashlib, json` não usados),
  `report_routes.py:8` (`json`), `report_routes.py:7` (`format_date`,
  `calculate_percentage` importados e nunca chamados), `utils/helpers.py:2-7`
  (`os, json, sys, math, hashlib` não usados), `models/task.py:3` (`json`);
  `requirements.txt:4-6` (`marshmallow`, `requests`, `python-dotenv` declaradas e nunca
  importadas)

**Description:** Imports declarados e nunca referenciados em quase todos os arquivos, além de
três dependências no manifesto que o código nunca usa.

**Evidence:**
```python
import json, os, sys, time        # routes/task_routes.py:7 — nenhum é usado no arquivo
```

**Impact:** Esconde a superfície real de dependências: `requirements.txt` sugere que o projeto
valida com marshmallow, faz chamadas HTTP e carrega `.env` — nada disso acontece. Instalar e
auditar três dependências desnecessárias é custo puro.

**Recommendation:** Remover os imports; manter `marshmallow` e `python-dotenv` no manifesto
apenas porque a Fase 3 passará a usá-los de fato (F13, F03), e remover `requests` —
playbook P25.

### F21 · [LOW] Condicionais redundantes e verbosos `AP-28`

- **File:** `models/user.py:34-38`
- **Occurrences:** `models/user.py:34-38` e `models/task.py:38-48` (`if x: return True else:
  return False`), `models/task.py:50-60` e as seis cópias do F07 (aninhamento quádruplo para um
  booleano), `task_routes.py:287` e `report_routes.py:37, 60-61, 121-135`
  (`x = x + 1`), `task_routes.py:141` e `task_routes.py:210` (`type(tags) == list`)

**Description:** Predicados simples expressos com ramificação explícita, incremento manual e
comparação de tipo com `==`.

**Evidence:**
```python
def is_admin(self):
    if self.role == 'admin':
        return True
    else:
        return False
```

**Impact:** `type(x) == list` falha para subclasses de `list`, onde `isinstance` funcionaria — é
o único caso aqui com risco real de comportamento. O resto é ruído que multiplica o custo de
manter as seis cópias do F07.

**Recommendation:** Retorno direto do predicado, `+=`, `isinstance` e guard clauses —
playbook P27.

## Deprecated API Sweep `AP-29`

Varredura executada contra Python 3.10, Flask 3.0.0, Flask-SQLAlchemy 3.1.1 (SQLAlchemy 2.x).
**Severidade elevada a HIGH** para as duas primeiras linhas: `datetime.utcnow()` está formalmente
deprecada desde Python 3.12 e o projeto roda com uma versão que ainda a aceita, mas a migração
altera a semântica de fuso; e a Legacy Query API não tem data de remoção anunciada, porém já é
desencorajada em SQLAlchemy 2.x.

| API in use | File:line | Status | Modern replacement |
|---|---|---|---|
| `datetime.utcnow()` — 18 ocorrências | `models/task.py:15, 16, 52`; `models/user.py:14`; `routes/task_routes.py:31, 72, 215, 285`; `routes/user_routes.py:172`; `routes/report_routes.py:35, 42, 45, 71, 133`; `utils/helpers.py:38`; `services/notification_service.py:35`; `seed.py:66, 67, 69, 70, 74` | Deprecada no Python 3.12 | `datetime.now(timezone.utc)` — atenção: retorna *aware*, e comparar com os valores *naive* já gravados no banco lança `TypeError`; migrar as duas pontas |
| Legacy Query API (`Model.query`, `Query.get()`) — 46 ocorrências | `routes/task_routes.py` (18), `routes/user_routes.py` (11), `routes/report_routes.py` (17) | Legada em SQLAlchemy 2.0; `Query.get()` emite `LegacyAPIWarning` | `db.session.get(Model, pk)` e `db.session.scalars(db.select(Model)...)` |
| `hashlib.md5()` para senha | `models/user.py:29, 32` | Inseguro por construção (ver F01) | `werkzeug.security.generate_password_hash` |
| Flask `3.0.0` | `requirements.txt:1` | 3.1.x é a linha atual | Atualizar para `flask>=3.1` |
| flask-cors `4.0.0` | `requirements.txt:3` | 5.0.x é a linha atual; a 4.x acumula correções de CVE de configuração | Atualizar para `flask-cors>=5.0` |
| `SQLALCHEMY_TRACK_MODIFICATIONS` | `app.py:12` | Redundante — já é `False` por padrão no Flask-SQLAlchemy 3.x | Pode ser removida |

Verificados e **ausentes**: `@app.before_first_request` (removida no Flask 2.3),
`flask.json.JSONEncoder`, `flask.Markup`, `flask.escape`, `Flask.__version__`,
`werkzeug.urls.url_encode`, `imp`, `distutils`, `cgi`.

## Refactoring Plan (preview of Phase 3)

Este projeto **já tem** `models/`, `routes/`, `services/` e `utils/`. O plano preserva essa
estrutura e a preenche, em vez de recriá-la em outro lugar: as pastas existentes ganham
conteúdo real e são acrescentados `config/`, `controllers/`, `middlewares/` e repositórios.

Target structure:

```
config/settings.py                  # NOVO — env-driven
database.py                         # mantido: instância SQLAlchemy
models/                             # mantido — entidades + repositórios
├── task.py, user.py, category.py   # + métodos de domínio agora usados
├── constants.py                    # NOVO
└── repositories/
    ├── task_repository.py          # NOVO — todo o ORM sai das rotas
    ├── user_repository.py
    └── category_repository.py
services/                           # PREENCHIDO — hoje só tem código morto
├── task_service.py, user_service.py, report_service.py, category_service.py
└── notification_service.py         # refatorado, com SMTP injetado
controllers/                        # NOVO — fronteira HTTP
├── task_controller.py, user_controller.py
├── category_controller.py, report_controller.py
routes/                             # mantido — blueprints agora declarativos
├── task_routes.py, user_routes.py, report_routes.py
└── schemas.py                      # NOVO — validação marshmallow
middlewares/error_handler.py        # NOVO
errors.py                           # NOVO
utils/helpers.py                    # reduzido ao que é usado
app.py                              # create_app() — composition root
run.py                              # NOVO — entry point
```

| Step | Action | Resolves |
|---|---|---|
| 1 | `config/settings.py` com dotenv; remover literais; CORS e debug por ambiente | F03, F17 |
| 2 | Hash scrypt + serializador com allowlist | F01, F02 |
| 3 | Repositórios: as 46 chamadas ORM saem das rotas; eager loading e `GROUP BY` | F06, F11, F12, F18 |
| 4 | Serviços com as regras dos handlers; `Task.is_overdue()` como única implementação | F05, F07, F08 |
| 5 | Controllers finos; blueprints reduzidos a URL → controller | F06, F08 |
| 6 | `errors.py` + handler central; remoção dos 12 `except:` nus | F09, F14 |
| 7 | Schemas marshmallow reutilizados em create/update | F13 |
| 8 | `create_app()` como composition root; SMTP e repositórios injetados | F10 |
| 9 | Política de exclusão explícita por FK, em transação | F16 |
| 10 | Migração `utcnow` → aware, Legacy Query API → `db.session`, versões do manifesto | AP-29 |
| 11 | Middleware de auth (flag); constantes nomeadas; limpeza de imports e código morto | F04, F19, F20, F21 |

**Behavioral contract to preserve:** 22 endpoints —
`GET /`, `GET /health`,
`GET /tasks`, `GET /tasks/<id>`, `POST /tasks`, `PUT /tasks/<id>`, `DELETE /tasks/<id>`,
`GET /tasks/search`, `GET /tasks/stats`,
`GET /users`, `GET /users/<id>`, `POST /users`, `PUT /users/<id>`, `DELETE /users/<id>`,
`GET /users/<id>/tasks`, `POST /login`,
`GET /categories`, `POST /categories`, `PUT /categories/<id>`, `DELETE /categories/<id>`,
`GET /reports/summary`, `GET /reports/user/<id>`.

**Endpoints proposed for removal:** none. Uma mudança de corpo é obrigatória e intencional: o
campo `password` deixa de aparecer nas respostas de usuário (F02) — remover um vazamento de
credencial não é regressão de contrato, mas está declarado aqui para aprovação explícita.

================================
Total: 21 findings
================================

Phase 2 complete. Proceed with refactoring (Phase 3)? [y/n]
