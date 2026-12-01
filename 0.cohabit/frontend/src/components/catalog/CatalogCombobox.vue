<script setup lang="ts">
/**
 * CatalogCombobox — 目录检索选择器（学院 / 专业共用）。
 *
 * 原生 input + listbox，不依赖 UI 库：
 * - 按 code / name / code-name 做子串检索；
 * - ↑ / ↓ 移动高亮，Enter 选中，Esc 关闭并恢复显示，Tab 关闭；
 * - 点击外部关闭；允许清空；
 * - 选项展示 `code-name`；提交只使用 code，卡片不直接使用 code。
 */
import { computed, nextTick, onBeforeUnmount, onMounted, ref, useId, watch } from 'vue'
import type { CatalogOption } from '@/api/catalog'
import { optionLabel } from '@/api/catalog'

const props = withDefaults(
  defineProps<{
    modelValue: string
    options: CatalogOption[]
    placeholder?: string
    disabled?: boolean
    allowClear?: boolean
    emptyText?: string
    inputId?: string
    name?: string
    ariaLabel?: string
  }>(),
  {
    placeholder: '输入代码或名称检索',
    disabled: false,
    allowClear: true,
    emptyText: '没有匹配的选项',
    inputId: undefined,
    name: undefined,
    ariaLabel: undefined,
  },
)

const emit = defineEmits<{
  (event: 'update:modelValue', value: string): void
  (event: 'select', option: CatalogOption): void
}>()

const uid = useId()
const listboxId = `catalog-listbox-${uid}`
const resolvedInputId = computed(() => props.inputId || `catalog-input-${uid}`)

const rootRef = ref<HTMLElement | null>(null)
const inputRef = ref<HTMLInputElement | null>(null)
const listboxRef = ref<HTMLUListElement | null>(null)

const open = ref(false)
const inputText = ref('')
const query = ref('')
const activeIndex = ref(-1)
let suppressFocusOpen = false

const selectedOption = computed(
  () => props.options.find((option) => option.code === props.modelValue) ?? null,
)
const selectedLabel = computed(() => (selectedOption.value ? optionLabel(selectedOption.value) : ''))

const filteredOptions = computed(() => {
  const needle = query.value.trim().toLowerCase()
  if (!needle) {
    return props.options
  }
  return props.options.filter((option) => {
    return (
      option.code.toLowerCase().includes(needle) ||
      option.name.toLowerCase().includes(needle) ||
      optionLabel(option).toLowerCase().includes(needle)
    )
  })
})

const activeOption = computed(() => filteredOptions.value[activeIndex.value] ?? null)

function optionId(index: number): string {
  return `${listboxId}-option-${index}`
}

function syncInputFromModel() {
  inputText.value = selectedLabel.value
}

watch(
  () => [props.modelValue, props.options] as const,
  () => {
    if (!open.value) {
      syncInputFromModel()
    }
  },
  { immediate: true },
)

watch(
  () => props.disabled,
  (disabled) => {
    if (disabled) {
      closeList()
    }
  },
)

function focusInputWithoutOpening() {
  suppressFocusOpen = true
  nextTick(() => {
    inputRef.value?.focus()
    suppressFocusOpen = false
  })
}

function selectInputText() {
  nextTick(() => {
    inputRef.value?.select?.()
  })
}

function openList() {
  if (props.disabled || open.value) {
    return
  }
  open.value = true
  query.value = ''
  inputText.value = selectedLabel.value
  activeIndex.value = selectedOption.value
    ? props.options.findIndex((option) => option.code === props.modelValue)
    : -1
  selectInputText()
}

function closeList() {
  if (!open.value) {
    return
  }
  open.value = false
  query.value = ''
  activeIndex.value = -1
  syncInputFromModel()
}

function selectOption(option: CatalogOption) {
  emit('update:modelValue', option.code)
  emit('select', option)
  inputText.value = optionLabel(option)
  open.value = false
  query.value = ''
  activeIndex.value = -1
  focusInputWithoutOpening()
}

function clearSelection() {
  emit('update:modelValue', '')
  inputText.value = ''
  query.value = ''
  open.value = false
  activeIndex.value = -1
  focusInputWithoutOpening()
}

function onInput(event: Event) {
  const value = (event.target as HTMLInputElement).value
  inputText.value = value
  if (props.disabled) {
    return
  }
  query.value = value
  if (!open.value) {
    open.value = true
  }
  activeIndex.value = filteredOptions.value.length ? 0 : -1
  if (activeIndex.value >= 0) {
    scrollActiveIntoView()
  }
}

function onFocus() {
  if (suppressFocusOpen) {
    suppressFocusOpen = false
    return
  }
  if (props.disabled || open.value) {
    return
  }
  openList()
}

function onBlur(event: FocusEvent) {
  const next = event.relatedTarget as Node | null
  if (next && rootRef.value?.contains(next)) {
    return
  }
  closeList()
}

function scrollActiveIntoView() {
  nextTick(() => {
    const element = listboxRef.value?.querySelector<HTMLElement>('[data-active="true"]')
    element?.scrollIntoView?.({ block: 'nearest' })
  })
}

