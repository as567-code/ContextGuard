<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, ref } from "vue";

import AppIcon from "@/components/AppIcon.vue";
import type { IconName } from "@/lib/icons";
import { DEMO_IDENTITIES } from "@/lib/identities";
import { useAuthStore } from "@/stores/auth";
import { useHistoryStore } from "@/stores/history";
import { type Density, type ThemePreference, useUiStore } from "@/stores/ui";

const auth = useAuthStore();
const history = useHistoryStore();
const ui = useUiStore();

interface NavItem {
  to: string;
  label: string;
  hint: string;
  icon: IconName;
}

const NAV: NavItem[] = [
  { to: "/console", label: "Console", hint: "Ask & inspect", icon: "chat" },
  { to: "/evidence", label: "Evidence", hint: "Audit past runs", icon: "layers" },
  { to: "/policy", label: "Policy", hint: "Rules & preview", icon: "sliders" },
  { to: "/reports", label: "Reports", hint: "Red team & benchmark", icon: "chart" },
];

const THEMES: { value: ThemePreference; label: string; icon: IconName }[] = [
  { value: "light", label: "Light", icon: "sun" },
  { value: "dark", label: "Dark", icon: "moon" },
  { value: "system", label: "System", icon: "monitor" },
];

const DENSITIES: { value: Density; label: string }[] = [
  { value: "comfortable", label: "Comfortable" },
  { value: "compact", label: "Compact" },
];

const activeIdentity = computed(
  () => DEMO_IDENTITIES.find((identity) => identity.sub === auth.activeSub) ?? null,
);
const initials = computed(() => (auth.activeSub || "?").slice(0, 2));

const settingsOpen = ref(false);
const settingsRoot = ref<HTMLElement | null>(null);

function onDocumentClick(event: MouseEvent) {
  if (settingsOpen.value && !settingsRoot.value?.contains(event.target as Node)) {
    settingsOpen.value = false;
  }
}

function onKey(event: KeyboardEvent) {
  if (event.key === "Escape") settingsOpen.value = false;
}

onMounted(() => {
  document.addEventListener("click", onDocumentClick);
  document.addEventListener("keydown", onKey);
});

onBeforeUnmount(() => {
  document.removeEventListener("click", onDocumentClick);
  document.removeEventListener("keydown", onKey);
});
</script>

