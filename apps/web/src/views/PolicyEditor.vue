<script setup lang="ts">
import { ref } from "vue";

import AppIcon from "@/components/AppIcon.vue";
import PageHeader from "@/components/PageHeader.vue";
import { useMonacoPolicy } from "@/composables/useMonacoPolicy";
import {
  CHANGE_META,
  CHANGE_ORDER,
  statusLabel,
  usePolicyPreview,
} from "@/composables/usePolicyPreview";

const host = ref<HTMLElement | null>(null);
const {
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
} = useMonacoPolicy(host);
const { result, loading, error, showUnchanged, totalChanged, scenarios, run } =
  usePolicyPreview();

function preview() {
  void run(getValue());
}

function statusTone(status: string): string {
  if (status === "allowed") return "tag--allowed";
  if (status === "redacted") return "tag--redacted";
  return "tag--blocked";
}

function effectTone(effect: string): string {
  if (effect === "allow") return "tag--allowed";
  if (effect === "redact") return "tag--redacted";
  return "tag--blocked";
}
</script>

<template>
  <section class="policy">
    <PageHeader
      eyebrow="Governance"
      title="Policy"
      description="The rulebook the firewall enforces. Edit a draft here and preview its effect on real questions before anyone publishes it."
    >
      <template #actions>
        <button
          v-if="source === 'active'"
          class="btn btn--subtle"
          type="button"
          @click="resetToActive"
        >
          <AppIcon name="refresh" />
          Reset to active
        </button>
        <button
          class="btn"
          type="button"
          @click="download"
        >
          <AppIcon name="download" />
          Download YAML
        </button>
        <button
          class="btn btn--primary"
          type="button"
          :disabled="!isValid || loading"
          title="Compare this draft with the active policy across the demo identities and questions"
          @click="preview"
        >
          <AppIcon name="play" />
          {{ loading ? "Previewing…" : "Preview changes" }}
        </button>
      </template>
    </PageHeader>

    <div class="policy__layout">
      <section class="editor-panel panel">
        <div class="editor-panel__bar">
          <span class="editor-panel__file">
            <AppIcon
              name="doc"
              :size="15"
            />
            <code>{{ source === "active" ? activePath : "sample-policy.yaml" }}</code>
            <span
              class="tag"
              :class="source === 'active' ? 'tag--accent' : ''"
            >{{ source === "active" ? "active policy" : "sample" }}</span>
          </span>
          <span
            v-if="parseError"
            class="tag tag--blocked"
          >YAML error</span>
          <span
            v-else-if="isValid"
            class="tag tag--allowed"
          >valid · {{ ruleCount }} rule(s)</span>
          <span
            v-else
            class="tag tag--redacted"
          >{{ errors.length }} schema issue(s)</span>
        </div>
        <div
          ref="host"
          class="editor-panel__editor"
        />
        <div
          v-if="parseError"
          class="editor-panel__errors editor-panel__errors--err"
        >
          <AppIcon name="alert" />
          <span>{{ parseError }}</span>
        </div>
        <ul
          v-else-if="errors.length"
          class="editor-panel__errors"
        >
          <li
            v-for="(issue, index) in errors"
            :key="index"
          >
            <code>{{ issue.path }}</code> {{ issue.message }}
          </li>
        </ul>
      </section>

      <aside class="policy__side">
        <section class="panel">
          <header class="panel__head">
            <div>
              <h2 class="panel__title">
                Rule outline
              </h2>
              <p class="panel__sub">
                Highest priority first; the first matching rule wins.
              </p>
            </div>
          </header>
          <p
            v-if="defaultEffect"
            class="outline__default"
          >
            No rule matches → <span :class="['tag', effectTone(defaultEffect)]">{{ defaultEffect }}</span>
          </p>
          <ol class="outline">
            <li
              v-for="item in outline"
              :key="item.id"
              class="outline__item"
              :class="{ 'outline__item--combo': item.kind === 'combination' }"
            >
              <span class="outline__top">
                <code class="outline__id">{{ item.id }}</code>
                <span :class="['tag', effectTone(item.effect)]">{{ item.effect }}</span>
              </span>
              <span class="outline__desc faint">
                <template v-if="item.kind === 'combination'">Cross-document · </template>
                <template v-else>Priority {{ item.priority }} · </template>
                {{ item.description || "No description." }}
              </span>
            </li>
            <li
              v-if="!outline.length"
              class="faint"
            >
              No rules yet.
            </li>
          </ol>
        </section>

        <section class="panel panel--quiet">
          <h2 class="panel__title">
            How preview works
          </h2>
          <ul class="howto">
            <li>Runs ten identity × question scenarios through the active policy and your draft.</li>
            <li>Uses real retrieval for each policy, but never calls the model.</li>
            <li>Nothing is published. To change the live rules, edit the policy file.</li>
          </ul>
        </section>
      </aside>
    </div>

    <div
      v-if="error"
      class="callout callout--err"
      data-test="preview-error"
    >
      <AppIcon name="alert" />
      <span>Preview failed: {{ error }}</span>
    </div>

    <section
      v-if="result"
      class="preview panel"
      data-test="preview"
    >
      <header class="panel__head">
        <div>
          <h2 class="panel__title">
            Change preview
          </h2>
          <p class="panel__sub">
            Draft vs active policy over {{ result.scenarios.length }} scenarios, top {{ result.k }}
            sources each. Nothing has been published.
          </p>
        </div>
        <label class="preview__toggle">
          <input
            v-model="showUnchanged"
            type="checkbox"
          >
          Show unchanged
        </label>
      </header>

      <div class="preview__stats">
        <div
          v-for="kind in CHANGE_ORDER"
          :key="kind"
          class="stat"
          :class="{
            'stat--allowed': kind === 'now_visible' || kind === 'now_unmasked',
            'stat--redacted': kind === 'now_masked',
            'stat--blocked': kind === 'now_withheld',
          }"
        >
          <span
            class="stat__n"
            :data-test="`summary-${kind}`"
          >{{ result.summary[kind] ?? 0 }}</span>
          <span class="stat__k">{{ CHANGE_META[kind].label }}</span>
        </div>
      </div>

      <div
        v-if="totalChanged === 0"
        class="callout callout--ok"
        data-test="no-changes"
      >
        <AppIcon name="check" />
        <span>No source would change for these scenarios.</span>
      </div>

      <article
        v-for="scenario in scenarios"
        :key="`${scenario.sub}|${scenario.query}`"
        class="scenario"
      >
        <header class="scenario__head">
          <code>{{ scenario.sub }}</code>
          <span class="faint">{{ scenario.role }}<template v-if="scenario.groups.length"> · {{ scenario.groups.join(", ") }}</template></span>
          <span class="scenario__query">“{{ scenario.query }}”</span>
          <span
            v-if="scenario.changed"
            class="tag tag--accent scenario__count"
          >{{ scenario.changed }} change(s)</span>
        </header>
        <p
          v-if="!scenario.sources.length"
          class="faint scenario__empty"
        >
          No sources retrieved.
        </p>
        <table v-else>
          <thead>
            <tr>
              <th>Source</th>
              <th>Active</th>
              <th />
              <th>Draft</th>
              <th>Change</th>
            </tr>
          </thead>
          <tbody>
            <tr
              v-for="row in scenario.sources"
              :key="row.chunk_id"
            >
              <td>
                <code>{{ row.doc_id }}</code>
                <span class="faint"> · {{ row.classification }}</span>
              </td>
              <td>
                <span :class="['tag', statusTone(row.active)]">{{ statusLabel(row.active) }}</span>
                <span
                  v-if="row.active_rules.length"
                  class="scenario__rules"
                >{{ row.active_rules.join(", ") }}</span>
              </td>
              <td class="scenario__arrow">
                <AppIcon
                  name="arrowRight"
                  :size="14"
                />
              </td>
              <td>
                <span :class="['tag', statusTone(row.draft)]">{{ statusLabel(row.draft) }}</span>
                <span
                  v-if="row.draft_rules.length"
                  class="scenario__rules"
                >{{ row.draft_rules.join(", ") }}</span>
              </td>
              <td>
                <span :class="['tag', CHANGE_META[row.change].tone]">{{
                  CHANGE_META[row.change].label
                }}</span>
              </td>
            </tr>
          </tbody>
        </table>
      </article>
    </section>
  </section>