function moveActive(delta: number) {
  if (!open.value) {
    openList()
    return
  }
  const total = filteredOptions.value.length
  if (!total) {
    activeIndex.value = -1
    return
  }
  const current = activeIndex.value
  if (current < 0) {
    activeIndex.value = delta > 0 ? 0 : total - 1
  } else {
    activeIndex.value = (current + delta + total) % total
  }
  scrollActiveIntoView()
}

function onKeydown(event: KeyboardEvent) {
  if (props.disabled) {
    return
  }
  if (event.key === 'ArrowDown') {
    event.preventDefault()
    moveActive(1)
    return
  }
  if (event.key === 'ArrowUp') {
    event.preventDefault()
    moveActive(-1)
    return
  }
  if (event.key === 'Enter') {
    if (!open.value) {
      return
    }
    event.preventDefault()
    if (activeOption.value) {
      selectOption(activeOption.value)
    }
    return
  }
  if (event.key === 'Escape') {
    if (!open.value) {
      return
    }
    event.preventDefault()
    closeList()
    return
  }
  if (event.key === 'Tab') {
    closeList()
  }
}

function onDocumentPointerDown(event: MouseEvent) {
  if (!open.value) {
    return
  }
  const target = event.target as Node | null
  if (target && rootRef.value?.contains(target)) {
    return
  }
  closeList()
}

onMounted(() => document.addEventListener('mousedown', onDocumentPointerDown))
onBeforeUnmount(() => document.removeEventListener('mousedown', onDocumentPointerDown))
</script>

<template>
  <div
    ref="rootRef"
    class="catalog-combobox"
    :class="{ 'is-open': open, 'is-disabled': disabled }"
  >
    <div class="catalog-field">
      <input
        :id="resolvedInputId"
        ref="inputRef"
        class="catalog-input"
        type="text"
        role="combobox"
        autocomplete="off"
        spellcheck="false"
        :value="inputText"
        :name="name"
        :placeholder="placeholder"
        :disabled="disabled"
        :aria-label="ariaLabel"
        :aria-expanded="open ? 'true' : 'false'"
        :aria-controls="open ? listboxId : undefined"
        :aria-activedescendant="open && activeOption ? optionId(activeIndex) : undefined"
        aria-autocomplete="list"
        @input="onInput"
        @focus="onFocus"
        @blur="onBlur"
        @keydown="onKeydown"
      />
      <button
        v-if="allowClear && modelValue && !disabled"
        type="button"
        class="catalog-clear"
        aria-label="清空选择"
        tabindex="-1"
        @click="clearSelection"
      >
        ×
      </button>
    </div>

    <div v-if="open" class="catalog-popup">
      <ul :id="listboxId" ref="listboxRef" class="catalog-listbox" role="listbox">
        <li
          v-for="(option, index) in filteredOptions"
          :id="optionId(index)"
          :key="option.code"
          role="option"
          class="catalog-option"
          :class="{
            'is-active': index === activeIndex,
            'is-selected': option.code === modelValue,
          }"
          :aria-selected="option.code === modelValue ? 'true' : 'false'"
          :data-active="index === activeIndex ? 'true' : undefined"
          @mousedown.prevent
          @click="selectOption(option)"
        >
          {{ optionLabel(option) }}
        </li>
      </ul>
      <p v-if="!filteredOptions.length" class="catalog-empty" role="status">
        {{ emptyText }}
      </p>
    </div>
  </div>
</template>

<style scoped>
.catalog-combobox {
  position: relative;
  width: 100%;
}

.catalog-field {
  position: relative;
  display: flex;
  align-items: center;
}

.catalog-input {
  width: 100%;
  padding: 10px 34px 10px 12px;
  border: 1px solid var(--line);
  border-radius: 10px;
  background: var(--paper);
  color: var(--ink);
  font: inherit;
}

.catalog-input:focus {
  outline: 2px solid var(--coral);
  outline-offset: 1px;
}

.catalog-input:disabled {
  cursor: not-allowed;
  opacity: 0.65;
}

.catalog-clear {
  position: absolute;
  right: 8px;
  width: 22px;
  height: 22px;
  padding: 0;
  border: none;
  border-radius: 50%;
  background: transparent;
  color: var(--muted);
  font-size: 18px;
  line-height: 1;
  cursor: pointer;
}

.catalog-clear:hover {
  color: var(--coral-dark);
  background: var(--sand);
}

.catalog-popup {
  position: absolute;
  z-index: 40;
  top: calc(100% + 6px);
  right: 0;
  left: 0;
  max-height: 280px;
  overflow: auto;
  border: 1px solid var(--line);
  border-radius: 12px;
  background: var(--paper);
  box-shadow: 0 12px 30px rgba(35, 31, 26, 0.14);
}

.catalog-listbox {
  margin: 0;
  padding: 4px;
  list-style: none;
}

.catalog-option {
  padding: 8px 10px;
  border-radius: 8px;
  font-size: 14px;
  cursor: pointer;
}

.catalog-option.is-active {
  background: var(--sand);
}

.catalog-option.is-selected {
  font-weight: 600;
}

.catalog-empty {
  margin: 0;
  padding: 12px;
  color: var(--muted);
  font-size: 14px;
}
</style>
