---
name: refactor-arch
description: Audits a backend codebase for architectural, security and quality anti-patterns, then refactors it to a layered MVC architecture. Technology-agnostic — detects the stack (Python/Flask, Node/Express, and others) on its own. Use when the user asks to audit, review the architecture of, restructure, or refactor a project to MVC, or invokes /refactor-arch.
---

# refactor-arch — Architectural Audit & Refactoring

Run a three-phase workflow over the project in the current working directory:
**Phase 1 Analysis → Phase 2 Audit (human gate) → Phase 3 Refactoring + Validation.**

The phases are sequential. Never start Phase 3 without explicit human approval of the Phase 2 report.

## Reference files

Load these on demand — do not read all of them upfront.

| When | File | What it gives you |
|---|---|---|
| Phase 1 | `references/project-analysis.md` | Stack/framework/DB detection heuristics, architecture mapping, domain inference |
| Phase 2 | `references/antipattern-catalog.md` | 29 anti-patterns with detection signals + severity, incl. deprecated-API tables |
| Phase 2 | `references/report-template.md` | Exact output format of the audit report |
| Phase 3 | `references/architecture-guidelines.md` | Target MVC layering rules, directory layout per stack, dependency rules |
| Phase 3 | `references/refactoring-playbook.md` | 15 before/after transformation patterns keyed to catalog IDs |

## Operating rules

1. **Never guess a finding.** Every finding must cite a real file and real line numbers you have read. If you cannot cite a line, drop the finding.
2. **Behavior is the contract.** The refactor must preserve every existing route, HTTP method, status code and response body shape, unless a finding explicitly requires removing an endpoint — and removals must be listed in the Phase 2 report so the human approves them at the gate.
3. **Adapt to what exists.** A monolith needs full extraction; a partially organized project needs targeted surgery. Do not rewrite already-correct layers just to match a template.
4. **Stay inside the project directory.** Never touch files outside the current working directory, and never modify `.claude/`.
5. **Print the phase banners literally.** Users grep for them.

---

## Phase 1 — Project Analysis

Read `references/project-analysis.md` first, then:

1. List the project tree, excluding `node_modules/`, `venv/`, `.venv/`, `__pycache__/`, `dist/`, `build/`, `.git/`, `.claude/`.
2. Detect **language** and **framework + version** from the manifest (`requirements.txt`, `package.json`, `pyproject.toml`, `go.mod`, `composer.json`, `pom.xml`, `Gemfile`) and confirm against actual imports.
3. Detect the **persistence layer** (raw driver vs. ORM) and enumerate tables/models.
4. Read *every* source file — not just the entry point. Count files and total lines.
5. Infer the **domain** from route paths, table names and identifiers.
6. Classify the **current architecture** (monolithic single-file, layered-by-accident, partially layered, MVC, hexagonal…).

Print exactly:

```
================================
PHASE 1: PROJECT ANALYSIS
================================
Language:      <language + version if pinned>
Framework:     <framework + version>
Dependencies:  <notable direct deps>
Domain:        <one-line domain description with main entities>
Architecture:  <current architecture, one line, with the reason>
Source files:  <N> files analyzed (~<L> lines)
DB tables:     <comma-separated tables/models>
Entry point:   <path>
Endpoints:     <N> routes
================================
```

## Phase 2 — Architecture Audit

Read `references/antipattern-catalog.md` and `references/report-template.md`, then:

1. Walk every source file against the catalog. For each hit record: catalog ID, title, severity, `file:line-range`, evidence (a short real code excerpt), impact, recommendation.
2. Run the **deprecated-API sweep** for the detected stack (catalog AP-29). It is a required step, not optional — report `None detected` explicitly if the sweep is clean.
3. **Deduplicate**: one finding per distinct problem. If the same anti-pattern appears in many places, emit a single finding and list all occurrences in it.
4. Sort by severity: CRITICAL → HIGH → MEDIUM → LOW. Within a severity, sort by file then line.
5. Render the report using the template. Write it to `reports/audit-<project-name>.md` relative to the repository root (create `reports/` if needed) and print it to the terminal.

Quality bar: at least 5 findings, at least 1 CRITICAL or HIGH. If you find fewer than 5, you have not read the code carefully enough — re-read the largest files and the persistence layer.

**Then stop.** Print:

```
Phase 2 complete. Proceed with refactoring (Phase 3)? [y/n]
```

and ask the human with the question tool. Do not create, edit or delete a single project file before you get an affirmative answer. If the answer is no, stop and leave the report as the deliverable.

## Phase 3 — Refactoring to MVC

Read `references/architecture-guidelines.md` and `references/refactoring-playbook.md`, then:

1. **Record the baseline.** Boot the app as it is and capture status code + body for every endpoint. If it cannot boot, note that and use the route table as the contract instead.
2. **Build the target tree** for the detected stack (guidelines § "Directory layout"). Create new files rather than editing in place where practical, so the diff shows the new architecture.
3. **Apply the playbook**, finding by finding, highest severity first. Each finding in the report maps to a transformation pattern; anything you deliberately skip must be reported in the final summary with a reason.
4. **Wire the composition root**: config → repositories/models → services → controllers → routes → app. Dependencies point inward only (see guidelines § "Dependency rule").
5. **Delete the superseded files** once their content lives in the new layers. Leaving `models.py` next to `src/models/` is a failed refactor.
6. **Validate** — this is mandatory, not decorative:
   - Install/refresh dependencies if the manifest changed.
   - Boot the app; a non-zero exit or traceback is a failure to fix, not to report.
   - Replay every endpoint from step 1 and diff status codes and response shapes against the baseline.
   - Re-run the Phase 2 detection sweep over the new tree to confirm the findings are actually gone.
   - Fix anything that regressed and re-validate. Do not report success on a red run.

Print exactly:

```
================================
PHASE 3: REFACTORING COMPLETE
================================
New Project Structure:
<tree of the new layout>

Findings resolved: <n>/<total>  (<list of any deliberately skipped IDs + reason>)

Validation
  <✓|✗> Dependencies install cleanly
  <✓|✗> Application boots without errors
  <✓|✗> All <N> endpoints respond with the original contract
  <✓|✗> Re-scan: <n> anti-patterns remaining
================================
```

Report `✗` honestly when something fails, and say what is broken.
