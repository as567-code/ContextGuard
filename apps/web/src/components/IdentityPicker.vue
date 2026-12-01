<script setup lang="ts">
import AppIcon from "@/components/AppIcon.vue";
import { useIdentityPicker } from "@/composables/useIdentityPicker";

const {
  auth,
  tokenDraft,
  isMinting,
  mintError,
  identities,
  activeIdentity,
  mintHint,
  canSaveToken,
  selectIdentity,
  saveToken,
  removeToken,
  generateToken,
} = useIdentityPicker();
</script>

<template>
  <section class="panel identity">
    <header class="panel__head">
      <div>
        <h2 class="panel__title">
          Identity
        </h2>
        <p class="panel__sub">
          Who is asking. The signed token is the only identity the API trusts.
        </p>
      </div>
      <span
        class="tag"
        :class="auth.isAuthenticated ? 'tag--allowed' : 'tag--redacted'"
      >{{ auth.isAuthenticated ? "token set" : "no token" }}</span>
    </header>

    <div
      class="identity__list"
      role="radiogroup"
      aria-label="Demo identity"
    >
      <button
        v-for="identity in identities"
        :key="identity.sub"
        type="button"
        role="radio"
        class="identity__option"
        :class="{ 'identity__option--active': identity.sub === auth.activeSub }"
        :aria-checked="identity.sub === auth.activeSub"
        @click="selectIdentity(identity.sub)"
      >
        <span
          class="avatar"
          :class="{ 'avatar--contoso': identity.tenant === 'contoso' }"
        >{{ identity.sub.slice(0, 2) }}</span>
        <span class="identity__text">
          <span class="identity__sub">{{ identity.sub }}</span>
          <span class="identity__meta">
            {{ identity.role }} · {{ identity.tenant }}
            <span
              v-for="group in identity.groups"
              :key="group"
              class="identity__group"
            >{{ group }}</span>
          </span>
        </span>
        <span
          v-if="auth.wallet[identity.sub]"
          class="identity__key"
          title="A token is saved for this identity"
        >
          <AppIcon
            name="key"
            :size="14"
          />
        </span>
      </button>
    </div>

    <div
      v-if="auth.slotMismatch"
      class="callout callout--warn identity__warn"
    >
      <AppIcon name="alert" />
      <span>
        This token decodes as <code>{{ auth.identity?.sub }}</code>, not the selected
        <code>{{ auth.activeSub }}</code>. The API trusts the token, not this list.
      </span>
    </div>

    <div class="identity__token">
      <template v-if="auth.isAuthenticated">
        <div class="identity__status">
          <AppIcon
            name="check"
            :size="16"
          />
          <span class="identity__label">{{ auth.label }}</span>
        </div>
        <button
          class="btn btn--sm btn--subtle btn--danger"
          type="button"
          @click="removeToken"
        >
          Remove
        </button>
      </template>

      <template v-else>
        <button
          class="btn btn--primary btn--block"
          type="button"
          :disabled="isMinting"
          @click="generateToken"
        >
          <AppIcon name="key" />
          {{ isMinting ? "Generating…" : `Generate token for ${activeIdentity?.sub}` }}
        </button>
        <p class="identity__hint faint">
          Dev-only. Disabled when a real signing secret is configured.
        </p>

        <p
          v-if="mintError"
          class="callout callout--err identity__warn"
        >
          {{ mintError }}
        </p>

        <details class="identity__manual">
          <summary>Paste a token instead</summary>
          <label for="token-paste">Mint with the CLI, then paste it</label>
          <pre class="identity__cmd">{{ mintHint }}</pre>
          <textarea
            id="token-paste"
            v-model="tokenDraft"
            rows="2"
            placeholder="eyJhbGciOi..."
          />
          <button
            class="btn btn--sm identity__save"
            type="button"
            :disabled="!canSaveToken"
            @click="saveToken"
          >
            Save token
          </button>
        </details>
      </template>
    </div>
  </section>
</template>

<style scoped lang="scss">
@use "@/styles/tokens" as *;

.identity {
  &__list {
    display: flex;
    flex-direction: column;
    gap: 0.3rem;
  }

  &__option {
    display: flex;
    align-items: center;
    gap: 0.65rem;
    width: 100%;
    padding: 0.45rem 0.55rem;
    border: 1px solid transparent;
    border-radius: $radius;
    background: transparent;
    text-align: left;

    &:hover {
      background: $surface-2;
      border-color: $border;
    }

    &--active {
      background: $accent-soft;
      border-color: tint($accent, 45%);

      &:hover {
        background: $accent-soft;
        border-color: tint($accent, 60%);
      }
    }
  }

  &__text {
    display: flex;
    flex-direction: column;
    min-width: 0;
    line-height: 1.3;
  }

  &__sub {
    font-family: $mono;
    font-size: 12.5px;
    font-weight: 600;
    @include truncate;
  }

  &__meta {
    display: flex;
    align-items: center;
    gap: 0.35rem;
    font-size: 11.5px;
    color: $text-3;
  }

  &__group {
    padding: 0 0.35rem;
    border-radius: 5px;
    background: tint($accent, 14%);
    color: $accent-strong;
    font-size: 10.5px;
    font-weight: 650;
  }

  &__key {
    margin-left: auto;
    color: $allowed;
  }

  &__token {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    justify-content: space-between;
    gap: 0.5rem;
    margin-top: 0.9rem;
    padding-top: 0.9rem;
    border-top: 1px solid $border;
  }

  &__status {
    display: flex;
    align-items: center;
    gap: 0.4rem;
    min-width: 0;
    color: $allowed;
  }

  &__label {
    font-family: $mono;
    font-size: 11.5px;
    color: $text-2;
    @include truncate;
  }

  &__hint {
    width: 100%;
    margin: 0;
    font-size: 11.5px;
  }

  &__warn {
    margin: 0.75rem 0 0;
    width: 100%;
    font-size: 12.5px;
  }

  &__manual {
    width: 100%;

    summary {
      cursor: pointer;
      color: $text-2;
      font-size: 12.5px;
      font-weight: 600;
    }

    label {
      margin-top: 0.6rem;
    }
  }

  &__cmd {
    margin: 0 0 0.4rem;
    padding: 0.4rem 0.6rem;
    border-radius: $radius-sm;
    background: $sunken;
    color: $text-2;
    font-size: 12px;
  }

  &__save {
    margin-top: 0.45rem;
  }
}
</style>
