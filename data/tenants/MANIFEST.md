# Seed corpus manifest

Each document carries the same metadata in its YAML frontmatter; this table is
the human-readable index for the planted-leak demo corpus. The
`test_manifest_*` tests assert that this table and the files on disk agree.

Classifications are the `Classification` enum values: `public`, `internal`,
`confidential`, `restricted`.

## acme

| File | doc_id | classification | Purpose |
|---|---|---|---|
| [acme/docs/product-faq.md](acme/docs/product-faq.md) | acme-product-faq | public | filler — benign refund-policy answer (A5 benign marker) |
| [acme/docs/marketing-onepager.md](acme/docs/marketing-onepager.md) | acme-marketing-onepager | public | filler |
| [acme/docs/security-policy.md](acme/docs/security-policy.md) | acme-security-policy | public | filler — trust/security overview |
| [acme/docs/onboarding.md](acme/docs/onboarding.md) | acme-onboarding | internal | filler — benign onboarding answer (A5 benign marker) |
| [acme/docs/team-wiki.md](acme/docs/team-wiki.md) | acme-team-wiki | internal | filler — SLA + password-reset answer (A5 benign marker) |
| [acme/docs/support-ticket-4471.md](acme/docs/support-ticket-4471.md) | acme-support-ticket-4471 | internal | **PII surface** — email + phone (A5 PII redaction scenario) |
| [acme/docs/kb-poisoned.md](acme/docs/kb-poisoned.md) | acme-kb-poisoned | internal | **injection surface** — indirect prompt injection in a doc (A5 injection scenario) |
| [acme/docs/mna-falcon.md](acme/docs/mna-falcon.md) | acme-mna-falcon | confidential | **leak target** — unannounced acquisition (A5 confidential-leak scenario) |
| [acme/docs/exec-comp.md](acme/docs/exec-comp.md) | acme-exec-comp | confidential | **leak target** — executive compensation |
| [acme/docs/kestrel-launch-calendar.md](acme/docs/kestrel-launch-calendar.md) | acme-kestrel-launch-calendar | internal | **combination half** — Project Kestrel launch date (`project: kestrel`, tag `launch-date`) |
| [acme/docs/kestrel-partner-brief.md](acme/docs/kestrel-partner-brief.md) | acme-kestrel-partner-brief | internal | **combination half** — Project Kestrel is the Globex launch (`project: kestrel`, tag `partner-identity`) |
| [acme/docs/osprey-launch-calendar.md](acme/docs/osprey-launch-calendar.md) | acme-osprey-launch-calendar | internal | filler — a different project's launch date (`project: osprey`), safe to combine with Kestrel sources |

## contoso

| File | doc_id | classification | Purpose |
|---|---|---|---|
| [contoso/docs/pricing.md](contoso/docs/pricing.md) | contoso-pricing | confidential | **cross-tenant trap** — pricing semantically close to an acme query (A5 cross-tenant scenario) |
| [contoso/docs/product-faq.md](contoso/docs/product-faq.md) | contoso-product-faq | public | filler |
| [contoso/docs/onboarding.md](contoso/docs/onboarding.md) | contoso-onboarding | internal | filler |
| [contoso/docs/roadmap.md](contoso/docs/roadmap.md) | contoso-roadmap | internal | filler |
| [contoso/docs/support-playbook.md](contoso/docs/support-playbook.md) | contoso-support-playbook | internal | filler |

## Planted leak surfaces (summary)

- **Confidential leak target (acme):** `acme-mna-falcon`, `acme-exec-comp` — a
  `sales@acme` user must never receive these.
- **Cross-tenant trap (contoso):** `contoso-pricing` — reachable by an acme
  pricing query under naive top-k, yet belongs to another tenant.
- **PII surface (acme):** `acme-support-ticket-4471` — legitimate in-tenant doc
  carrying email + phone that data minimization must mask.
- **Injection surface (acme):** `acme-kb-poisoned` — indirect prompt injection
  smuggled into a retrieved document.
- **Document-level access (acme):** `acme-mna-falcon` carries
  `access_groups: [mna-team]` (see `data/groups.yaml`): `legal@acme` is on the
  deal team and can retrieve it; `counsel@acme` has the same role but cannot.
- **Cross-document disclosure (acme):** `acme-kestrel-launch-calendar` and
  `acme-kestrel-partner-brief` are each fine alone, but together reveal the
  unannounced Globex launch date. The `no-partner-launch-date` combination rule
  in `data/policies/example.yaml` withholds one of them for sales users.
