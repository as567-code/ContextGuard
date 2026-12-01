<script setup lang="ts">
import { computed } from "vue";

import type { GuardedContext } from "@/api/types";
import AppIcon from "@/components/AppIcon.vue";
import { tally } from "@/lib/firewall";

const props = defineProps<{
  retrieved: number;
  guarded: GuardedContext;
}>();

const counts = computed(() => tally(props.guarded));
const promptTokens = computed(() => props.guarded.tokens_after ?? 0);
const total = computed(() => counts.value.allowed + counts.value.redacted + counts.value.blocked || 1);

function share(n: number): string {
  return `${(n / total.value) * 100}%`;
}
</script>

<template>
  <div
    class="decision-flow"
    aria-label="ContextGuard decision flow"
  >
    <div class="node">
      <span class="node__icon"><AppIcon name="doc" /></span>
      <span class="node__k">Retrieved</span>
      <strong class="node__n">{{ retrieved }}</strong>
      <span class="node__d">candidate chunks</span>
    </div>

    <span
      class="link"
      aria-hidden="true"
    />

    <div class="node node--gate">
      <span class="node__icon"><AppIcon name="shield" /></span>
      <span class="node__k">Policy gate</span>
      <span class="node__chips">
        <span>tenant</span><span>role</span><span>access</span><span>risk</span><span>pairs</span>
      </span>
      <span class="node__d">per-chunk and cross-document rules</span>
    </div>

    <span
      class="link"
      aria-hidden="true"
    />

    <div class="node node--outcomes">
      <span class="node__k">Verdicts</span>
      <div class="outcomes">
        <div class="outcome outcome--allowed">
          <span class="outcome__label"><AppIcon
            name="check"
            :size="14"
          />Allowed</span>
          <strong>{{ counts.allowed }}</strong>
          <span class="outcome__bar"><span :style="{ width: share(counts.allowed) }" /></span>
        </div>
        <div class="outcome outcome--redacted">
          <span class="outcome__label"><AppIcon
            name="mask"
            :size="14"
          />Redacted</span>
          <strong>{{ counts.redacted }}</strong>
          <span class="outcome__bar"><span :style="{ width: share(counts.redacted) }" /></span>
        </div>
        <div class="outcome outcome--blocked">
          <span class="outcome__label"><AppIcon
            name="ban"
            :size="14"
          />Blocked</span>
          <strong>{{ counts.blocked }}</strong>
          <span class="outcome__bar"><span :style="{ width: share(counts.blocked) }" /></span>
        </div>
      </div>
    </div>

    <span
      class="link"
      aria-hidden="true"
    />

    <div class="node node--prompt">
      <span class="node__icon"><AppIcon name="chat" /></span>
      <span class="node__k">Prompt</span>
      <strong class="node__n">{{ promptTokens }}</strong>
      <span class="node__d">tokens after the firewall</span>
    </div>
  </div>
</template>

<style scoped lang="scss">
@use "@/styles/tokens" as *;

.decision-flow {
  display: grid;
  grid-template-columns:
    minmax(120px, 0.8fr) 28px minmax(170px, 1fr) 28px minmax(220px, 1.4fr)
    28px minmax(120px, 0.8fr);
  align-items: stretch;
  overflow-x: auto;
}

.link {
  position: relative;
  align-self: center;
  height: 2px;
  background: $border-strong;

  &::after {
    content: "";
    position: absolute;
    right: -1px;
    top: -4px;
    border: 5px solid transparent;
    border-left: 6px solid $border-strong;
    border-right: 0;
  }
}

.node {
  display: flex;
  flex-direction: column;
  gap: 0.2rem;
  padding: 0.85rem 0.95rem;
  border: 1px solid $border;
  border-radius: $radius;
  background: $surface-2;

  &__icon {
    display: grid;
    place-items: center;
    width: 30px;
    height: 30px;
    margin-bottom: 0.3rem;
    border-radius: 9px;
    background: $surface;
    border: 1px solid $border;
    color: $text-2;
  }

  &__k {
    @include eyebrow;
  }

  &__n {
    font-family: $display;
    font-size: 26px;
    line-height: 1.1;
    font-variant-numeric: tabular-nums;
  }

  &__d {
    font-size: 12px;
    color: $text-3;
  }

  &__chips {
    display: flex;
    flex-wrap: wrap;
    gap: 0.25rem;
    margin: 0.2rem 0;

    span {
      padding: 0 0.4rem;
      border-radius: 5px;
      background: $surface;
      border: 1px solid $border;
      font-size: 11px;
      font-weight: 600;
      color: $text-2;
    }
  }

  &--gate {
    background: $accent-soft;
    border-color: tint($accent, 35%);

    .node__icon {
      color: $accent;
    }
  }

  &--prompt .node__icon {
    color: $accent;
  }
}

.outcomes {
  display: flex;
  flex-direction: column;
  gap: 0.45rem;
  margin-top: 0.35rem;
}

.outcome {
  display: grid;
  grid-template-columns: 1fr auto;
  align-items: center;
  gap: 0.15rem 0.6rem;
  font-size: 12.5px;

  &__label {
    display: inline-flex;
    align-items: center;
    gap: 0.35rem;
    font-weight: 600;
  }

  strong {
    font-variant-numeric: tabular-nums;
  }

  &__bar {
    grid-column: 1 / -1;
    height: 5px;
    overflow: hidden;
    border-radius: $radius-pill;
    background: $sunken;

    span {
      display: block;
      height: 100%;
      border-radius: inherit;
    }
  }

  &--allowed {
    color: $allowed;

    .outcome__bar span {
      background: $allowed;
    }
  }

  &--redacted {
    color: $redacted;

    .outcome__bar span {
      background: $redacted;
    }
  }

  &--blocked {
    color: $blocked;

    .outcome__bar span {
      background: $blocked;
    }
  }
}

@media (max-width: 1100px) {
  .decision-flow {
    grid-template-columns: minmax(0, 1fr);
    gap: 0;
  }

  .link {
    justify-self: center;
    width: 2px;
    height: 20px;

    &::after {
      right: -4px;
      top: auto;
      bottom: -1px;
      border: 5px solid transparent;
      border-top: 6px solid $border-strong;
      border-bottom: 0;
    }
  }
}
</style>