</template>

<style scoped lang="scss">
@use "@/styles/tokens" as *;

.policy {
  display: flex;
  flex-direction: column;
  gap: $gap;
  max-width: 1440px;
  margin: 0 auto;

  &__layout {
    display: grid;
    grid-template-columns: minmax(0, 1fr) 340px;
    gap: $gap;
    align-items: start;
  }

  &__side {
    display: flex;
    flex-direction: column;
    gap: $gap;
  }
}

.editor-panel {
  padding: 0;
  overflow: hidden;

  &__bar {
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 0.75rem;
    flex-wrap: wrap;
    padding: 0.6rem 0.9rem;
    border-bottom: 1px solid $border;
    background: $surface-2;
  }

  &__file {
    display: inline-flex;
    align-items: center;
    gap: 0.5rem;
    min-width: 0;
    color: $text-2;

    code {
      padding: 0;
      background: none;
      font-size: 12px;
      @include truncate;
    }
  }

  &__editor {
    height: 62vh;
    min-height: 380px;
  }

  &__errors {
    display: flex;
    flex-direction: column;
    gap: 0.25rem;
    margin: 0;
    padding: 0.75rem 1rem 0.75rem 2rem;
    border-top: 1px solid $border;
    background: tint($redacted, 8%);
    font-size: 12.5px;

    &--err {
      flex-direction: row;
      align-items: flex-start;
      gap: 0.5rem;
      padding-left: 1rem;
      background: tint($blocked, 8%);
      color: $blocked;
    }
  }
}

