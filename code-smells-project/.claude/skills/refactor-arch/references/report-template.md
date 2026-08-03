# Reference — Audit Report Template (Phase 2)

The Phase 2 output is both printed to the terminal and saved to
`reports/audit-<project-name>.md` at the repository root.

## Rules

1. **Fixed section order**: header → Summary → Findings → Deprecated API sweep → Refactoring
   plan → footer. Never reorder, never omit a section.
2. **Findings sorted CRITICAL → HIGH → MEDIUM → LOW**; ties broken by file path, then by first
   line number.
3. **Every finding carries `File: <path>:<line>` or `<path>:<start>-<end>`.** Ranges are for
   whole-file/whole-function problems; single lines for point problems. Paths are relative to
   the project root.
4. **Evidence is a real excerpt** copied from the file — up to 4 lines, never invented, never
   paraphrased.
5. **Fields are prose, not labels**: Description says *what* is wrong, Impact says *what breaks
   for whom*, Recommendation says *what to do*, referencing the playbook pattern.
6. Findings are numbered sequentially `F01, F02, …` across the whole report so the Phase 3
   summary can reference them.
7. The Summary counts must equal the number of rendered findings. Check before printing.

## Template

````markdown
================================
ARCHITECTURE AUDIT REPORT
================================
Project: <project-directory-name>
Stack:   <Language> + <Framework version>
Files:   <N> analyzed | ~<L> lines of code
Date:    <YYYY-MM-DD>

## Summary

| Severity | Count |
|---|---|
| CRITICAL | <n> |
| HIGH     | <n> |
| MEDIUM   | <n> |
| LOW      | <n> |
| **Total**| **<n>** |

<One paragraph: the architectural verdict. What shape is the code in, what is the single
worst problem, and what does Phase 3 need to change structurally.>

## Findings

### F01 · [CRITICAL] <Anti-pattern title> `<AP-ID>`

- **File:** `<path>:<lines>`
- **Occurrences:** `<path>:<lines>`, `<path>:<lines>`, … *(only when the same problem repeats)*

**Description:** <what is wrong, concretely>

**Evidence:**
```<lang>
<verbatim excerpt from the file>
```

**Impact:** <what breaks, for whom, under what conditions>

**Recommendation:** <the fix, naming the playbook pattern, e.g. "Extract to a repository with
parameterized statements — playbook P1.">

### F02 · [CRITICAL] …

<…one block per finding, in severity order…>

## Deprecated API Sweep `AP-29`

| API in use | File:line | Status | Modern replacement |
|---|---|---|---|
| `<call>` | `<path>:<line>` | deprecated since <version> / removed in <version> | `<replacement>` |

*(If clean, write exactly: `No deprecated APIs detected for <stack> <version>.`)*

## Refactoring Plan (preview of Phase 3)

Target structure:

```
<the proposed MVC tree>
```

| Step | Action | Resolves |
|---|---|---|
| 1 | <action> | F01, F04 |
| 2 | <action> | F02 |

**Behavioral contract to preserve:** <N> endpoints — <list of METHOD path>.

**Endpoints proposed for removal:** <list with the reason, or `none`>
*(Removals need explicit approval at the gate below.)*

================================
Total: <n> findings
================================

Phase 2 complete. Proceed with refactoring (Phase 3)? [y/n]
````

## Worked example of one finding

```markdown
### F03 · [CRITICAL] SQL Injection via string-built queries `AP-01`

- **File:** `models.py:28`
- **Occurrences:** `models.py:28`, `models.py:47-50`, `models.py:57-61`, `models.py:110`,
  `models.py:289-297`

**Description:** Every query in the data layer is assembled by concatenating request-supplied
values into the SQL string. The login query interpolates `email` and `senha` directly, so
authentication is bypassable.

**Evidence:**
```python
cursor.execute(
    "SELECT * FROM usuarios WHERE email = '" + email + "' AND senha = '" + senha + "'"
)
```

**Impact:** A caller posting `{"email": "x' OR '1'='1", "senha": "x' OR '1'='1"}` authenticates
as the first user in the table — in this schema, the admin. The same shape in `buscar_produtos`
allows `UNION SELECT` exfiltration of the users table, and in `deletar_produto` allows dropping
rows. This is a full database compromise reachable without credentials.

**Recommendation:** Move all persistence into repository classes and replace every concatenated
statement with a parameterized one (`?` placeholders + a params tuple) — playbook P1.
```

## Common defects to avoid

| Defect | Why it fails |
|---|---|
| `File: models.py` with no line | Not actionable, and usually means the finding was inferred, not observed. |
| One finding per occurrence of the same issue | Inflates the count and buries the real problems. Consolidate with an Occurrences list. |
| "Code is poorly organized" | Not a finding. Name the anti-pattern, the responsibility that is misplaced, and where it should live. |
| Invented evidence | Fatal. The excerpt must match the file byte-for-byte. |
| Summary counts disagreeing with rendered findings | The reader stops trusting the report. |
| Skipping the deprecated sweep because nothing looked obvious | It is a required section; write "none detected" instead. |
