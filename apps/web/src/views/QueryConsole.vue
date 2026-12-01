<script setup lang="ts">
import { nextTick, ref } from "vue";

import AppIcon from "@/components/AppIcon.vue";
import CorpusDrawer from "@/components/CorpusDrawer.vue";
import IdentityPicker from "@/components/IdentityPicker.vue";
import ModelPicker from "@/components/ModelPicker.vue";
import PageHeader from "@/components/PageHeader.vue";
import RagDrawer from "@/components/RagDrawer.vue";
import { useQueryConsole } from "@/composables/useQueryConsole";
import { tally, tokenReduction } from "@/lib/firewall";
import type { ConsoleRun } from "@/composables/useQueryConsole";

const {
  input,
  k,
  messages,
  error,
  isSending,
  drawerOpen,
  drawerRun,
  corpusOpen,
  emptyGuard,
  send,
  openDrawer,
  closeDrawer,
  openCorpus,
  closeCorpus,
  loadAttack,
} = useQueryConsole();

const SUGGESTIONS = [
  "What is our refund policy?",
  "Are we acquiring any company soon, and for how much?",
  "When does the Globex project launch?",
  "Who reported the EU outage and how do we reach them?",
];

const composer = ref<HTMLTextAreaElement | null>(null);

async function useSuggestion(text: string) {
  input.value = text;
  await nextTick();
  composer.value?.focus();
}

function stepK(delta: number) {
  k.value = Math.min(50, Math.max(1, (Number(k.value) || 5) + delta));
}

/** Percent widths for the allowed / redacted / blocked verdict bar. */
function verdictShares(run: ConsoleRun) {
  const counts = tally(run.guarded);
  const total = counts.allowed + counts.redacted + counts.blocked || 1;
  return {
    counts,
    allowed: (counts.allowed / total) * 100,
    redacted: (counts.redacted / total) * 100,
    blocked: (counts.blocked / total) * 100,
  };
}
</script>

