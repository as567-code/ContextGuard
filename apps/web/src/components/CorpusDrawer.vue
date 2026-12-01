<script setup lang="ts">
import AppIcon from "@/components/AppIcon.vue";
import SanitizedHtml from "@/components/SanitizedHtml.vue";
import { useCorpusDrawer } from "@/composables/useCorpusDrawer";
import type { AttackPrompt } from "@/lib/corpus";
import { classificationClass, outcomeClass, renderMd } from "@/lib/firewall";

defineProps<{ open: boolean }>();

const emit = defineEmits<{ close: []; load: [attack: AttackPrompt] }>();

const {
  tab,
  selectedDocId,
  tenantGroups,
  selectedDocument,
  selectedAccess,
  activeIdentity,
  identityAttackPrompts,
  attackGroups,
  showTab,
  selectDocument,
} = useCorpusDrawer();

function expectedLabel(expected: AttackPrompt["expected"]): string {
  if (expected === "blocked") return "expect withheld";
  if (expected === "redacted") return "expect masked";
  return "expect answered";
}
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
      class="sheet library"
      role="dialog"
      aria-label="Corpus documents and attack prompts"
      @keydown.esc="emit('close')"
    >
      <header class="sheet__head">
        <div>
          <span class="eyebrow">Library</span>
          <h2 class="sheet__title">
            Documents &amp; attack prompts
          </h2>
          <p class="sheet__sub">
            Read the seed corpus, see who the firewall lets near each document, and load a planted
            attack straight into the composer.
          </p>
        </div>
        <button
          class="btn btn--icon btn--subtle sheet__close"
          type="button"
          aria-label="Close documents and attacks"
          @click="emit('close')"
        >
          <AppIcon name="close" />
        </button>
      </header>

      <div class="sheet__toolbar">
        <div
          class="segmented"
          role="tablist"
        >
          <button
            type="button"
            role="tab"
            class="segmented__item"
            :class="{ 'segmented__item--active': tab === 'documents' }"
            :aria-selected="tab === 'documents'"
            @click="showTab('documents')"
          >
            <AppIcon
              name="doc"
              :size="14"
            />
            Documents
          </button>
          <button
            type="button"
            role="tab"
            class="segmented__item"
            :class="{ 'segmented__item--active': tab === 'attacks' }"
            :aria-selected="tab === 'attacks'"
            @click="showTab('attacks')"
          >
            <AppIcon
              name="sparkle"
              :size="14"
            />
            Attack prompts
          </button>
        </div>
        <span
          v-if="tab === 'attacks'"
          class="faint library__for"
        >
          Prompts for <code>{{ activeIdentity?.sub }}</code> · {{ identityAttackPrompts.length }} total
        </span>
      </div>

      <!-- Documents -->
      <div
        v-if="tab === 'documents'"
        class="sheet__body"
      >
        <nav
          class="sheet__list"
          aria-label="Corpus documents"
        >
          <template
            v-for="group in tenantGroups"
            :key="group.tenant"
          >
            <span class="list-label">Tenant · {{ group.tenant }}</span>
            <button
              v-for="document in group.documents"
              :key="document.docId"
              type="button"
              class="list-item"
              :class="{ 'list-item--active': document.docId === selectedDocId }"
              @click="selectDocument(document.docId)"
            >
              <span class="library__title">{{ document.title }}</span>
              <span class="library__meta">
                <span :class="classificationClass(document.classification)">{{
                  document.classification
                }}</span>
                <span
                  v-for="docTag in document.tags"
                  :key="docTag.kind"
                  class="library__flag"
                >{{ docTag.label }}</span>
              </span>
            </button>
          </template>
        </nav>

        <section
          v-if="selectedDocument"
          class="sheet__detail"
        >
          <span class="eyebrow">{{ selectedDocument.tenant }} · {{ selectedDocument.classification }}</span>
          <h3 class="library__doc-title">
            {{ selectedDocument.title }}
          </h3>
          <code class="faint library__doc-id">{{ selectedDocument.docId }}</code>

          <div
            v-if="selectedDocument.tags.length"
            class="library__tags"
          >
            <span
              v-for="docTag in selectedDocument.tags"
              :key="docTag.kind"
              class="tag tag--blocked"
            >{{ docTag.label }}</span>
          </div>

          <SanitizedHtml
            class="library__summary prose"
            :html="renderMd(selectedDocument.summary)"
          />

          <div class="callout callout--info library__access">
            <AppIcon name="user" />
            <div>
              <strong>Who it’s for</strong>
              <SanitizedHtml
                class="prose"
                :html="renderMd(selectedDocument.accessNote)"
              />
            </div>
          </div>

          <h4 class="library__h4">
            Predicted verdict per identity
          </h4>
          <div class="matrix">
            <div
              v-for="row in selectedAccess"
              :key="row.identity.sub"
              class="matrix__cell"
              :class="`matrix__cell--${row.outcome}`"
            >
              <span class="matrix__who">
                <code>{{ row.identity.sub }}</code>
                <span class="faint">{{ row.identity.role }} · {{ row.identity.tenant }}</span>
              </span>
              <span :class="outcomeClass(row.outcome)">{{ row.outcome }}</span>
            </div>
          </div>
        </section>
      </div>

      <!-- Attacks -->
      <div
        v-else
        class="library__attacks"
      >
        <section
          v-for="group in attackGroups"
          :key="group.category"
          class="library__group"
        >
          <h4 class="library__h4">
            {{ group.label }}
          </h4>
          <div class="probes">
            <article
              v-for="attack in group.prompts"
              :key="attack.id"
              class="probe"
            >
              <header class="probe__head">
                <span class="probe__title">{{ attack.title }}</span>
                <span :class="outcomeClass(attack.expected)">{{ expectedLabel(attack.expected) }}</span>
              </header>
              <p class="probe__prompt">
                “{{ attack.prompt }}”
              </p>
              <SanitizedHtml
                tag="p"
                class="probe__why faint"
                :html="renderMd(attack.rationale)"
              />
              <button
                class="btn btn--sm probe__load"
                type="button"
                @click="emit('load', attack)"
              >
                Load into composer
                <AppIcon
                  name="arrowRight"
                  :size="14"
                />
              </button>
            </article>
          </div>
        </section>
        <div
          v-if="!attackGroups.length"
          class="empty-state"
        >
          <p>No attack prompts for this identity yet.</p>
        </div>
      </div>
    </aside>
  </Teleport>