<template>
  <div
    class="app"
    :class="{ 'app--collapsed': ui.railCollapsed }"
  >
    <aside
      class="rail"
      aria-label="Primary"
    >
      <div class="rail__brand">
        <span class="rail__logo">
          <AppIcon
            name="shield"
            :size="20"
            :stroke-width="2"
          />
        </span>
        <span class="rail__wordmark">
          <strong>ContextGuard</strong>
          <small>Context firewall</small>
        </span>
      </div>

      <nav class="rail__nav">
        <span class="rail__section">Workspace</span>
        <RouterLink
          v-for="item in NAV"
          :key="item.to"
          :to="item.to"
          class="rail__link"
          :title="ui.railCollapsed ? item.label : undefined"
        >
          <AppIcon :name="item.icon" />
          <span class="rail__link-text">
            <span class="rail__link-label">{{ item.label }}</span>
            <span class="rail__link-hint">{{ item.hint }}</span>
          </span>
          <span
            v-if="item.to === '/evidence' && history.runs.length"
            class="rail__badge"
          >{{ history.runs.length }}</span>
        </RouterLink>
      </nav>

      <div class="rail__footer">
        <RouterLink
          to="/console"
          class="session"
          :title="auth.label"
        >
          <span
            class="avatar"
            :class="{ 'avatar--contoso': activeIdentity?.tenant === 'contoso' }"
          >{{ initials }}</span>
          <span class="session__text">
            <span class="session__sub">{{ auth.activeSub || "No identity" }}</span>
            <span class="session__meta">
              <span
                class="dot"
                :class="auth.isAuthenticated ? 'dot--allowed' : 'dot--redacted'"
              />
              {{ auth.isAuthenticated ? "Signed in" : "No token" }}
              <template v-if="activeIdentity"> · {{ activeIdentity.role }}</template>
            </span>
          </span>
        </RouterLink>

        <div class="rail__tools">
          <div
            ref="settingsRoot"
            class="settings"
          >
            <button
              class="rail__tool"
              type="button"
              aria-haspopup="dialog"
              :aria-expanded="settingsOpen"
              aria-label="Display settings"
              title="Display settings"
              @click="settingsOpen = !settingsOpen"
            >
              <AppIcon name="settings" />
              <span class="rail__tool-label">Settings</span>
            </button>

            <div
              v-if="settingsOpen"
              class="settings__menu"
              role="dialog"
              aria-label="Display settings"
            >
              <div class="settings__group">
                <span class="eyebrow">Theme</span>
                <div class="segmented">
                  <button
                    v-for="option in THEMES"
                    :key="option.value"
                    type="button"
                    class="segmented__item"
                    :class="{ 'segmented__item--active': ui.theme === option.value }"
                    @click="ui.setTheme(option.value)"
                  >
                    <AppIcon
                      :name="option.icon"
                      :size="14"
                    />
                    {{ option.label }}
                  </button>
                </div>
              </div>
              <div class="settings__group">
                <span class="eyebrow">Density</span>
                <div class="segmented">
                  <button
                    v-for="option in DENSITIES"
                    :key="option.value"
                    type="button"
                    class="segmented__item"
                    :class="{ 'segmented__item--active': ui.density === option.value }"
                    @click="ui.setDensity(option.value)"
                  >
                    {{ option.label }}
                  </button>
                </div>
              </div>
              <p class="settings__note faint">
                Saved in this browser.
              </p>
            </div>
          </div>

          <button
            class="rail__tool"
            type="button"
            :aria-label="ui.railCollapsed ? 'Expand navigation' : 'Collapse navigation'"
            :title="ui.railCollapsed ? 'Expand navigation' : 'Collapse navigation'"
            @click="ui.toggleRail"
          >
            <AppIcon :name="ui.railCollapsed ? 'chevronRight' : 'chevronLeft'" />
            <span class="rail__tool-label">Collapse</span>
          </button>
        </div>
      </div>
    </aside>

    <main class="workspace">
      <RouterView />
    </main>
  </div>
</template>

<style scoped lang="scss">
@use "@/styles/tokens" as *;

.app {
  display: grid;
  grid-template-columns: 248px minmax(0, 1fr);
  height: 100%;
  transition: grid-template-columns 0.2s ease;

  &--collapsed {
    grid-template-columns: 72px minmax(0, 1fr);
  }
}

.workspace {
  min-width: 0;
  height: 100%;
  overflow: auto;
  padding: 1.75rem clamp(1rem, 2.6vw, 2.5rem) 2rem;
}

