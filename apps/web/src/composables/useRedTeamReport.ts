// Reports logic: load one of the generated Markdown reports (RED-TEAM.md or
// BENCHMARK.md, copied into /public/reports by the prebuild step) and render it
// to sanitized HTML. The SFC only switches between reports and shows state.
import { marked } from "marked";
import { onMounted, ref, watch, type Ref } from "vue";

import { sanitizeHtml } from "@/lib/sanitize";

export type ReportName = "RED-TEAM.md" | "BENCHMARK.md";

export function useRedTeamReport(name: Ref<ReportName> = ref("RED-TEAM.md")) {
  const html = ref("");
  const error = ref<string | null>(null);
  const isLoading = ref(true);

  async function load() {
    isLoading.value = true;
    error.value = null;
    try {
      const response = await fetch(`/reports/${name.value}`);
      if (!response.ok) {
        throw new Error(
          `Report unavailable (HTTP ${response.status}). Regenerate it with \`make red-team\` or \`make benchmark\`.`,
        );
      }
      const markdown = await response.text();
      html.value = sanitizeHtml(await marked.parse(markdown));
    } catch (cause) {
      html.value = "";
      error.value = cause instanceof Error ? cause.message : String(cause);
    } finally {
      isLoading.value = false;
    }
  }

  onMounted(load);
  watch(name, load);

  return { html, error, isLoading, reload: load };
}
