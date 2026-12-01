<script setup lang="ts">
import { ref } from "vue";

import AppIcon from "@/components/AppIcon.vue";
import PageHeader from "@/components/PageHeader.vue";
import SanitizedHtml from "@/components/SanitizedHtml.vue";
import { type ReportName, useRedTeamReport } from "@/composables/useRedTeamReport";

const REPORTS: { name: ReportName; label: string; blurb: string }[] = [
  {
    name: "RED-TEAM.md",
    label: "Red team",
    blurb: "Adversarial prompts and poisoned documents run against the firewall (make red-team).",
  },
  {
    name: "BENCHMARK.md",
    label: "Benchmark",
    blurb: "Deterministic leak-rate comparison with the policy off and on (make benchmark).",
  },
];

const current = ref<ReportName>("RED-TEAM.md");
const { html, error, isLoading, reload } = useRedTeamReport(current);
</script>

<template>
  <section class="reports">
    <PageHeader
      eyebrow="Assurance"
      title="Reports"
      description="Generated evidence that the firewall holds up: adversarial runs and leak-rate benchmarks, rendered from the committed reports."
    >
      <template #actions>
        <button
          class="btn btn--subtle"
          type="button"
          @click="reload"
        >
          <AppIcon name="refresh" />
          Reload
        </button>
      </template>
    </PageHeader>

    <div class="reports__layout">
      <nav
        class="reports__picker"
        aria-label="Reports"
      >
        <button
          v-for="report in REPORTS"
          :key="report.name"
          type="button"
          class="report-card"
          :class="{ 'report-card--active': report.name === current }"
          @click="current = report.name"
        >
          <span class="report-card__icon">
            <AppIcon :name="report.name === 'RED-TEAM.md' ? 'shield' : 'chart'" />
          </span>
          <span class="report-card__text">
            <strong>{{ report.label }}</strong>
            <span class="faint">{{ report.blurb }}</span>
            <code class="report-card__file">{{ report.name }}</code>
          </span>
        </button>
      </nav>

      <div class="reports__doc panel">
        <p
          v-if="isLoading"
          class="faint"
        >
          Loading report…
        </p>
        <div
          v-else-if="error"
          class="callout callout--err"
        >
          <AppIcon name="alert" />
          <span>{{ error }}</span>
        </div>
        <SanitizedHtml
          v-else
          tag="article"
          class="report"
          :html="html"
        />
      </div>
    </div>
  </section>
</template>

<style scoped lang="scss">
@use "@/styles/tokens" as *;

.reports {
  display: flex;
  flex-direction: column;
  gap: $gap;
  max-width: 1440px;
  margin: 0 auto;

  &__layout {
    display: grid;
    grid-template-columns: 280px minmax(0, 1fr);
    gap: $gap;
    align-items: start;
  }

  &__picker {
    display: flex;
    flex-direction: column;
    gap: 0.5rem;
    position: sticky;
    top: 0;
  }

  &__doc {
    min-width: 0;
    padding: 1.5rem 2rem;
  }
}

.report-card {
  display: flex;
  gap: 0.75rem;
  width: 100%;
  padding: 0.85rem;
  border: 1px solid $border;
  border-radius: $radius-lg;
  background: $surface;
  text-align: left;
  box-shadow: $shadow-sm;

  &:hover {
    border-color: tint($accent, 50%);
  }

  &--active {
    border-color: $accent;
    background: $accent-soft;
  }

  &__icon {
    display: grid;
    place-items: center;
    width: 36px;
    height: 36px;
    flex: 0 0 auto;
    border-radius: 10px;
    background: $surface-2;
    border: 1px solid $border;
    color: $accent;
  }

  &__text {
    display: flex;
    flex-direction: column;
    gap: 0.2rem;
    font-size: 12.5px;
    line-height: 1.4;

    strong {
      font-size: 14px;
    }
  }

  &__file {
    align-self: flex-start;
    font-size: 11px;
  }
}

.report {
  max-width: 980px;

  :deep(h1) {
    margin: 0 0 0.75rem;
    font-size: 24px;
  }

  :deep(h2) {
    margin: 1.75rem 0 0.6rem;
    padding-bottom: 0.35rem;
    border-bottom: 1px solid $border;
    font-size: 18px;
  }

  :deep(h3) {
    margin: 1.25rem 0 0.5rem;
    font-size: 15px;
  }

  :deep(p),
  :deep(li) {
    color: $text-2;
  }

  :deep(table) {
    margin: 0.75rem 0 1.25rem;
    border: 1px solid $border;
    border-radius: $radius;
    overflow: hidden;
  }

  :deep(pre) {
    padding: 0.85rem 1rem;
    overflow-x: auto;
    border: 1px solid $border;
    border-radius: $radius;
    background: $sunken;
  }

  :deep(blockquote) {
    margin: 0.75rem 0;
    padding: 0.5rem 1rem;
    border-left: 3px solid $accent;
    background: $accent-soft;
    border-radius: 0 $radius $radius 0;
  }
}

@media (max-width: 900px) {
  .reports__layout {
    grid-template-columns: minmax(0, 1fr);
  }

  .reports__picker {
    position: static;
    flex-direction: row;
  }
}
</style>
