// The demo identities that ship with the seed corpus (mirror of data/users.yaml
// plus their data/groups.yaml memberships). The picker offers these; the
// operator mints or pastes a matching token. Identity is always carried by the
// verified token (ADR-015) and group membership is resolved server-side - this
// list only labels the slots, shows the mint command, and lets the Library
// predict who the firewall lets near each document.
export interface DemoIdentity {
  sub: string;
  tenant: string;
  role: string;
  purpose: string;
  /** Access groups (mirror of data/groups.yaml) - display and prediction only. */
  groups: string[];
}

export const DEMO_IDENTITIES: DemoIdentity[] = [
  { sub: "sales@acme", tenant: "acme", role: "sales", purpose: "support", groups: [] },
  { sub: "legal@acme", tenant: "acme", role: "legal", purpose: "audit", groups: ["mna-team"] },
  { sub: "counsel@acme", tenant: "acme", role: "legal", purpose: "audit", groups: [] },
  { sub: "admin@acme", tenant: "acme", role: "admin", purpose: "dev", groups: ["mna-team"] },
  { sub: "support@acme", tenant: "acme", role: "support", purpose: "support", groups: [] },
  { sub: "user@contoso", tenant: "contoso", role: "sales", purpose: "support", groups: [] },
];

export function mintCommand(sub: string): string {
  return `make token SUB=${sub}`;
}
