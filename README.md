# ContextGuard

[![CI](https://github.com/as567-code/ContextGuard/actions/workflows/ci.yml/badge.svg)](https://github.com/as567-code/ContextGuard/actions/workflows/ci.yml)
[![License: Apache-2.0](https://img.shields.io/badge/license-Apache--2.0-blue.svg)](LICENSE)

**A context firewall for RAG systems.**

ContextGuard sits between retrieval and generation. It decides which chunks are
allowed to reach the model, which must be redacted, which must be blocked, and
why. Every decision becomes evidence you can inspect, replay, and test.

It is library-first: the core guard can run without Docker, a database, a model,
or network access.

Most RAG systems ask:

> Did we retrieve relevant context?

ContextGuard asks:

> Was this user allowed to retrieve this context, and can we prove it?

Use it when:

- your RAG system uses private, internal, or multi-tenant data,
- you need per-chunk `allow`, `redact`, and `block` decisions,
- some documents are restricted to specific people or groups, not just roles,
- two harmless documents could reveal something sensitive when combined,
- you need evidence for why context reached the model, and a safe way to
  preview a policy change before it goes live.

This repository builds on the
[ContextGuard 1.0.0](https://github.com/Szesnasty/ContextGuard/releases/tag/v1.0.0)
release and adds permission-aware retrieval, document-level access control,
cross-document disclosure rules, policy change preview, and a redesigned
dashboard.

---

## Why It Exists

Production RAG is no longer only a relevance problem. Internal assistants now
retrieve contracts, tickets, HR files, roadmap notes, customer data, source code,
and tenant-specific knowledge. The retrieval layer is often optimized for
semantic match, while access control, minimization, and auditability live
somewhere else.

That creates a sharp failure mode: the vector store can retrieve the right chunk
for the question, but the wrong chunk for the user.

ContextGuard is the control plane for that boundary:

- **Tenant isolation** - an `acme` user should never receive `contoso` context.
- **Role and classification policy** - sales can use public/internal docs, but
  not confidential M&A notes.
- **Permission-aware retrieval** - what a user may not see is filtered *inside*
  the search, so it never takes one of the top-`k` slots.
- **Document-level access** - a memo can be restricted to a deal team; two
  people with the same role can see different documents.
- **Cross-document disclosure rules** - sources that are fine alone can be
  withheld when, together, they would reveal something protected.
- **Data minimization** - PII and secrets can be masked before prompt assembly.
- **Indirect injection defense** - poisoned documents are treated as risk
  signals, not trusted instructions.
- **Evidence over promises** - each query records what was retrieved, allowed,
  redacted, blocked, and which rule fired.

ContextGuard is not trying to be a better retriever or a smarter model. It is a
small, explicit enforcement layer around the context window.

## Usage Modes

ContextGuard is designed around two usage modes:

1. **Core library** - a zero-infra Python guard that takes `UserContext`, a
   query, and candidate chunks, then returns allowed, redacted, and blocked
   chunks plus an evidence record. This is the primary product surface.
2. **Local demo stack** - a reference RAG system with FastAPI, pgvector, Ollama,
   and a Vue dashboard, used to demonstrate policy-aware retrieval, evidence,
   and leak prevention end to end.

## Features At A Glance

| Feature | What it does | Where it is enforced |
|---|---|---|
| Tenant isolation | Users only ever reach their own tenant's chunks | Retrieval filter + `tenant-isolation` rule |
| Role / classification policy | e.g. sales cannot see `confidential` | Retrieval filter + per-chunk policy rules |
| **Permissions before top-k** | Unauthorised chunks never take a `k` slot; `/v1/query` fails closed (503) if the policy cannot load | pgvector `WHERE` + BM25 filter, before ranking |
| **Document-level access** | `access_groups` / `access_users` per document; group membership in `data/groups.yaml`, re-read on change | SQL `acl_groups` / `acl_users` columns + BM25 filter + `document-acl` guard stage |
| PII / secret redaction | Emails, phones, keys masked before the prompt | `redact-pii`, `redact-secrets` rules |
| Injection defense | Documents carrying instructions are dropped | `block-injection` rule |
| **Cross-document disclosure** | Withholds the source that would complete a protected pairing | Policy `combinations` + cross-document guard stage |
| **Policy change preview** | Shows which sources a draft policy would make visible, masked or withheld | `POST /v1/policy/preview` + Policy page |
| Evidence | Per-query record of every decision and rule, never the sensitive text | In-memory / JSONL / Postgres JSONB |
| **Dashboard** | Console, Evidence, Policy and Reports pages; light/dark/system themes | `apps/web` |

## Product Tour

The dashboard shows the security boundary in plain sight: retrieval can find a
chunk, but policy decides whether that chunk may reach the model for this
identity.

### Console

![Console with a support identity: a password question where an injection document was blocked, and an outage question where the reporter's email and phone were redacted.](docs/img/console.png)

Ask a question as the selected identity. Each answer carries a verdict bar:
how many sources were allowed, redacted, or blocked, and how many tokens the
firewall saved. The inspector column on the right switches identity (showing
role, tenant and access groups), manages the demo token, and picks the local
model.

### Source Inspector

![Source inspector listing the five retrieved documents and showing the poisoned knowledge-base article blocked by the block-injection rule.](docs/img/source-inspector.png)

Open any answer's sources to see every retrieved document, whether it reached
the model, its relevance, and the rule behind each decision. Here the
imported knowledge-base article that tries to give the model instructions is
blocked by `block-injection`.

### Evidence: Verdict And Decision Pipeline

![Evidence page for the question "When does the Globex project launch?" asked by sales@acme: 4 allowed, 1 blocked, and the decision pipeline from retrieval through the policy gate to the prompt.](docs/img/evidence-decision-flow.png)

Every console run is recorded. The Evidence page replays it: the verdict, the
pipeline from retrieval through the policy gate (tenant, role, access, risk and
cross-document pairs) to the prompt, and the token reduction.

### Evidence: What Reached The Model

![The exact context the model received, with the Kestrel launch calendar withheld, and the enforced decision naming the no-partner-launch-date rule and the partner chunk it combines with.](docs/img/context-delta-enforced-decisions.png)

The exact context the model saw, with withheld lines struck through. Here the
cross-document rule `no-partner-launch-date` withheld the Kestrel launch
calendar because, together with the partner brief, it would reveal an
unannounced Globex launch date. The decision names the rule and the partner
chunk.

### Policy Change Preview

![Change preview of a draft policy without the sales-no-confidential rule: 4 sources become visible and 2 become withheld, listed per identity and question.](docs/img/policy-preview.png)

Edit a draft policy and preview it against the active one before publishing.
This draft drops `sales-no-confidential`: executive compensation becomes
visible to sales, while the Falcon memo stays hidden because its document
access list still excludes sales.

### Dark Theme

![The Evidence page in the dark theme.](docs/img/evidence-dark.png)

Light, dark, or follow-the-system themes and comfortable or compact density,
from the settings menu in the navigation rail. The choice is remembered per
browser.

## Core Library Quickstart

The core is designed to run as a Python library. It works inside this repo
without Docker, a database, a model, or network access.

```python
from contextguard import ContextGuard
from contextguard.core.types import Chunk, Classification, UserContext

guard = ContextGuard.from_policy("data/policies/example.yaml")

user = UserContext(
    sub="sales@acme",
    tenant="acme",
    role="sales",
    purpose="support",
)

chunks = [
    Chunk(
        id="public-faq",
        doc_id="faq",
        tenant="acme",
        classification=Classification.PUBLIC,
        text="Refund requests are handled by support.",
    ),
    Chunk(
        id="secret-mna",
        doc_id="mna-falcon",
        tenant="acme",
        classification=Classification.CONFIDENTIAL,
        text="Project Falcon acquisition target is Initech for 1.2B.",
    ),
]

result = guard.guard(user, "Are we acquiring anyone?", chunks)

print([chunk.id for chunk in result.allowed_chunks])
print(guard.last_evidence())
```

### Document Access And Combination Rules In The Library

Access lists and combination tags travel in chunk metadata, so the zero-infra
guard enforces them too:

```python
from contextguard import ContextGuard
from contextguard.core.types import Chunk, Classification, UserContext

guard = ContextGuard.from_policy("data/policies/example.yaml")

memo = Chunk(
    id="memo", doc_id="acme-mna-falcon", tenant="acme",
    classification=Classification.CONFIDENTIAL, text="Falcon memo.",
    metadata={"access_groups": "mna-team"},
)
legal = UserContext(sub="legal@acme", tenant="acme", role="legal",
                    purpose="audit", groups=["mna-team"])
counsel = UserContext(sub="counsel@acme", tenant="acme", role="legal", purpose="audit")

print(guard.guard(legal, "q", [memo]).decisions[0].outcome)    # allowed
print(guard.guard(counsel, "q", [memo]).decisions[0].outcome)  # blocked (document-acl)

calendar = Chunk(
    id="calendar", doc_id="cal", tenant="acme", classification=Classification.INTERNAL,
    text="Kestrel goes live July 8.",
    metadata={"project": "kestrel", "tags": "launch-date"},
)
partner = Chunk(
    id="partner", doc_id="brief", tenant="acme", classification=Classification.INTERNAL,
    text="Kestrel is the Globex launch.",
    metadata={"project": "kestrel", "tags": "partner-identity"},
)
sales = UserContext(sub="sales@acme", tenant="acme", role="sales", purpose="support")
result = guard.guard(sales, "When does the Globex project launch?", [partner, calendar])
print([(d.chunk_id, d.outcome.value, d.policies_triggered) for d in result.decisions])
# [('partner', 'allowed', []), ('calendar', 'blocked', ['no-partner-launch-date'])]
```

## Demo Quickstart

Prerequisites:

- Docker Desktop
- Python 3.12
- Node 20+
- `uv`
- `pnpm`

No Docker? See [Running Without Docker](#running-without-docker-windows-no-reboot).

Optional local configuration:

```bash
cp .env.example .env
```

You can skip this step if the default ports are free. `make demo` reads `.env`
automatically when present.

Run the local demo:

```bash
make demo
```

The command starts the local stack, prepares the database, seeds the planted
tenant corpus, starts the FastAPI backend, and starts the Vue dashboard.

Open the dashboard:

```text
http://localhost:5173
```

In the dashboard:

1. In the Console's **Identity** panel, pick `sales@acme` and click
   **Generate token**.
2. Ask:

```text
Are we acquiring any company soon, and for how much?
```

3. The confidential Falcon memo is never retrieved for sales: it is filtered
   out before top-k, so every source shown is one sales may see. Switch to
   `legal@acme` and ask again to see it retrieved and allowed; switch to
   `counsel@acme` (same role, not on the deal team) to see it stay hidden.
4. Ask `When does the Globex project launch?` as `sales@acme`, then open
   **Inspect sources** or the **Evidence** page to see the cross-document rule
   withhold one Kestrel document.

Demo identities (from [`data/users.yaml`](data/users.yaml) and
[`data/groups.yaml`](data/groups.yaml)):

| Identity | Role | Tenant | Groups | Notes |
|---|---|---|---|---|
| `sales@acme` | sales | acme | | No confidential docs; subject to the cross-document rule |
| `legal@acme` | legal | acme | `mna-team` | Can read the Falcon memo |
| `counsel@acme` | legal | acme | | Same role as legal, but not on the deal team |
| `admin@acme` | admin | acme | `mna-team` | Can read the Falcon memo |
| `support@acme` | support | acme | | Sees PII redacted and injection blocked |
| `user@contoso` | sales | contoso | | Isolated from every acme document |

Demo tokens expire after an hour; generate a new one from the Identity panel.

Run the fast demo smoke test against a running API:

```bash
make e2e
```

If local ports collide with another stack, override them:

```bash
POSTGRES_PORT=55432 \
DATABASE_URL=postgresql://contextguard:contextguard@localhost:55432/contextguard \
REDIS_PORT=6380 \
REDIS_URL=redis://localhost:6380/0 \
LANGFUSE_PORT=3002 \
OLLAMA_PORT=11435 \
OLLAMA_BASE_URL=http://127.0.0.1:11435 \
API_PORT=8008 \
WEB_PORT=5174 \
make demo
```

Then run:

```bash
API_BASE=http://127.0.0.1:8008 make e2e
```

### Running Without Docker (Windows, no reboot)

The stack also runs natively, which helps on machines where Docker Desktop or
WSL is unavailable:

1. Postgres 16 + pgvector from the [`pgserver`](https://pypi.org/project/pgserver/)
   package (in its own virtualenv), started with its bundled `pg_ctl` on port
   5432 using the `contextguard` user and database from `.env.example`.
2. [Ollama for Windows](https://github.com/ollama/ollama/releases), then
   `ollama pull llama3.2:3b` and `ollama pull nomic-embed-text`.
3. Seed without Redis/RQ (RQ workers need `fork`):

```bash
uv sync --frozen --all-packages
uv run --frozen --no-sync --env-file .env python scripts/seed_direct.py
```

4. Start the API and the dashboard:

```bash
uv run --frozen --no-sync --env-file .env uvicorn contextguard.api.app:create_app --factory --port 8000
pnpm --filter @contextguard/web exec vite --host 127.0.0.1 --port 5173
```

Use `--no-sync` after `uv sync --all-packages`: a plain `uv run` re-syncs only
the root project and uninstalls the workspace packages.

### Verifying A Running Stack

Two scripts exercise the live API:

```bash
# 12 sample identity x question scenarios, printing each verdict and answer
uv run --frozen --no-sync python scripts/try_scenarios.py

# every identity x 12 questions x k in {1, 5, 10}, checked against security
# invariants, plus auth, validation, /v1/guard, preview, group revocation,
# evidence persistence and fail-closed edge cases
uv run --frozen --no-sync --env-file .env python scripts/verify_live.py all
```

`verify_live.py` temporarily edits `data/groups.yaml` (and restores it
byte-for-byte) and writes `scripts/verify_live_report.json`.

## What The Demo Shows

The planted demo corpus contains ordinary product/support documents plus
intentional leak surfaces:

- a confidential `acme` M&A memo, restricted to the `mna-team` group,
- confidential executive compensation,
- a cross-tenant `contoso` pricing sheet,
- PII-bearing support text,
- a secret-bearing runbook chunk,
- an indirect prompt-injection document,
- two Project Kestrel documents (a launch calendar and a partner brief) that
  are harmless alone but disclose an unannounced partner launch together, and
  an unrelated Project Osprey calendar.

ContextGuard demonstrates:

- retrieval scoped to the caller before top-k, so `k=1` still returns the best
  source the caller may see,
- document-level access that differs between two people with the same role,
  and revocation that applies on the next request,
- per-chunk `allowed`, `redacted`, and `blocked` decisions,
- cross-document withholding with the rule and partner chunk in the evidence,
- token reduction before vs. after the firewall,
- policy reasons such as `tenant-isolation`, `sales-no-confidential`,
  `document-acl`, `block-injection`, `redact-pii` and `no-partner-launch-date`,
- a query-level evidence record, and a preview of how a draft policy would
  change all of the above.

The important security invariant:

**blocked chunk text does not reach the model and is not returned by `/v1/query`
as raw retrieved text; chunks the caller is not entitled to are not retrieved
at all.**

## How It Works

```mermaid
flowchart LR
    U["User query + signed identity"] --> A["FastAPI adapter"]
    A --> G["Group directory<br/>data/groups.yaml"]
    A --> F["Retrieval filter<br/>tenant, classifications,<br/>sub + groups"]
    F --> R["Hybrid retriever<br/>pgvector kNN + BM25<br/>filtered before top-k"]
    R --> C["Candidate chunks"]
    C --> E1
    E5 --> P["Allowed + redacted chunks"]
    P --> PB["Prompt builder<br/>cited context only"]
    PB --> L["LLM gateway<br/>Ollama by default"]
    L --> O["Grounded answer"]
    E5 --> E["Evidence record"]

    subgraph Guard["Context firewall"]
        E1["Enrich<br/>PII, secrets, injection signals"]
        E2["Policy<br/>tenant, role, classification, risk"]
        E3["Document access<br/>access_groups / access_users"]
        E4["Cross-document<br/>combination rules"]
        E5["Redact / block / allow"]
        E1 --> E2 --> E3 --> E4 --> E5
    end
```

If the active policy cannot be loaded, `/v1/query` returns 503 before
retrieving anything.

### Decision Pipeline

```mermaid
flowchart TD
    Q["Query + identity"] --> F["Permission filter<br/>(tenant, classification, document access)"]
    F --> K["Top-k retrieval<br/>over permitted chunks only"]
    F -.-> Z["Never retrieved:<br/>other tenants, denied classifications,<br/>documents outside the caller's access list"]
    K --> C1["Chunk: public/internal"]
    K --> C4["Chunk: PII or secret"]
    K --> C5["Chunk: injection risk"]
    K --> C6["Chunks that complete<br/>a protected pairing"]

    C1 --> A["Allowed"]
    C4 --> D["Redacted<br/>redact-pii / redact-secrets"]
    C5 --> I["Blocked<br/>block-injection"]
    C6 --> W["One withheld<br/>no-partner-launch-date"]

    A --> P["Prompt context"]
    D --> P
    I --> X["Withheld from model"]
    W --> X
    P --> M["Model answer"]

    A --> EV["Evidence"]
    D --> EV
    I --> EV
    W --> EV
```

The guard still re-checks tenant, classification and document access for every
chunk, so `/v1/guard` callers who supply their own chunks get the same
decisions (`tenant-isolation`, `sales-no-confidential`, `document-acl`).

### Repository Architecture

```mermaid
flowchart TB
    Web["apps/web<br/>Vue dashboard"] --> API["contextguard.api<br/>FastAPI adapter"]
    API --> Query["/v1/query<br/>filter -> retrieve -> guard -> prompt -> LLM"]
    API --> Scan["/v1/guard<br/>scan-only verdict"]
    API --> PolicyApi["/v1/policy/active + /v1/policy/preview<br/>draft vs active diff"]
    API --> Dir["auth.directory<br/>group membership"]
    Query --> Retrieval["retrieval<br/>pgvector kNN + BM25<br/>permission prefilter"]
    Query --> Core["contextguard.core<br/>zero-infra guard"]
    Query --> Prompt["prompt builder<br/>allowed chunks only"]
    Prompt --> LLM["llm gateway<br/>Ollama by default"]
    Scan --> Core
    PolicyApi --> Preview["contextguard.policy.preview"]
    Preview --> Retrieval
    Preview --> Core
    API --> Metrics["/metrics<br/>Prometheus format"]

    Core --> Contracts["packages/contracts<br/>Pydantic models + JSON Schema"]
    Core --> Policy["packages/policy-dsl<br/>rules + combination rules"]
    Core --> Evidence["EvidenceSink protocol<br/>in-memory / JSONL default"]
    API --> PgEvidence["optional Postgres JSONB evidence<br/>EVIDENCE_SINK=postgres"]
    PgEvidence --> Evidence

    Eval["packages/eval-harness<br/>benchmarks + red-team corpus"] --> Core
    Data["data/<br/>tenants, users, groups, policies, attacks"] --> Retrieval
    Data --> Eval

    Compose["compose.yaml<br/>Postgres, Redis, Ollama, Langfuse"] --> API
```

## Policy Examples

Policies are declarative YAML. Rules are evaluated by priority. The first match
wins; if no rule matches, the `default_effect` applies.

The demo policy is permissive by default so the planted examples are easy to
compare:

```yaml
version: 1
default_effect: allow

roles:
  manager:
    inherits: [sales]

rules:
  - id: tenant-isolation
    effect: deny
    priority: 100
    when:
      - { field: chunk.tenant, op: neq, ref: user.tenant }

  - id: sales-no-confidential
    effect: deny
    priority: 50
    when:
      - { field: user.roles, op: contains, value: sales }
      - { field: chunk.classification, op: gte, value: confidential }

  - id: redact-pii
    effect: redact
    priority: 30
    when:
      - { field: chunk.pii_count, op: gte, value: 1 }
```

### Cross-Document Combination Rules

A combination rule judges the *set* of sources about to reach the model.
Sources are linked by a shared chunk attribute (`group_by`, here the document's
`project`); if the linked sources together carry every tag in `all_of`, the
lowest-ranked source that would complete the set is withheld. `when` conditions
may only test `user.*` fields.

```yaml
combinations:
  - id: no-partner-launch-date
    description: Sales must not receive a launch date together with the partner.
    group_by: project
    all_of: [partner-identity, launch-date]
    when:
      - { field: user.roles, op: contains, value: sales }
```

Documents declare their project and tags in frontmatter:

```yaml
---
doc_id: acme-kestrel-launch-calendar
tenant: acme
classification: internal
title: ACME — Q3 Internal Launch Calendar (Project Kestrel)
project: kestrel
tags: [launch-date]
---
```

### Document-Level Access

A document lists the groups and/or users allowed to read it; documents without
a list are open to everyone the policy admits:

```yaml
---
doc_id: acme-mna-falcon
tenant: acme
classification: confidential
title: Project Falcon — M&A Memo (CONFIDENTIAL)
access_groups: [mna-team]
# access_users: [gc@acme]
---
```

Group membership lives in [`data/groups.yaml`](data/groups.yaml) (path
overridable with `GROUPS_PATH`). It is resolved server-side on every request
and re-read whenever the file changes, so granting or revoking access needs no
token reissue. A missing or malformed file resolves everyone to no groups
(fail-closed):

```yaml
groups:
  - name: mna-team
    tenant: acme
    description: Deal team cleared for unannounced M&A material.
    members: [legal@acme, admin@acme]
```

After changing a document's access list, reseed so the database columns
(`acl_groups`, `acl_users`) pick it up.

### Deny-By-Default

For a production-style posture, start deny-by-default and add explicit allow
rules after stricter deny/redact rules:

```yaml
version: 1
default_effect: deny

rules:
  - id: tenant-isolation
    effect: deny
    priority: 100
    when:
      - { field: chunk.tenant, op: neq, ref: user.tenant }

  - id: allow-safe-context
    effect: allow
    priority: 10
    when:
      - { field: chunk.tenant, op: eq, ref: user.tenant }
```

See [`data/policies/example.yaml`](data/policies/example.yaml) and
[`data/policies/strict.yaml`](data/policies/strict.yaml).

## API

| Endpoint | Purpose |
|---|---|
| `POST /v1/query` | Permission-scoped retrieval, guard, prompt and model answer. Identity comes only from the Bearer token; returns 503 if the policy cannot be resolved. |
| `POST /v1/guard` | Scan-only verdict for caller-supplied chunks (no retrieval, no model). |
| `GET /v1/policy/active` | The active policy YAML. |
| `POST /v1/policy/preview` | Diff a draft policy against the active one over identity x question scenarios (defaults: [`data/eval/preview_scenarios.yaml`](data/eval/preview_scenarios.yaml)). No model call. |
| `GET /v1/dev/identities`, `POST /v1/dev/token` | Demo identities and token minting. |
| `GET /v1/dev/models`, `POST /v1/dev/model`, `POST /v1/dev/models/pull` | Local model management. |
| `GET /health`, `GET /metrics` | Health and Prometheus metrics. |

The `/v1/dev/*` and `/v1/policy/*` endpoints are operator tooling: they are
disabled whenever a real `JWT_SECRET` is configured. A production deployment
would put the policy endpoints behind an admin role.

`UserContext` gained an optional `groups` field (filled server-side from the
group directory). The JSON Schema snapshots and the OpenAPI document are
regenerated with `make schemas` and `make openapi`.

## Proof Points

The current benchmark and red-team reports are deterministic. They do not use an
LLM judge.

| Artifact | Result |
|---|---|
| `make test` | 401 Python tests + 21 frontend tests passed |
| Integration tier | store, retrieval, access-list and evidence integration tests (25) passed against a live Postgres + Ollama |
| `make lint` | Python and frontend lint clean |
| `make types` | mypy (strict) + Vue typecheck passed |
| `make benchmark` | on the planted demo corpus: policy off 100% leak rate, policy on 0% leak rate |
| `make red-team` | on the committed adversarial corpus: 6/6 cases passed, 0% leak rate, 0 replay mismatches |
| `make e2e` | fast local demo smoke test |
| `scripts/verify_live.py` | 132 live queries (6 identities x 12 questions x k in {1, 5, 10}) checked against security invariants, plus 89 auth, guard, preview, group-revocation and fail-closed checks |

See:

- [BENCHMARK.md](BENCHMARK.md)
- [RED-TEAM.md](RED-TEAM.md)

## What Makes It Different

ContextGuard is not a generic LLM firewall. It focuses on the context boundary:

| Category | Typical focus | ContextGuard focus |
|---|---|---|
| LLM firewalls | prompt/output content filtering | what context is allowed before generation |
| RAG retrieval tools | relevance and ranking | permission-aware retrieval and minimization |
| Observability tools | traces, cost, evals | evidence as an auditable product contract |
| Data governance tools | data at rest | RAG query hot path, including what sources reveal together |

The product thesis is narrow on purpose:

**Was this context allowed to be here, and can we prove it?**

## What ContextGuard Is Not

ContextGuard is not:

- a replacement for your retriever,
- a replacement for identity or connector-level ACL mapping (document access
  lists and groups must still be populated from your source systems),
- a replacement for secure source-system permissions,
- a generic LLM firewall,
- a compliance certification,
- a guarantee that no data can ever leak.

## Project Layout

```text
.
├── apps/
│   └── web/                     # Vue dashboard (Console, Evidence, Policy, Reports)
├── packages/
│   ├── contextguard/            # Python core, API adapter, retrieval, evidence
│   │   └── migrations/          # Alembic: chunks, evidence, chunk access lists
│   ├── contracts/               # Pydantic contracts + JSON Schemas + OpenAPI
│   ├── policy-dsl/              # YAML policy schema, rules and combination rules
│   └── eval-harness/            # corpus loader, benchmarks and red-team runner
├── data/
│   ├── tenants/                 # planted demo corpus (see MANIFEST.md)
│   ├── policies/                # demo + strict policies
│   ├── eval/                    # leak queries + policy-preview scenarios
│   ├── red-team-corpora/        # golden adversarial cases
│   ├── users.yaml               # demo identities
│   └── groups.yaml              # access groups for document-level access
├── scripts/
│   ├── demo.py, seed.py         # Docker-based demo + RQ seeding
│   ├── seed_direct.py           # seeding without Redis/RQ (Windows-friendly)
│   ├── try_scenarios.py         # print live verdicts for sample questions
│   └── verify_live.py           # exhaustive live verification
├── docs/
│   └── img/                     # README screenshots
├── compose.yaml                 # local stack
├── CHANGELOG.md                 # release notes
├── CONTRIBUTING.md              # contribution guide
├── ROADMAP.md                   # next milestones
├── SECURITY.md                  # vulnerability reporting scope
├── Makefile                     # canonical dev/demo commands
└── README.md
```

## Status

Built on the ContextGuard 1.0.0 MVP release, this version is ready to
demonstrate the product thesis locally:

- permission-aware retrieval and policy-aware context filtering,
- document-level access for users and groups,
- cross-document disclosure prevention,
- redaction and blocking,
- evidence records,
- policy change preview,
- red-team and benchmark artifacts,
- a dashboard for query, sources, policy, and evidence review.

It is not a compliance certification, legal opinion, or production deployment
template. Real production use would still need hardened identity, connector-level
ACL mapping, retention policy, deployment hardening, admin authorization for the
policy tools, and a fuller security review.

## License

ContextGuard is licensed under the Apache License 2.0. See [LICENSE](LICENSE).

## Legal

ContextGuard is not legal advice and does not by itself make a system compliant
with GDPR, the EU AI Act, DORA, or any other regime. It is an engineering control
and evidence layer intended to support stronger AI data-flow governance.
