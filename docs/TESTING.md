# Testing Evidence: KartNest Support & Incident Copilot

Put this file in `docs/TESTING.md` and link it from the README checklist.

## 1. Summary

| Item | Result |
|---|---|
| Automated tests | **61 passed, 0 failed, 0 skipped** (52 test functions; parametrised cases expand to 61) |
| Run time | about 5 s (18 s with coverage) |
| Statement coverage (`app/`) | **70 %** overall (see §4: the number understates real coverage of `tools.py`) |
| Manual / UI testing | **Checklist in §6 executed by the project author: all 10 test steps passed.** Screenshot attachment still open (see §6) |
| Run date | 16 Dec 2026 |

**Environment of this run:** Linux, Python 3.12.3, pytest 9.2.0 (+ pytest-cov 7.1.0), isolated temp database and ChromaDB, `EMBED_BACKEND=hash` (offline hashing embedder, no LLM, `LLM_PROVIDER=none`).

**Command**
```bash
EMBED_BACKEND=hash python -m pytest -v                          # results
EMBED_BACKEND=hash python -m pytest -q --cov=app --cov-report=term-missing   # coverage
```
(PowerShell: `$env:EMBED_BACKEND="hash"; python -m pytest -v`)

## 2. What each test file verifies

| File | Tests | What it proves |
|---|---:|---|
| `test_scenarios.py` | 20 | The five assignment scenarios end to end, auth and role checks, import/validation negative cases, read-only agent tools, audit log, SLA near-breach, **manual refund request without an AI analysis (blocked unless explained, always goes to the manager, labelled, audited)** |
| `test_visibility.py` | 12 | An agent sees only own + unassigned tickets. Another agent's ticket returns `403` on get, analyze, reply, refund, escalate, close and assign. Incident page hides tickets the agent may not open but still counts them |
| `test_migrations.py` | 11 | Migrations build exactly what `schema.sql` describes, are repeatable, adopt a pre-migration database (including the new `approvals.analysis_mode` column), detect edited migrations, roll back a failed migration, reject bad numbering |
| `test_extraction.py` | 6 | `.docx` headings/tables, PDF numbering, `.txt` lists not mistaken for headings, unsupported and scanned files fail with clear messages, `.md` wins when several formats exist, real documents are indexed |
| `test_assignment.py` | 5 | Agent list, take/release own ticket, no stealing or assigning to others, validation, audit entries |
| `test_overview.py` | 4 | Overview requires login, reports each service using the app clock, matches the incident logic, exposes `clock_mode` for the demo-clock label |
| `test_queue_order.py` | 3 | Urgent tickets are listed first, including a newly created urgent ticket and an urgent ticket in an incident |
| **Total** | **61** | |

## 3. Assignment requirements → evidence

| Requirement | Test(s) |
|---|---|
| S1 Eligible refund, policy cited, no approval needed | `test_s1_eligible_refund` |
| S2 Out-of-warranty refused, alternative offered | `test_s2_out_of_warranty` |
| S3 Angry repeat customer escalates, refund goes to manager approval | `test_s3_angry_repeat_customer` |
| S4 Bad deployment + ticket surge linked to one incident / DEP-002, no duplicates | `test_s4_bad_deployment_surge` |
| S5 Silent service: cause **not determined**, missing data listed, no invented cause | `test_s5_silent_service` |
| Unknown order handled without crashing | `test_unknown_order_ticket_needs_more_info` |
| Low confidence goes to a manual queue | `test_manual_queue_for_low_confidence` |
| Malformed CSV/JSON rejected with reasons | `test_import_malformed_tickets_does_not_crash`, `test_malformed_metrics_rejected_not_crashed`, `test_ticket_validation` |
| AI is read-only (cannot send/refund/deploy) | `test_agent_tools_are_read_only` |
| Roles enforced on the backend | `test_requires_auth`, `test_agent_cannot_use_manager_endpoints`, visibility tests |
| Every AI output and human decision audited | `test_audit_log_records_ai_and_human_actions`, `test_assignment_is_audited` |
| SLA tracking | `test_sla_near_breach_flag` |
| Retrieval returns the right handbook section | `test_rag_retrieves_relevant_section` |
| Refund without a saved analysis is refused unless it is an explained manual request (note of 10+ characters) | `test_refund_without_analysis_is_blocked_unless_it_is_an_explained_manual_request` |
| Manual refund always needs the manager, is labelled `manual`, audited, and issued only after approval | `test_manual_refund_always_goes_to_the_manager_and_is_labelled` |
| Overview reports the app clock mode (demo clock label) | `test_overview_exposes_clock_mode_for_the_demo_clock_label` |
| Schema change (migration 003) applies safely to an older database | `test_database_created_before_migrations_existed_is_adopted_not_broken`, `test_migrations_build_exactly_what_schema_sql_describes` |

## 4. Coverage detail (`pytest --cov=app`)

