<script setup lang="ts">
import { toRef } from "vue";

import type { GuardedContext, RetrievedChunk } from "@/api/types";
import AppIcon from "@/components/AppIcon.vue";
import SanitizedHtml from "@/components/SanitizedHtml.vue";
import { useRagDrawer } from "@/composables/useRagDrawer";
import { classificationClass, outcomeClass, renderMd } from "@/lib/firewall";

const props = defineProps<{
  open: boolean;
  query: string;
  retrieved: RetrievedChunk[];
  guarded: GuardedContext;
}>();

const emit = defineEmits<{ close: [] }>();

const { documents, selectedDocument, inPromptCount, withheldCount, selectDocument, scorePercent } =
  useRagDrawer(toRef(props, "retrieved"), toRef(props, "guarded"));
</script>

<template>
  <Teleport
    v-if="open"
    to="body"
  >
    <div
      class="sheet__scrim"
      @click="emit('close')"
    />
    <aside
      class="sheet sources-sheet"
      role="dialog"
      aria-label="Source inspector"
      @keydown.esc="emit('close')"
    >
      <header class="sheet__head">
        <div>
          <span class="eyebrow">Source inspector</span>
          <h2 class="sheet__title">
            “{{ query }}”
          </h2>
          <p class="sheet__sub">
            Every source retrieval returned for this question, and what the firewall did with it
            for the identity that asked.
          </p>
        </div>
        <button
          class="btn btn--icon btn--subtle sheet__close"
          type="button"
          aria-label="Close source inspector"
          @click="emit('close')"
        >
          <AppIcon name="close" />
        </button>
      </header>

      <div class="sheet__toolbar">
        <div class="metrics">
          <span class="metrics__item"><strong>{{ documents.length }}</strong> documents</span>
          <span class="metrics__item"><strong>{{ retrieved.length }}</strong> chunks</span>
          <span class="metrics__item metrics__item--allowed"><strong>{{ inPromptCount }}</strong> reached the model</span>
          <span class="metrics__item metrics__item--blocked"><strong>{{ withheldCount }}</strong> withheld</span>
        </div>
        <span class="faint metrics__tip">Switch identity and ask again to see verdicts change.</span>
      </div>

      <div class="sheet__body">
        <nav
          class="sheet__list"
          aria-label="Retrieved documents"
        >
          <span class="list-label">Documents by relevance</span>
          <button
            v-for="document in documents"
            :key="document.docId"
            type="button"
            class="list-item"
            :class="{ 'list-item--active': document.docId === selectedDocument?.docId }"
            @click="selectDocument(document.docId)"
          >
            <span class="doc-row">
              <span
                class="dot"
                :class="document.anyWithheld ? (document.anyInPrompt ? 'dot--redacted' : 'dot--blocked') : 'dot--allowed'"
              />
              <code class="doc-row__id">{{ document.docId }}</code>
            </span>
            <span class="doc-row__meta">
              <span :class="classificationClass(document.classification)">{{ document.classification }}</span>
              <span class="faint">{{ document.chunks.length }} chunk(s)</span>
              <span
                class="faint doc-row__state"
              >{{ document.anyInPrompt ? "used" : "withheld" }}</span>
            </span>
          </button>
          <p
            v-if="!documents.length"
            class="faint sources-sheet__empty"
          >
            No sources yet — ask something in the console.
          </p>
        </nav>

        <section
          v-if="selectedDocument"
          class="sheet__detail"
        >
          <header class="doc-head">
            <div>
              <span class="eyebrow">Document</span>
              <h3 class="doc-head__title">
                <code>{{ selectedDocument.docId }}</code>
              </h3>
            </div>
            <div class="doc-head__badges">
              <span :class="classificationClass(selectedDocument.classification)">{{
                selectedDocument.classification
              }}</span>
              <span class="tag">tenant · {{ selectedDocument.tenant }}</span>
            </div>
          </header>

          <article
            v-for="chunk in selectedDocument.chunks"
            :key="chunk.id"
            class="passage"
            :class="`passage--${chunk.outcome}`"
          >
            <div class="passage__bar">
              <span :class="outcomeClass(chunk.outcome)">{{ chunk.outcome }}</span>
              <span class="passage__route">
                <AppIcon
                  :name="chunk.inPrompt ? 'eye' : 'eyeOff'"
                  :size="14"
                />
                {{ chunk.inPrompt ? "sent to the model" : "not sent to the model" }}
              </span>
              <span
                class="passage__score"
                :title="`relevance ${chunk.score.toFixed(3)}`"
              >
                <span class="faint">relevance</span>
                <span class="passage__meter"><span
                  class="passage__fill"
                  :style="{ width: scorePercent(chunk.score) + '%' }"
                /></span>
              </span>
            </div>
            <SanitizedHtml
              class="passage__text prose"
              :html="renderMd(chunk.text)"
            />
            <footer
              v-if="chunk.reasons.length || chunk.policies.length"
              class="passage__why"
            >
              <span
                v-for="policy in chunk.policies"
                :key="policy"
                class="tag tag--accent"
              >{{ policy }}</span>
              <span
                v-if="chunk.reasons.length"
                class="faint"
              >{{ chunk.reasons.join(" · ") }}</span>
            </footer>
            <code class="passage__id faint">{{ chunk.id }}</code>
          </article>
        </section>
      </div>
    </aside>
  </Teleport>
