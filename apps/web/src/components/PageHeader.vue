<script setup lang="ts">
// Shared page heading: eyebrow, title, one-line description, and an actions slot
// on the right. Every page uses it so titles and actions sit in the same place.
defineProps<{ eyebrow?: string; title: string; description?: string }>();
</script>

<template>
  <header class="page-header">
    <div class="page-header__text">
      <span
        v-if="eyebrow"
        class="eyebrow"
      >{{ eyebrow }}</span>
      <h1 class="page-header__title">
        {{ title }}
      </h1>
      <p
        v-if="description || $slots.description"
        class="page-header__desc"
      >
        <slot name="description">
          {{ description }}
        </slot>
      </p>
    </div>
    <div
      v-if="$slots.actions"
      class="page-header__actions"
    >
      <slot name="actions" />
    </div>
  </header>
</template>

<style scoped lang="scss">
@use "@/styles/tokens" as *;

.page-header {
  display: flex;
  align-items: flex-end;
  justify-content: space-between;
  gap: 1rem 1.5rem;
  flex-wrap: wrap;

  &__title {
    margin: 0.2rem 0 0;
    font-size: 26px;
    font-weight: 700;
  }

  &__desc {
    margin: 0.35rem 0 0;
    max-width: 70ch;
    color: $text-2;
  }

  &__actions {
    display: flex;
    align-items: center;
    gap: 0.5rem;
    flex-wrap: wrap;
  }
}
</style>