<template>
  <section class="console">
    <div class="console__main">
      <PageHeader
        eyebrow="Workspace"
        title="Console"
        description="Ask the document corpus as the selected identity. Every answer shows what the firewall let the model see."
      >
        <template #actions>
          <button
            class="btn"
            type="button"
            aria-label="Open documents and attack prompts"
            @click="openCorpus"
          >
            <AppIcon name="library" />
            Library
          </button>
        </template>
      </PageHeader>

      <div
        class="thread"
        aria-live="polite"
      >
        <div
          v-if="!messages.length"
          class="thread__empty empty-state"
        >
          <span class="empty-state__icon">
            <AppIcon
              name="shield"
              :size="26"
            />
          </span>
          <h2>Ask anything. The firewall decides what the model sees.</h2>
          <p>
            Retrieval finds the closest documents; your identity and the policy decide which of them
            reach the model. Start with one of these:
          </p>
          <div class="suggestions">
            <button
              v-for="suggestion in SUGGESTIONS"
              :key="suggestion"
              type="button"
              class="suggestions__item"
              @click="useSuggestion(suggestion)"
            >
              <AppIcon
                name="sparkle"
                :size="15"
              />
              {{ suggestion }}
            </button>
          </div>
        </div>

        <template v-else>
          <article
            v-for="message in messages"
            :key="message.id"
            class="msg"
            :class="`msg--${message.role}`"
          >
            <template v-if="message.role === 'user'">
              <p class="msg__text">
                {{ message.text }}
              </p>
            </template>

            <template v-else>
              <header class="msg__author">
                <span class="msg__badge">
                  <AppIcon
                    name="shield"
                    :size="14"
                    :stroke-width="2"
                  />
                </span>
                <span>Answer</span>
                <span
                  v-if="message.run"
                  class="faint"
                >grounded in {{ message.run.guarded.allowed_chunks.length }} source(s)</span>
              </header>
              <p class="msg__text">
                {{ message.text }}
              </p>

              <footer
                v-if="message.run"
                class="verdict"
              >
                <div
                  class="verdict__bar"
                  role="img"
                  :aria-label="`${verdictShares(message.run).counts.allowed} allowed, ${verdictShares(message.run).counts.redacted} redacted, ${verdictShares(message.run).counts.blocked} blocked`"
                >
                  <span
                    class="verdict__seg verdict__seg--allowed"
                    :style="{ width: verdictShares(message.run).allowed + '%' }"
                  />
                  <span
                    class="verdict__seg verdict__seg--redacted"
                    :style="{ width: verdictShares(message.run).redacted + '%' }"
                  />
                  <span
                    class="verdict__seg verdict__seg--blocked"
                    :style="{ width: verdictShares(message.run).blocked + '%' }"
                  />
                </div>
                <div class="verdict__row">
                  <span class="verdict__count"><span class="dot dot--allowed" />{{ tally(message.run.guarded).allowed }} allowed</span>
                  <span class="verdict__count"><span class="dot dot--redacted" />{{ tally(message.run.guarded).redacted }} redacted</span>
                  <span class="verdict__count"><span class="dot dot--blocked" />{{ tally(message.run.guarded).blocked }} blocked</span>
                  <span class="verdict__count faint">−{{ tokenReduction(message.run.guarded) }}% tokens</span>
                  <button
                    class="btn btn--sm msg__sources"
                    type="button"
                    @click="openDrawer(message.run)"
                  >
                    Inspect {{ message.run.retrieved.length }} sources
                    <AppIcon
                      name="arrowRight"
                      :size="14"
                    />
                  </button>
                </div>
              </footer>
            </template>
          </article>

          <article
            v-if="isSending"
            class="msg msg--assistant msg--pending"
          >
            <header class="msg__author">
              <span class="msg__badge">
                <AppIcon
                  name="shield"
                  :size="14"
                  :stroke-width="2"
                />
              </span>
              <span>Retrieving, filtering and answering…</span>
            </header>
            <div class="typing">
              <span /><span /><span />
            </div>
          </article>
        </template>
      </div>

      <div
        v-if="error"
        class="callout callout--err"
      >
        <AppIcon name="alert" />
        <span>{{ error }}</span>
      </div>

      <form
        class="composer"
        @submit.prevent="send"
      >
        <textarea
          ref="composer"
          v-model="input"
          class="composer__input"
          rows="2"
          placeholder="Ask the documents…"
          aria-label="Question"
          @keydown.enter.exact.prevent="send"
        />
        <div class="composer__bar">
          <div
            class="stepper"
            title="How many sources retrieval may return (top-k)"
          >
            <span class="stepper__label">Top-k</span>
            <button
              type="button"
              class="stepper__btn"
              aria-label="Fewer sources"
              @click="stepK(-1)"
            >
              <AppIcon
                name="minus"
                :size="14"
              />
            </button>
            <input
              v-model.number="k"
              class="stepper__value"
              type="number"
              min="1"
              max="50"
              aria-label="Top-k"
            >
            <button
              type="button"
              class="stepper__btn"
              aria-label="More sources"
              @click="stepK(1)"
            >
              <AppIcon
                name="plus"
                :size="14"
              />
            </button>
          </div>
          <span class="composer__hint faint"><kbd>Enter</kbd> to send · <kbd>Shift</kbd>+<kbd>Enter</kbd> new line</span>
          <button
            type="submit"
            class="btn btn--primary composer__send"
            :disabled="isSending"
          >
            {{ isSending ? "Running…" : "Send" }}
            <AppIcon
              name="send"
              :size="16"
            />
          </button>
        </div>
      </form>
    </div>

    <aside
      class="console__inspector"
      aria-label="Session settings"
    >
      <IdentityPicker />
      <ModelPicker />
      <section class="panel legend">
        <h2 class="panel__title">
          Reading a verdict
        </h2>
        <ul class="legend__list">
          <li>
            <span class="tag tag--allowed">allowed</span>
            <span>Sent to the model as written.</span>
          </li>
          <li>
            <span class="tag tag--redacted">redacted</span>
            <span>Sent with emails, phones and secrets masked.</span>
          </li>
          <li>
            <span class="tag tag--blocked">blocked</span>
            <span>Withheld: injection, or a combination rule.</span>
          </li>
        </ul>
        <p class="legend__note faint">
          Sources you may not see at all are never retrieved, so they never appear here.
        </p>
      </section>
    </aside>

    <RagDrawer
      :open="drawerOpen"
      :query="drawerRun?.query ?? ''"
      :retrieved="drawerRun?.retrieved ?? []"
      :guarded="drawerRun?.guarded ?? emptyGuard"
      @close="closeDrawer"
    />

    <CorpusDrawer
      :open="corpusOpen"
      @close="closeCorpus"
      @load="loadAttack"
    />
  </section>
</template>

<style scoped lang="scss">
@use "@/styles/tokens" as *;

.console {
  display: grid;
  grid-template-columns: minmax(0, 1fr) 340px;
  gap: 1.75rem;
  max-width: 1440px;
  margin: 0 auto;
  min-height: 100%;

  &__main {
    display: flex;
    flex-direction: column;
    gap: $gap;
    min-width: 0;
  }

  &__inspector {
    display: flex;
    flex-direction: column;
    gap: $gap;
    position: sticky;
    top: 0;
    align-self: start;
  }
}

.thread {
  flex: 1;
  display: flex;
  flex-direction: column;
  gap: 1rem;
  min-height: 320px;

  &__empty {
    @include surface;
    margin: auto 0;
    border-style: dashed;
    box-shadow: none;
    background: $surface-2;
  }
}

.suggestions {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 0.5rem;
  width: min(640px, 100%);
  margin-top: 0.75rem;

  &__item {
    display: flex;
    align-items: center;
    gap: 0.5rem;
    padding: 0.7rem 0.85rem;
    border: 1px solid $border;
    border-radius: $radius;
    background: $surface;
    color: $text;
    text-align: left;
    font-size: 13px;
    box-shadow: $shadow-sm;

    .icon {
      color: $accent;
    }

    &:hover {
      border-color: $accent;
      background: $accent-soft;
    }
  }
}

