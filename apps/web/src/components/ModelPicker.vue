<script setup lang="ts">
import AppIcon from "@/components/AppIcon.vue";
import { useModelPicker } from "@/composables/useModelPicker";

const {
  chatModels,
  activeModel,
  presets,
  isLoading,
  isSwitching,
  isPulling,
  installingModel,
  error,
  hasNoModels,
  ollamaUnavailable,
  ollamaDownloadUrl,
  formatSize,
  selectModel,
  isInstalled,
  isActive,
  presetAction,
  usePreset,
} = useModelPicker();
</script>

<template>
  <section class="panel model">
    <header class="panel__head">
      <div>
        <h2 class="panel__title">
          Model
        </h2>
        <p class="panel__sub">
          Local chat model used to write answers.
        </p>
      </div>
      <span
        class="tag"
        :class="ollamaUnavailable ? 'tag--blocked' : isSwitching || isPulling ? 'tag--redacted' : 'tag--allowed'"
      >{{ ollamaUnavailable ? "offline" : isPulling ? "downloading" : isSwitching ? "switching" : "ready" }}</span>
    </header>

    <div
      v-if="ollamaUnavailable"
      class="callout callout--err model__notice"
    >
      <AppIcon name="alert" />
      <div>
        <strong>Ollama is not running.</strong>
        <span class="muted"> Start it, then pick a model here. </span>
        <a
          :href="ollamaDownloadUrl"
          target="_blank"
          rel="noreferrer"
        >Download Ollama</a>
      </div>
    </div>

    <div
      v-else-if="hasNoModels"
      class="callout callout--info model__notice"
    >
      <AppIcon name="info" />
      <span>No chat model installed yet. Pick a preset below to download one.</span>
    </div>

    <label for="chat-model">Active model</label>
    <select
      id="chat-model"
      :value="activeModel"
      :disabled="isLoading || isSwitching || !chatModels.length"
      @change="selectModel(($event.target as HTMLSelectElement).value)"
    >
      <option
        v-if="!chatModels.length"
        value=""
      >
        {{ isLoading ? "Loading…" : "No chat models installed" }}
      </option>
      <option
        v-for="model in chatModels"
        :key="model.name"
        :value="model.name"
      >
        {{ model.name }}{{ formatSize(model.size_bytes) ? ` · ${formatSize(model.size_bytes)}` : "" }}
      </option>
    </select>

    <details class="model__presets">
      <summary>
        <AppIcon
          name="cpu"
          :size="15"
        />
        One-click models
      </summary>
      <ul class="model__list">
        <li
          v-for="preset in presets"
          :key="preset.name"
          class="preset"
          :class="{ 'preset--active': isActive(preset.name) }"
        >
          <span class="preset__text">
            <span class="preset__label">{{ preset.label }}</span>
            <span class="preset__meta">
              <code>{{ preset.name }}</code>
              · {{ isInstalled(preset.name) ? "installed" : preset.description }}
            </span>
          </span>
          <button
            class="btn btn--sm"
            type="button"
            :disabled="ollamaUnavailable || isLoading || isSwitching || isPulling || isActive(preset.name)"
            @click="usePreset(preset.name)"
          >
            {{ installingModel === preset.name ? "Installing…" : presetAction(preset.name) }}
          </button>
        </li>
      </ul>
      <p class="model__hint faint">
        Missing models download from Ollama, then become active. Dev-only.
      </p>
    </details>

    <p
      v-if="error"
      class="callout callout--err model__notice"
    >
      {{ error }}
    </p>
  </section>
</template>

<style scoped lang="scss">
@use "@/styles/tokens" as *;

.model {
  &__notice {
    margin: 0 0 0.85rem;
    font-size: 12.5px;
  }

  &__presets {
    margin-top: 0.85rem;

    summary {
      display: flex;
      align-items: center;
      gap: 0.4rem;
      cursor: pointer;
      color: $text-2;
      font-size: 12.5px;
      font-weight: 600;
    }
  }

  &__list {
    display: flex;
    flex-direction: column;
    gap: 0.35rem;
    margin: 0.6rem 0 0;
    padding: 0;
    list-style: none;
  }

  &__hint {
    margin: 0.5rem 0 0;
    font-size: 11.5px;
  }
}

.preset {
  display: flex;
  align-items: center;
  gap: 0.6rem;
  padding: 0.5rem 0.6rem;
  border: 1px solid $border;
  border-radius: $radius;
  background: $surface-2;

  &--active {
    border-color: tint($allowed, 50%);
    background: tint($allowed, 8%);
  }

  &__text {
    display: flex;
    flex-direction: column;
    min-width: 0;
    flex: 1;
    line-height: 1.3;
  }

  &__label {
    font-weight: 650;
    font-size: 13px;
  }

  &__meta {
    font-size: 11.5px;
    color: $text-3;
    @include truncate;
  }
}
</style>