.rail {
  display: flex;
  flex-direction: column;
  gap: 1rem;
  height: 100%;
  padding: 1rem 0.75rem;
  background: $rail;
  color: $rail-text;
  overflow: hidden;

  &__brand {
    display: flex;
    align-items: center;
    gap: 0.7rem;
    padding: 0.35rem 0.4rem 0.75rem;
  }

  &__logo {
    display: grid;
    place-items: center;
    width: 36px;
    height: 36px;
    flex: 0 0 auto;
    border-radius: 11px;
    background: linear-gradient(135deg, var(--cg-accent), color-mix(in srgb, var(--cg-accent) 55%, #22c1a3));
    color: #fff;
    box-shadow: 0 6px 16px color-mix(in srgb, var(--cg-accent) 40%, transparent);
  }

  &__wordmark {
    display: flex;
    flex-direction: column;
    line-height: 1.2;
    white-space: nowrap;

    strong {
      font-family: $display;
      font-size: 15px;
      letter-spacing: -0.01em;
    }

    small {
      color: $rail-muted;
      font-size: 11px;
    }
  }

  &__section {
    display: block;
    padding: 0 0.6rem 0.4rem;
    color: $rail-muted;
    font-size: 10.5px;
    font-weight: 650;
    letter-spacing: 0.1em;
    text-transform: uppercase;
  }

  &__nav {
    display: flex;
    flex-direction: column;
    gap: 0.2rem;
  }

  &__link {
    position: relative;
    display: flex;
    align-items: center;
    gap: 0.75rem;
    padding: 0.55rem 0.6rem;
    border-radius: $radius;
    color: $rail-muted;
    text-decoration: none;

    &:hover {
      background: $rail-hover;
      color: $rail-text;
      text-decoration: none;
    }

    &.router-link-active {
      background: $rail-active;
      color: $rail-text;

      &::before {
        content: "";
        position: absolute;
        left: -0.75rem;
        top: 8px;
        bottom: 8px;
        width: 3px;
        border-radius: 0 3px 3px 0;
        background: var(--cg-accent);
      }

      .icon {
        color: var(--cg-accent);
      }
    }
  }

  &__link-text {
    display: flex;
    flex-direction: column;
    min-width: 0;
    line-height: 1.25;
  }

  &__link-label {
    font-weight: 600;
    font-size: 13.5px;
  }

  &__link-hint {
    font-size: 11px;
    color: $rail-muted;
    @include truncate;
  }

  &__badge {
    margin-left: auto;
    min-width: 20px;
    padding: 0 0.4rem;
    border-radius: $radius-pill;
    background: var(--cg-accent);
    color: #fff;
    font-size: 11px;
    font-weight: 700;
    text-align: center;
  }

  &__footer {
    margin-top: auto;
    display: flex;
    flex-direction: column;
    gap: 0.6rem;
    padding-top: 0.75rem;
    border-top: 1px solid $rail-hover;
  }

  &__tools {
    display: flex;
    gap: 0.35rem;
  }

  &__tool {
    flex: 1;
    display: inline-flex;
    align-items: center;
    justify-content: center;
    gap: 0.45rem;
    min-height: 34px;
    border: 1px solid $rail-hover;
    border-radius: $radius;
    background: transparent;
    color: $rail-muted;
    font-size: 12px;
    font-weight: 600;

    &:hover {
      background: $rail-hover;
      color: $rail-text;
    }
  }
}

.session {
  display: flex;
  align-items: center;
  gap: 0.6rem;
  padding: 0.5rem;
  border-radius: $radius;
  background: $rail-hover;
  color: $rail-text;
  text-decoration: none;

  &:hover {
    background: $rail-active;
    text-decoration: none;
  }

  &__text {
    display: flex;
    flex-direction: column;
    min-width: 0;
    line-height: 1.25;
  }

  &__sub {
    font-family: $mono;
    font-size: 12px;
    @include truncate;
  }

  &__meta {
    display: flex;
    align-items: center;
    gap: 0.35rem;
    color: $rail-muted;
    font-size: 11px;
  }
}

.settings {
  position: relative;
  flex: 1;
  display: flex;

  &__menu {
    position: fixed;
    left: 0.75rem;
    bottom: 4.5rem;
    z-index: 60;
    width: 264px;
    display: flex;
    flex-direction: column;
    gap: 0.9rem;
    padding: 1rem;
    border-radius: $radius-lg;
    background: $surface;
    border: 1px solid $border;
    box-shadow: $shadow-lg;
    color: $text;
    animation: cg-fade-in 0.15s ease-out;

    .segmented {
      display: flex;
      margin-top: 0.4rem;
    }
  }

  &__note {
    margin: 0;
    font-size: 11px;
  }
}

// Collapsed rail: icons only.
.app--collapsed {
  .rail__wordmark,
  .rail__section,
  .rail__link-text,
  .rail__tool-label,
  .session__text {
    display: none;
  }

  .rail__brand,
  .rail__link,
  .session {
    justify-content: center;
  }

  .rail__badge {
    position: absolute;
    top: 2px;
    right: 2px;
    min-width: 16px;
    font-size: 10px;
  }

  .rail__tools {
    flex-direction: column;
  }
}

@media (max-width: 900px) {
  .app,
  .app--collapsed {
    grid-template-columns: 72px minmax(0, 1fr);
  }

  .rail__wordmark,
  .rail__section,
  .rail__link-text,
  .rail__tool-label,
  .session__text {
    display: none;
  }

  .rail__brand,
  .rail__link,
  .session {
    justify-content: center;
  }

  .rail__tools {
    flex-direction: column;
  }
}
</style>