.outline {
  display: flex;
  flex-direction: column;
  gap: 0.4rem;
  margin: 0;
  padding: 0;
  list-style: none;
  counter-reset: rule;

  &__default {
    margin: 0 0 0.75rem;
    font-size: 12.5px;
    color: $text-2;
  }

  &__item {
    display: flex;
    flex-direction: column;
    gap: 0.2rem;
    padding: 0.55rem 0.65rem;
    border: 1px solid $border;
    border-radius: $radius;
    background: $surface-2;

    &--combo {
      border-style: dashed;
      background: $accent-soft;
    }
  }

  &__top {
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 0.5rem;
  }

  &__id {
    padding: 0;
    background: none;
    font-size: 12px;
    font-weight: 650;
    @include truncate;
  }

  &__desc {
    font-size: 11.5px;
    line-height: 1.4;
  }
}

.panel--quiet {
  background: $surface-2;
  box-shadow: none;
}

.howto {
  margin: 0.6rem 0 0;
  padding-left: 1.1rem;
  font-size: 12.5px;
  color: $text-2;

  li {
    margin: 0.3rem 0;
  }
}

.preview {
  &__toggle {
    display: flex;
    align-items: center;
    gap: 0.4rem;
    margin: 0;
    color: $text-2;
    white-space: nowrap;
  }

  &__stats {
    display: grid;
    grid-template-columns: repeat(4, minmax(0, 1fr));
    gap: 0.5rem;
    margin-bottom: 1rem;
  }

  .callout {
    margin-bottom: 1rem;
  }
}

.scenario {
  margin-top: 1rem;
  border: 1px solid $border;
  border-radius: $radius;
  overflow: hidden;

  &__head {
    display: flex;
    align-items: center;
    flex-wrap: wrap;
    gap: 0.35rem 0.6rem;
    padding: 0.6rem 0.85rem;
    background: $surface-2;
    border-bottom: 1px solid $border;
    font-size: 13px;

    code {
      padding: 0;
      background: none;
      font-weight: 650;
    }
  }

  &__query {
    color: $text;
  }

  &__count {
    margin-left: auto;
  }

  &__empty {
    margin: 0;
    padding: 0.75rem 0.85rem;
  }

  &__rules {
    display: block;
    margin-top: 0.2rem;
    font-family: $mono;
    font-size: 11px;
    color: $text-3;
  }

  &__arrow {
    width: 1.5rem;
    color: $text-3;
  }

  th {
    background: $surface;
  }
}

@media (max-width: 1180px) {
  .policy__layout {
    grid-template-columns: minmax(0, 1fr);
  }

  .preview__stats {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }
}
</style>
