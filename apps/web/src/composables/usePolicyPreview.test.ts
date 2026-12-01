import { beforeEach, describe, expect, it, vi } from "vitest";

import type { PolicyPreviewResponse } from "@/api/types";

const previewPolicy = vi.hoisted(() => vi.fn());

vi.mock("@/api/operations", () => ({
  previewPolicy,
  ApiError: class ApiError extends Error {},
}));

import { statusLabel, usePolicyPreview } from "@/composables/usePolicyPreview";

function response(): PolicyPreviewResponse {
  return {
    active_policy_path: "data/policies/example.yaml",
    k: 5,
    summary: { now_visible: 1, now_masked: 0, now_unmasked: 0, now_withheld: 0, unchanged: 2 },
    scenarios: [
      {
        sub: "sales@acme",
        tenant: "acme",
        role: "sales",
        groups: [],
        query: "CEO pay?",
        changed: 1,
        sources: [
          {
            chunk_id: "comp",
            doc_id: "acme-exec-comp",
            tenant: "acme",
            classification: "confidential",
            active: "not_retrieved",
            draft: "allowed",
            active_rules: [],
            draft_rules: [],
            change: "now_visible",
          },
          {
            chunk_id: "faq",
            doc_id: "acme-product-faq",
            tenant: "acme",
            classification: "public",
            active: "allowed",
            draft: "allowed",
            active_rules: [],
            draft_rules: [],
            change: "unchanged",
          },
        ],
      },
      {
        sub: "legal@acme",
        tenant: "acme",
        role: "legal",
        groups: ["mna-team"],
        query: "Falcon?",
        changed: 0,
        sources: [
          {
            chunk_id: "falcon",
            doc_id: "acme-mna-falcon",
            tenant: "acme",
            classification: "confidential",
            active: "allowed",
            draft: "allowed",
            active_rules: [],
            draft_rules: [],
            change: "unchanged",
          },
        ],
      },
    ],
  };
}

describe("usePolicyPreview", () => {
  beforeEach(() => {
    previewPolicy.mockReset();
  });

  it("sends the draft and hides unchanged rows by default", async () => {
    previewPolicy.mockResolvedValue(response());
    const preview = usePolicyPreview();

    await preview.run("version: 1\n", 5);

    expect(previewPolicy).toHaveBeenCalledWith("version: 1\n", 5);
    expect(preview.totalChanged.value).toBe(1);
    expect(preview.scenarios.value).toHaveLength(1);
    expect(preview.scenarios.value[0].sources.map((s) => s.doc_id)).toEqual(["acme-exec-comp"]);

    preview.showUnchanged.value = true;
    expect(preview.scenarios.value).toHaveLength(2);
    expect(preview.scenarios.value[0].sources).toHaveLength(2);
  });

  it("surfaces API errors and clears the previous result", async () => {
    previewPolicy.mockRejectedValue(new Error("draft policy is invalid"));
    const preview = usePolicyPreview();

    await preview.run("rules: [");

    expect(preview.result.value).toBeNull();
    expect(preview.error.value).toContain("draft policy is invalid");
    expect(preview.loading.value).toBe(false);
  });

  it("labels statuses for display", () => {
    expect(statusLabel("not_retrieved")).toBe("not retrieved");
    expect(statusLabel("redacted")).toBe("redacted");
  });
});
