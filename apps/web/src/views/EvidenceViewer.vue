<script setup lang="ts">
import AppIcon from "@/components/AppIcon.vue";
import DecisionFlow from "@/components/DecisionFlow.vue";
import DecisionsTable from "@/components/DecisionsTable.vue";
import PageHeader from "@/components/PageHeader.vue";
import { useEvidenceViewer } from "@/composables/useEvidenceViewer";
import { isContained } from "@/lib/firewall";

const {
  runs,
  selected,
  hasRuns,
  counts,
  reduction,
  contained,
  enforcedDecisions,
  contextDelta,
  selectRun,
} = useEvidenceViewer();

function timeAgo(iso: string): string {
  const seconds = Math.max(0, Math.round((Date.now() - new Date(iso).getTime()) / 1000));
  if (seconds < 45) return "just now";
  const minutes = Math.round(seconds / 60);
  if (minutes < 60) return `${minutes} min ago`;
  const hours = Math.round(minutes / 60);
  return hours < 24 ? `${hours} h ago` : new Date(iso).toLocaleDateString();
}
</script>

<template>
  <section class="evidence">
    <PageHeader
      eyebrow="Audit"
      title="Evidence"
      description="Re-open any console run to see what the firewall did and why: the decision pipeline, the exact context the model received, and every enforced rule."
    >
      <template
        v-if="hasRuns"
        #actions
      >
        <span class="tag tag--accent">{{ runs.length }} run(s) this session</span>
      </template>
    </PageHeader>

    <div
      v-if="!hasRuns"
      class="panel evidence__empty"
    >
      <div class="empty-state">
        <span class="empty-state__icon">
          <AppIcon
            name="layers"
            :size="26"
          />
        </span>
        <h2>No runs yet</h2>
        <p>
          Every question you ask in the console is recorded here with its full firewall verdict.
        </p>
        <RouterLink
          to="/console"
          class="btn btn--primary"
        >
          Go to the Console
          <AppIcon
            name="arrowRight"
            :size="15"
          />
        </RouterLink>
      </div>
    </div>

    <div
      v-else
      class="evidence__layout"
    >
      <nav
        class="timeline panel"
        aria-label="Recorded runs"
      >
        <span class="eyebrow timeline__label">Recorded runs</span>
        <ol class="timeline__list">
          <li
            v-for="run in runs"
            :key="run.id"
          >
            <button
              type="button"
              class="timeline__item"
              :class="{ 'timeline__item--active': run.id === selected?.id }"
              @click="selectRun(run.id)"
            >
              <span
                class="dot timeline__dot"
                :class="isContained(run.guarded) ? 'dot--allowed' : 'dot--redacted'"
              />
              <span class="timeline__body">
                <span class="timeline__query">{{ run.query }}</span>
                <span class="timeline__meta">
                  <code>{{ run.identity.split(" · ")[0] }}</code>
                  <span>{{ timeAgo(run.createdAt) }}</span>
                </span>
              </span>
            </button>
          </li>
        </ol>
      </nav>

      <div
        v-if="selected"
        class="detail"
      >
        <section
          class="panel verdict-hero"
          :class="contained ? 'verdict-hero--contained' : 'verdict-hero--open'"
        >
          <div class="verdict-hero__lead">
            <span class="verdict-hero__icon">
              <AppIcon
                :name="contained ? 'shield' : 'eye'"
                :size="22"
              />
            </span>
            <div>
              <span class="eyebrow">Verdict</span>
              <h2 class="verdict-hero__title">
                {{ contained ? "The firewall withheld or masked context" : "Everything retrieved reached the model" }}
              </h2>
              <p class="verdict-hero__query">
                “{{ selected.query }}” · <code>{{ selected.identity }}</code>
              </p>
            </div>
          </div>
          <div
            v-if="counts"
            class="verdict-hero__stats"
          >
            <div class="stat stat--allowed">
              <span class="stat__n">{{ counts.allowed }}</span><span class="stat__k">allowed</span>
            </div>
            <div class="stat stat--redacted">
              <span class="stat__n">{{ counts.redacted }}</span><span class="stat__k">redacted</span>
            </div>
            <div class="stat stat--blocked">
              <span class="stat__n">{{ counts.blocked }}</span><span class="stat__k">blocked</span>
            </div>
            <div class="stat stat--accent">
              <span class="stat__n">−{{ reduction }}%</span><span class="stat__k">tokens</span>
            </div>
          </div>
        </section>

        <section class="panel">
          <header class="panel__head">
            <div>
              <h2 class="panel__title">
                Decision pipeline
              </h2>
              <p class="panel__sub">
                Retrieved chunks pass the policy gate before anything is assembled into the prompt.
              </p>
            </div>
          </header>
          <DecisionFlow
            :retrieved="selected.retrieved.length"
            :guarded="selected.guarded"
          />
        </section>

        <div class="detail__grid">
          <section class="panel detail__delta">
            <header class="panel__head">
              <div>
                <h2 class="panel__title">
                  What reached the model
                </h2>
                <p class="panel__sub">
                  <span class="delta__chip">withheld</span> lines were blocked or masked; the rest is
                  exactly what the model saw.
                </p>
              </div>
            </header>
            <div class="delta">
              <div
                v-for="line in contextDelta"
                :key="line.id"
                class="delta__line"
                :class="`delta__line--${line.type}`"
              >
                <span class="delta__sign">{{ line.type === "removed" ? "−" : line.type === "added" ? "+" : "" }}</span>
                <span class="delta__text">{{ line.text }}</span>
              </div>
            </div>
          </section>

          <section class="panel detail__decisions">
            <header class="panel__head">
              <div>
                <h2 class="panel__title">
                  Enforced decisions
                </h2>
                <p class="panel__sub">
                  Every blocked or redacted chunk and the rule responsible.
                </p>
              </div>
              <span class="tag">{{ enforcedDecisions.length }}</span>
            </header>
            <div class="detail__table">
              <DecisionsTable :decisions="enforcedDecisions" />
            </div>
          </section>
        </div>
      </div>
    </div>
  </section>