| Module | Cover | Note |
|---|---:|---|
| `config.py`, `__init__.py` | 100 % | |
| `seed.py`, `nlp.py`, `incidents.py` | 96–98 % | Detection and correlation logic is well covered |
| `db.py`, `extract.py` | 90 % | |
| `agent.py` | 86 % | Missing lines are mostly error branches |
| `main.py` | 85 % | 71 of 460 statements uncovered (some error paths, config edits) |
| `rag.py`, `migrate.py` | 77 % | |
| `mcp_server.py` | 60 % | |
| `llm.py` | 37 % | Ollama call path never exercised (no LLM in this run) |
| `tools.py` | **10 % reported** | **Misleading.** Tools run inside the MCP server subprocess, which `pytest-cov` does not trace. They are exercised by every scenario test, but the report cannot show it. See gap G3 |
| `ingest.py`, `vector_info.py` | 0 % | Small CLI/diagram helpers, never imported by tests |
| **Total** | **70 %** | 1,498 statements, 450 missed |

## 5. Known gaps (be upfront about these in the submission)

| # | Gap | Impact | Suggested fix |
|---|---|---|---|
| G1 | **No automated frontend tests.** The UI (login, filters, buttons, modals, charts) is verified by the manual checklist in §6, not by code | UI regressions can slip through | Add a Playwright or jsdom smoke test |
| G2 | **SBERT embeddings were not tested in this run.** All retrieval tests use the hashing fallback, which is less accurate | Retrieval quality with the real model is unmeasured | Run once with `EMBED_BACKEND=sbert` on a machine with internet and record the result |
| G3 | **`tools.py` coverage is invisible** because it runs in a subprocess | Coverage looks worse than reality | Add direct unit tests that call `tools.*` functions in-process, or enable subprocess coverage |
| G4 | **LLM path (`LLM_PROVIDER=ollama`) untested** (`llm.py` 37 %) | Timeout/fallback behaviour with a real model unverified | Mock the HTTP call and test timeout → `deterministic-fallback` |
| G5 | **No performance or load testing**; one request at a time | Unknown behaviour with concurrent users or large imports | Test a 10k-row CSV import and ~20 parallel requests |
| G6 | **No security testing beyond role checks.** No token-expiry test because sessions never expire; no input-fuzzing or rate-limit tests | Demo-grade auth only | Add session expiry, then test it |
| G7 | **Classifier accuracy not measured.** Tests check chosen scenarios, not a labelled set | Paraphrased tickets may be misclassified | Build ~50 labelled messages and report accuracy |
| G8 | **SLA gaps:** timer does not pause for "waiting for customer" (Handbook 2.3 rule 3) and managers cannot extend the resolution limit by up to 24 hours (rule 4) | Both rules are unimplemented and untested | Implement and add a test |
| G9 | **Uncovered branches:** `main.py` error paths, `rag.py` rebuild/fallback paths, migration CLI (`migrate.py`) | Failure handling less proven | Target the missing lines in §4 |
| G10 | README "Known limitations" mentions skipped optional items and "refresh to see updates". Check it still matches what you actually shipped | Documentation drift | Re-read before submitting |
| G11 | **Manual refund requests skip the eligibility rules by design** (the analysis could not run). The manager must check policy by hand; the approval is labelled "No AI analysis" | A manager could approve something the rules would have refused | Optionally run the rule checks in-process when the tool server is down |
| G12 | **Handbook text not yet aligned with the manual refund path** (Handbook 3.6, Appendix A and section 10 still say a refund is requested only after eligibility checks pass). Handbook 1.3 also mentions an "Agent Refund Limit" that 3.6 says does not apply | The retrieved policy text and the app behaviour differ for this one case | Update 3.6, 10 and Appendix A, then re-run `python -m app.seed` to re-index |
| G13 | **Seed data is below the brief's volume** (12 tickets, 14 orders vs at least 60 tickets and 40 orders) | Demo data is thinner than the assignment asks | Extend `scripts/generate_seed_data.py` |

## 6. Manual UI checklist (executed)

Seed fresh (`python -m app.seed`), then run `uvicorn app.main:app --reload`. Executed by the project author; every test step below passed.

- [x] Log in as `agent1`, `agent2`, `manager1`. A wrong password shows an error.
- [x] Agent does not see the Approvals or Audit pages. A manager does.
- [x] Ticket queue: filter chips, search and sorting work. Another agent's ticket is not listed.
- [x] T-1001: Run AI analysis → *eligible*, §3.2 cited. Edit the draft, send the reply, issue the refund.
- [x] T-1002: *not eligible*, §4.5 cited, paid-repair alternative offered.
- [x] T-1003: escalation codes shown. Refund request → pending → approve as `manager1`.
- [x] Incidents → payment-gateway: linked to DEP-002, unlink works. Manager approves the holding message and the banner appears on tickets.
- [x] Incidents → order-tracking: cause "not determined" with missing data listed.
- [x] Import `data/seed/tickets_malformed.csv`: rejected rows show reasons.
- [x] Light/dark theme and a narrow (mobile) window both render correctly.
- [ ] Attach screenshots of each step to the submission (a submission step, not a test; still to do).

## 7. Reproducing these results

```bash
python -m venv .venv && source .venv/bin/activate     # Windows: .venv\Scripts\activate
pip install -r requirements.txt pytest-cov
EMBED_BACKEND=hash python -m pytest -v
```
Tests use an isolated temporary database, so they never touch `data/app.db` or your audit log.
