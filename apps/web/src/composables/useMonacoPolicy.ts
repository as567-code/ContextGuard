// Policy Editor logic: a Monaco YAML editor over the ContextGuard policy DSL,
// validated live against the contracts' policy JSON-schema (the single source of
// truth — ADR-004). Parsing + validation are pure-ish; the SFC only hosts the
// editor element and renders the error list.
import Ajv, { type ErrorObject } from "ajv";
import addFormats from "ajv-formats";
import * as monaco from "monaco-editor";
import editorWorker from "monaco-editor/esm/vs/editor/editor.worker?worker";
import { onBeforeUnmount, onMounted, ref, type Ref, watch } from "vue";
import { parse } from "yaml";

import { getActivePolicy } from "@/api/operations";
import { useUiStore } from "@/stores/ui";
import policySchema from "../../../../packages/contracts/schemas/policy.schema.json";

// Monaco needs its editor web-worker; we use only the base worker (no language
// servers), which is enough for YAML tokenizing + the editing experience.
self.MonacoEnvironment = {
  getWorker: () => new editorWorker(),
};

const DEFAULT_POLICY = `version: 1
default_effect: allow

roles:
  manager:
    inherits: [sales]

rules:
  - id: tenant-isolation
    description: A user may never see another tenant's chunks.
    effect: deny
    priority: 100
    when:
      - { field: chunk.tenant, op: neq, ref: user.tenant }

  - id: sales-no-confidential
    description: The sales role cannot access confidential or higher classifications.
    effect: deny
    priority: 50
    when:
      - { field: user.roles, op: contains, value: sales }
      - { field: chunk.classification, op: gte, value: confidential }
`;

export interface PolicyError {
  path: string;
  message: string;
}

/** One entry of the live rule outline shown beside the editor. */
export interface PolicyOutlineItem {
  id: string;
  kind: "rule" | "combination";
  effect: string;
  priority: number | null;
  description: string;
}

/** Build the rule outline from a parsed (schema-valid) policy document. */
export function outlinePolicy(doc: unknown): PolicyOutlineItem[] {
  if (!doc || typeof doc !== "object") return [];
  const policy = doc as { rules?: unknown[]; combinations?: unknown[] };
  const items: PolicyOutlineItem[] = [];
  for (const raw of Array.isArray(policy.rules) ? policy.rules : []) {
    const rule = raw as { id?: unknown; effect?: unknown; priority?: unknown; description?: unknown };
    items.push({
      id: String(rule.id ?? "?"),
      kind: "rule",
      effect: String(rule.effect ?? "?"),
      priority: typeof rule.priority === "number" ? rule.priority : 0,
      description: typeof rule.description === "string" ? rule.description : "",
    });
  }
  items.sort((a, b) => (b.priority ?? 0) - (a.priority ?? 0));
  for (const raw of Array.isArray(policy.combinations) ? policy.combinations : []) {
    const combo = raw as { id?: unknown; all_of?: unknown; description?: unknown };
    const tags = Array.isArray(combo.all_of) ? combo.all_of.join(" + ") : "";
    items.push({
      id: String(combo.id ?? "?"),
      kind: "combination",
      effect: "withhold",
      priority: null,
      description:
        typeof combo.description === "string" && combo.description
          ? combo.description
          : `Never send ${tags} together.`,
    });
  }
  return items;
}

export function useMonacoPolicy(host: Ref<HTMLElement | null>) {
  const errors = ref<PolicyError[]>([]);
  const parseError = ref<string | null>(null);
  const isValid = ref(false);
  const ruleCount = ref(0);
  const outline = ref<PolicyOutlineItem[]>([]);
  const defaultEffect = ref<string | null>(null);
  const ui = useUiStore();
  /** Where the editor text came from: the API's active policy, or the built-in sample. */
  const source = ref<"active" | "sample">("sample");
  const activePath = ref<string | null>(null);
  let activeText: string | null = null;

  const ajv = new Ajv({ allErrors: true, strict: false });
  addFormats(ajv);
  const validate = ajv.compile(policySchema);

  let editor: monaco.editor.IStandaloneCodeEditor | null = null;

  function toPolicyError(error: ErrorObject): PolicyError {
    return { path: error.instancePath || "(root)", message: error.message ?? "invalid" };
  }

  function validateText(text: string) {
    parseError.value = null;
    errors.value = [];
    ruleCount.value = 0;

    let parsed: unknown;
    try {
      parsed = parse(text);
    } catch (cause) {
      parseError.value = cause instanceof Error ? cause.message : String(cause);
      isValid.value = false;
      return;
    }

    const ok = validate(parsed);
    if (!ok) {
      errors.value = (validate.errors ?? []).map(toPolicyError);
      isValid.value = false;
      return;
    }

    const doc = parsed as { rules?: unknown[]; combinations?: unknown[]; default_effect?: unknown };
    outline.value = outlinePolicy(doc);
    defaultEffect.value = typeof doc.default_effect === "string" ? doc.default_effect : "allow";
    ruleCount.value =
      (Array.isArray(doc.rules) ? doc.rules.length : 0) +
      (Array.isArray(doc.combinations) ? doc.combinations.length : 0);
    isValid.value = true;
  }

  /** Current editor text (the draft policy). */
  function getValue(): string {
    return editor?.getValue() ?? "";
  }

  /** Discard edits and reload the policy the API enforces now. */
  function resetToActive() {
    if (editor && activeText !== null) editor.setValue(activeText);
  }

  async function loadActive() {
    try {
      const active = await getActivePolicy();
      activeText = active.policy_yaml;
      activePath.value = active.path;
      source.value = "active";
      editor?.setValue(active.policy_yaml);
    } catch {
      // Dev tools disabled or API down: keep the built-in sample policy.
      source.value = "sample";
    }
  }

  function download() {
    if (!editor) return;
    const blob = new Blob([editor.getValue()], { type: "text/yaml" });
    const url = URL.createObjectURL(blob);
    const link = document.createElement("a");
    link.href = url;
    link.download = "policy.yaml";
    link.click();
    URL.revokeObjectURL(url);
  }

  onMounted(() => {
    if (!host.value) return;
    editor = monaco.editor.create(host.value, {
      value: DEFAULT_POLICY,
      language: "yaml",
      theme: ui.resolvedTheme === "dark" ? "vs-dark" : "vs",
      minimap: { enabled: false },
      fontSize: 13,
      fontFamily: "Cascadia Code, Consolas, ui-monospace, monospace",
      padding: { top: 14, bottom: 14 },
      renderLineHighlight: "gutter",
      roundedSelection: true,
      scrollBeyondLastLine: false,
      automaticLayout: true,
    });
    editor.getModel()?.onDidChangeContent(() => validateText(editor!.getValue()));
    validateText(DEFAULT_POLICY);
    void loadActive();
  });

  watch(
    () => ui.resolvedTheme,
    (theme) => monaco.editor.setTheme(theme === "dark" ? "vs-dark" : "vs"),
  );

  onBeforeUnmount(() => {
    editor?.dispose();
    editor = null;
  });

  return {
    errors,
    parseError,
    isValid,
    ruleCount,
    outline,
    defaultEffect,
    source,
    activePath,
    download,
    getValue,
    resetToActive,
  };
}