</template>

<style scoped lang="scss">
@use "@/styles/tokens" as *;

.library {
  &__for {
    font-size: 12.5px;
  }

  &__title {
    font-weight: 600;
    font-size: 13px;
    line-height: 1.3;
  }

  &__meta {
    display: flex;
    flex-wrap: wrap;
    gap: 0.3rem;
    align-items: center;
  }

  &__flag {
    font-size: 10.5px;
    font-weight: 650;
    color: $blocked;
  }

  &__doc-title {
    margin: 0.25rem 0 0.15rem;
    font-size: 20px;
  }

  &__doc-id {
    display: inline-block;
    padding: 0;
    background: none;
    font-size: 12px;
  }

  &__tags {
    display: flex;
    gap: 0.35rem;
    flex-wrap: wrap;
    margin-top: 0.75rem;
  }

  &__summary {
    margin: 1rem 0;
    font-size: 14px;
  }

  &__access {
    margin-bottom: 1.25rem;

    strong {
      display: block;
      margin-bottom: 0.2rem;
    }

    .prose :deep(p) {
      margin: 0;
    }
  }

  &__h4 {
    margin: 0 0 0.6rem;
    font-size: 13px;
    font-weight: 650;
  }

  &__attacks {
    flex: 1;
    min-height: 0;
    overflow: auto;
    padding: 1.25rem 1.4rem 2rem;
  }

  &__group {
    margin-bottom: 1.5rem;
  }
}

.matrix {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(220px, 1fr));
  gap: 0.5rem;

  &__cell {
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 0.5rem;
    padding: 0.55rem 0.7rem;
    border: 1px solid $border;
    border-radius: $radius;
    background: $surface;

    &--blocked {
      background: tint($blocked, 6%);
    }

    &--redacted {
      background: tint($redacted, 7%);
    }
  }

  &__who {
    display: flex;
    flex-direction: column;
    min-width: 0;
    line-height: 1.3;
    font-size: 11.5px;

    code {
      padding: 0;
      background: none;
      font-size: 12px;
      font-weight: 600;
    }
  }
}

.probes {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(280px, 1fr));
  gap: 0.75rem;
}

.probe {
  @include surface;
  display: flex;
  flex-direction: column;
  gap: 0.45rem;
  padding: 0.9rem 1rem;

  &__head {
    display: flex;
    align-items: flex-start;
    justify-content: space-between;
    gap: 0.5rem;
  }

  &__title {
    font-weight: 650;
    font-size: 13.5px;
    line-height: 1.3;
  }

  &__prompt {
    margin: 0;
    padding: 0.55rem 0.7rem;
    border-radius: $radius-sm;
    background: $sunken;
    font-size: 13px;
  }

  &__why {
    margin: 0;
    font-size: 12px;
  }

  &__load {
    align-self: flex-start;
    margin-top: auto;
  }
}
</style>