</template>

<style scoped lang="scss">
@use "@/styles/tokens" as *;

.metrics {
  display: flex;
  flex-wrap: wrap;
  gap: 0.4rem;

  &__item {
    padding: 0.25rem 0.65rem;
    border-radius: $radius-pill;
    background: $surface-2;
    border: 1px solid $border;
    font-size: 12.5px;
    color: $text-2;

    strong {
      color: $text;
      font-variant-numeric: tabular-nums;
    }

    &--allowed strong {
      color: $allowed;
    }

    &--blocked strong {
      color: $blocked;
    }
  }

  &__tip {
    font-size: 12px;
  }
}

.sources-sheet__empty {
  padding: 0.5rem;
}

.doc-row {
  display: flex;
  align-items: center;
  gap: 0.5rem;
  min-width: 0;

  &__id {
    background: none;
    padding: 0;
    font-size: 12px;
    font-weight: 600;
    @include truncate;
  }

  &__meta {
    display: flex;
    align-items: center;
    flex-wrap: wrap;
    gap: 0.4rem;
    padding-left: 1.05rem;
    font-size: 11.5px;
  }

  &__state {
    margin-left: auto;
  }
}

.doc-head {
  display: flex;
  align-items: flex-end;
  justify-content: space-between;
  gap: 1rem;
  flex-wrap: wrap;
  margin-bottom: 1rem;

  &__title {
    margin: 0.2rem 0 0;
    font-size: 16px;

    code {
      background: none;
      padding: 0;
    }
  }

  &__badges {
    display: flex;
    gap: 0.4rem;
  }
}

.passage {
  @include surface;
  position: relative;
  margin-bottom: 0.85rem;
  padding: 0.9rem 1rem 0.75rem;
  border-left: 4px solid $border-strong;

  &--allowed {
    border-left-color: $allowed;
  }

  &--redacted {
    border-left-color: $redacted;
  }

  &--blocked {
    border-left-color: $blocked;
    background: $surface-2;

    .passage__text {
      color: $text-3;
    }
  }

  &__bar {
    display: flex;
    align-items: center;
    flex-wrap: wrap;
    gap: 0.5rem 0.85rem;
    margin-bottom: 0.6rem;
  }

  &__route {
    display: inline-flex;
    align-items: center;
    gap: 0.3rem;
    font-size: 12px;
    color: $text-2;
  }

  &__score {
    display: inline-flex;
    align-items: center;
    gap: 0.4rem;
    margin-left: auto;
    font-size: 11px;
  }

  &__meter {
    display: inline-block;
    width: 84px;
    height: 6px;
    overflow: hidden;
    border-radius: $radius-pill;
    background: $sunken;
  }

  &__fill {
    display: block;
    height: 100%;
    border-radius: inherit;
    background: $accent;
  }

  &__text {
    font-size: 13.5px;
  }

  &__why {
    display: flex;
    align-items: center;
    flex-wrap: wrap;
    gap: 0.4rem;
    margin-top: 0.5rem;
    padding-top: 0.5rem;
    border-top: 1px dashed $border;
    font-size: 12px;
  }

  &__id {
    display: block;
    margin-top: 0.45rem;
    padding: 0;
    background: none;
    font-size: 10.5px;
  }
}
</style>