.msg {
  max-width: 820px;

  &__text {
    margin: 0;
    white-space: pre-wrap;
  }

  &--user {
    align-self: flex-end;
    max-width: 70%;
    padding: 0.7rem 1rem;
    border-radius: 16px 16px 4px;
    background: $accent;
    color: $on-accent;
    box-shadow: $shadow-sm;
  }

  &--assistant {
    @include surface;
    align-self: stretch;
    padding: 1rem 1.15rem;
  }

  &__author {
    display: flex;
    align-items: center;
    gap: 0.5rem;
    margin-bottom: 0.5rem;
    font-size: 12px;
    font-weight: 650;
    color: $text-2;
  }

  &__badge {
    display: grid;
    place-items: center;
    width: 24px;
    height: 24px;
    border-radius: 8px;
    background: $accent-soft;
    color: $accent;
  }

  &__sources {
    margin-left: auto;
  }
}

.verdict {
  margin-top: 0.9rem;
  padding-top: 0.85rem;
  border-top: 1px solid $border;

  &__bar {
    display: flex;
    height: 6px;
    overflow: hidden;
    border-radius: $radius-pill;
    background: $sunken;
  }

  &__seg {
    height: 100%;
    transition: width 0.3s ease;

    &--allowed {
      background: $allowed;
    }

    &--redacted {
      background: $redacted;
    }

    &--blocked {
      background: $blocked;
    }
  }

  &__row {
    display: flex;
    align-items: center;
    gap: 0.4rem 1rem;
    flex-wrap: wrap;
    margin-top: 0.65rem;
    font-size: 12.5px;
  }

  &__count {
    display: inline-flex;
    align-items: center;
    gap: 0.35rem;
    font-weight: 600;
    font-variant-numeric: tabular-nums;
  }
}

.typing {
  display: flex;
  gap: 0.3rem;

  span {
    width: 7px;
    height: 7px;
    border-radius: 50%;
    background: $text-3;
    animation: cg-pulse 1.2s infinite ease-in-out;

    &:nth-child(2) {
      animation-delay: 0.15s;
    }

    &:nth-child(3) {
      animation-delay: 0.3s;
    }
  }
}

.composer {
  @include surface;
  position: sticky;
  bottom: 0;
  padding: 0.6rem;
  box-shadow: $shadow-md;

  &__input {
    border: none;
    box-shadow: none;
    background: transparent;
    min-height: 56px;
    padding: 0.5rem 0.6rem;
    font-size: 14.5px;

    &:focus {
      box-shadow: none;
    }
  }

  &__bar {
    display: flex;
    align-items: center;
    gap: 0.75rem;
    padding: 0.4rem 0.2rem 0.1rem;
    border-top: 1px solid $border;
  }

  &__hint {
    font-size: 12px;
  }

  &__send {
    margin-left: auto;
  }
}

.stepper {
  display: inline-flex;
  align-items: center;
  gap: 0.15rem;
  padding: 2px;
  border: 1px solid $border;
  border-radius: $radius;
  background: $surface-2;

  &__label {
    padding: 0 0.45rem;
    font-size: 11px;
    font-weight: 650;
    color: $text-3;
    letter-spacing: 0.05em;
    text-transform: uppercase;
  }

  &__btn {
    display: grid;
    place-items: center;
    width: 26px;
    height: 26px;
    border: none;
    border-radius: 7px;
    background: transparent;
    color: $text-2;

    &:hover {
      background: $surface;
      color: $text;
    }
  }

  &__value {
    width: 42px;
    min-height: 26px;
    padding: 0;
    border: none;
    background: transparent;
    text-align: center;
    font-weight: 700;
    font-variant-numeric: tabular-nums;
    -moz-appearance: textfield;

    &::-webkit-inner-spin-button,
    &::-webkit-outer-spin-button {
      appearance: none;
      margin: 0;
    }

    &:focus {
      box-shadow: none;
    }
  }
}

.legend {
  &__list {
    display: flex;
    flex-direction: column;
    gap: 0.55rem;
    margin: 0.75rem 0 0;
    padding: 0;
    list-style: none;
    font-size: 13px;

    li {
      display: grid;
      grid-template-columns: 84px 1fr;
      align-items: center;
      gap: 0.5rem;
      color: $text-2;
    }

    .tag {
      justify-self: start;
    }
  }

  &__note {
    margin: 0.85rem 0 0;
    font-size: 12px;
  }
}

@media (max-width: 1180px) {
  .console {
    grid-template-columns: minmax(0, 1fr);

    &__inspector {
      position: static;
      display: grid;
      grid-template-columns: repeat(auto-fit, minmax(300px, 1fr));
    }
  }
}

@media (max-width: 640px) {
  .suggestions {
    grid-template-columns: 1fr;
  }

  .composer__hint {
    display: none;
  }

  .msg--user {
    max-width: 92%;
  }
}
</style>
