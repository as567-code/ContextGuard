// UI settings store: theme (light / dark / follow the OS), spacing density, and
// whether the navigation rail is collapsed. Persisted in localStorage and
// applied as `data-theme` / `data-density` on <html>, which the CSS variables
// in styles/main.scss key off - switching never needs a reload.
import { defineStore } from "pinia";
import { computed, ref, watchEffect } from "vue";

export type ThemePreference = "light" | "dark" | "system";
export type Density = "comfortable" | "compact";

const STORAGE_KEY = "cg.ui";

interface Persisted {
  theme: ThemePreference;
  density: Density;
  railCollapsed: boolean;
}

const DEFAULTS: Persisted = { theme: "light", density: "comfortable", railCollapsed: false };

function load(): Persisted {
  try {
    const raw = JSON.parse(localStorage.getItem(STORAGE_KEY) ?? "{}") as Partial<Persisted>;
    return {
      theme: raw.theme === "dark" || raw.theme === "system" ? raw.theme : DEFAULTS.theme,
      density: raw.density === "compact" ? "compact" : DEFAULTS.density,
      railCollapsed: raw.railCollapsed === true,
    };
  } catch {
    return { ...DEFAULTS };
  }
}

function systemPrefersDark(): boolean {
  return typeof window !== "undefined" && typeof window.matchMedia === "function"
    ? window.matchMedia("(prefers-color-scheme: dark)").matches
    : false;
}

export const useUiStore = defineStore("ui", () => {
  const initial = load();
  const theme = ref<ThemePreference>(initial.theme);
  const density = ref<Density>(initial.density);
  const railCollapsed = ref(initial.railCollapsed);
  const systemDark = ref(systemPrefersDark());

  if (typeof window !== "undefined" && typeof window.matchMedia === "function") {
    window
      .matchMedia("(prefers-color-scheme: dark)")
      .addEventListener?.("change", (event) => (systemDark.value = event.matches));
  }

  /** The theme actually in effect after resolving "system". */
  const resolvedTheme = computed<"light" | "dark">(() =>
    theme.value === "system" ? (systemDark.value ? "dark" : "light") : theme.value,
  );

  watchEffect(() => {
    if (typeof document === "undefined") return;
    document.documentElement.dataset.theme = resolvedTheme.value;
    document.documentElement.dataset.density = density.value;
  });

  function persist() {
    const value: Persisted = {
      theme: theme.value,
      density: density.value,
      railCollapsed: railCollapsed.value,
    };
    localStorage.setItem(STORAGE_KEY, JSON.stringify(value));
  }

  function setTheme(next: ThemePreference) {
    theme.value = next;
    persist();
  }

  function setDensity(next: Density) {
    density.value = next;
    persist();
  }

  function toggleRail() {
    railCollapsed.value = !railCollapsed.value;
    persist();
  }

  return {
    theme,
    density,
    railCollapsed,
    resolvedTheme,
    setTheme,
    setDensity,
    toggleRail,
  };
});
