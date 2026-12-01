// Policy change preview: send the editor's draft to /v1/policy/preview and keep
// the diff (active vs draft) for the view. Pure state + one API call, so the SFC
// only renders. Nothing is published - the draft is evaluated, never applied.
import { computed, ref } from "vue";

import { ApiError, previewPolicy } from "@/api/operations";
import type { PolicyPreviewResponse, PreviewScenarioResult, PreviewSource } from "@/api/types";

export type ChangeKind = PreviewSource["change"];

/** Human labels + tag colour for each change kind (most important first). */
export const CHANGE_META: Record<ChangeKind, { label: string; tone: string }> = {
  now_visible: { label: "becomes visible", tone: "tag--allowed" },
  now_unmasked: { label: "becomes unmasked", tone: "tag--allowed" },
  now_masked: { label: "becomes masked", tone: "tag--redacted" },
  now_withheld: { label: "becomes withheld", tone: "tag--blocked" },
  unchanged: { label: "unchanged", tone: "" },
};

export const CHANGE_ORDER: ChangeKind[] = [
  "now_visible",
  "now_unmasked",
  "now_masked",
  "now_withheld",
];

/** Display text for a source status ("not_retrieved" reads better spaced out). */
export function statusLabel(status: PreviewSource["active"]): string {
  return status === "not_retrieved" ? "not retrieved" : status;
}

export function usePolicyPreview() {
  const result = ref<PolicyPreviewResponse | null>(null);
  const loading = ref(false);
  const error = ref<string | null>(null);
  const showUnchanged = ref(false);

  const totalChanged = computed(() =>
    result.value
      ? CHANGE_ORDER.reduce((sum, kind) => sum + (result.value?.summary[kind] ?? 0), 0)
      : 0,
  );

  /** Scenarios with their source rows filtered by the "show unchanged" toggle. */
  const scenarios = computed<PreviewScenarioResult[]>(() => {
    if (!result.value) return [];
    return result.value.scenarios
      .map((scenario) => ({
        ...scenario,
        sources: showUnchanged.value
          ? scenario.sources
          : scenario.sources.filter((source) => source.change !== "unchanged"),
      }))
      .filter((scenario) => showUnchanged.value || scenario.changed > 0);
  });

  async function run(draft: string, k = 5): Promise<void> {
    loading.value = true;
    error.value = null;
    try {
      result.value = await previewPolicy(draft, k);
    } catch (cause) {
      result.value = null;
      error.value = cause instanceof ApiError ? cause.message : String(cause);
    } finally {
      loading.value = false;
    }
  }

  return { result, loading, error, showUnchanged, totalChanged, scenarios, run };
}