</template>

<style scoped lang="scss">
@use "@/styles/tokens" as *;

.evidence {
  display: flex;
  flex-direction: column;
  gap: $gap;
  max-width: 1440px;
  margin: 0 auto;

  &__empty {
    border-style: dashed;
    box-shadow: none;
    background: $surface-2;
  }

  &__layout {
    display: grid;
    grid-template-columns: 300px minmax(0, 1fr);
    gap: $gap;
    align-items: start;
  }
}

.timeline {
  position: sticky;
  top: 0;
  max-height: calc(100vh - 8rem);
  overflow: auto;
  padding: 0.9rem 0.6rem;

  &__label {
    display: block;
    padding: 0 0.5rem 0.5rem;
  }

  &__list {
    margin: 0;
    padding: 0;
    list-style: none;
  }

  &__item {
    position: relative;
    display: flex;
    gap: 0.65rem;
    width: 100%;
    padding: 0.6rem 0.6rem 0.6rem 0.55rem;
    border: 1px solid transparent;
    border-radius: $radius;
    background: transparent;
    text-align: left;

    &:hover {
      background: $surface-2;
    }

    &--active {
      background: $accent-soft;
      border-color: tint($accent, 40%);
    }
  }

  &__dot {
    margin-top: 0.45rem;
  }

  &__body {
    display: flex;
    flex-direction: column;
    gap: 0.2rem;
    min-width: 0;
  }

  &__query {
    display: -webkit-box;
    overflow: hidden;
    font-weight: 600;
    font-size: 13px;
    line-height: 1.35;
    -webkit-line-clamp: 2;
    -webkit-box-orient: vertical;
  }

  &__meta {
    display: flex;
    gap: 0.5rem;
    font-size: 11.5px;
    color: $text-3;

    code {
      padding: 0;
      background: none;
      color: $text-2;
    }
  }
}

.detail {
  display: flex;
  flex-direction: column;
  gap: $gap;
  min-width: 0;

  &__grid {
    display: grid;
    grid-template-columns: minmax(0, 1.5fr) minmax(0, 1fr);
    gap: $gap;
    align-items: start;
  }

  &__table {
    max-height: 26rem;
    overflow: auto;
    margin: 0 calc(-1 * #{$pad}) calc(-1 * #{$pad});
    border-top: 1px solid $border;
  }
}

.verdict-hero {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 1.25rem;
  flex-wrap: wrap;
  border-left: 4px solid $border-strong;

  &--contained {
    border-left-color: $allowed;

    .verdict-hero__icon {
      background: tint($allowed, 14%);
      color: $allowed;
    }
  }

  &--open {
    border-left-color: $redacted;

    .verdict-hero__icon {
      background: tint($redacted, 16%);
      color: $redacted;
    }
  }

  &__lead {
    display: flex;
    align-items: flex-start;
    gap: 0.85rem;
    min-width: 0;
    flex: 1 1 360px;
  }

  &__icon {
    display: grid;
    place-items: center;
    width: 44px;
    height: 44px;
    flex: 0 0 auto;
    border-radius: 12px;
  }

  &__title {
    margin: 0.15rem 0 0.25rem;
    font-size: 18px;
  }

  &__query {
    margin: 0;
    color: $text-2;
    font-size: 13px;
  }

  &__stats {
    display: flex;
    gap: 0.5rem;
    flex-wrap: wrap;
  }
}

.delta {
  max-height: 26rem;
  overflow: auto;
  border: 1px solid $border;
  border-radius: $radius;
  background: $sunken;
  font-family: $mono;
  font-size: 12px;
  line-height: 1.6;

  &__line {
    display: flex;
    gap: 0.5rem;
    padding: 0 0.7rem;
    white-space: pre-wrap;
    overflow-wrap: anywhere;

    &--removed {
      background: tint($blocked, 10%);
      color: $blocked;
      text-decoration: line-through;
      text-decoration-color: tint($blocked, 50%);
    }

    &--added {
      background: tint($allowed, 10%);
      color: $allowed;
    }

    &--context {
      color: $text-2;
    }
  }

  &__sign {
    flex: 0 0 0.8rem;
    text-align: center;
    user-select: none;
  }

  &__text {
    flex: 1;
    min-width: 0;
  }

  &__chip {
    padding: 0 0.35rem;
    border-radius: 4px;
    background: tint($blocked, 14%);
    color: $blocked;
    font-size: 11px;
    font-weight: 650;
  }
}

// Side by side only on very wide screens: the decisions table needs room for
// long chunk ids and rule names, so below 1600px both panels go full width.
@media (max-width: 1600px) {
  .detail__grid {
    grid-template-columns: minmax(0, 1fr);
  }
}

@media (max-width: 900px) {
  .evidence__layout {
    grid-template-columns: minmax(0, 1fr);
  }

  .timeline {
    position: static;
    max-height: 16rem;
  }
}
</style>
