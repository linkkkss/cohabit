<script setup lang="ts">
import { computed, onBeforeUnmount, ref, watch } from 'vue'
import AvatarBadge from '@/components/common/AvatarBadge.vue'
import { fetchPublicUser, fetchQuestionnaire, type PublicUser } from '@/api/profiles'

/**
 * 寝室成员详情：`GET /api/users/:uid` 的公开摘要（同院同性别、未拉黑才可见）。
 * 只读展示——联系方式、红线、六维都不在公开摘要里，所以这里不画。
 */
const props = withDefaults(
  defineProps<{
    open: boolean
    uid: string
    fallbackName?: string
  }>(),
  { fallbackName: '' },
)

const emit = defineEmits<{ (event: 'close'): void }>()

const panel = ref<HTMLElement | null>(null)
const user = ref<PublicUser | null>(null)
const loading = ref(false)
const error = ref('')
let lastFocused: HTMLElement | null = null
let seq = 0

/** 公开摘要里的 prompts 只有 key，题目标题要从问卷里取；缓存一次即可。 */
let promptTitles: Promise<Map<string, string>> | null = null
const promptMap = ref<Map<string, string>>(new Map())

function loadPromptTitles(): Promise<Map<string, string>> {
  if (!promptTitles) {
    promptTitles = fetchQuestionnaire()
      .then((data) => new Map((data.prompts ?? []).map((item) => [item.key, item.title])))
      .catch(() => new Map<string, string>())
  }
  return promptTitles
}

const promptEntries = computed(() =>
  Object.entries(user.value?.prompts ?? {})
    .filter(([, answer]) => String(answer ?? '').trim() !== '')
    .slice(0, 4)
    .map(([key, answer]) => [promptMap.value.get(key) ?? key, String(answer)] as const),
)

const gradeText = computed(() => (user.value?.grade ? `${user.value.grade} 级` : ''))

async function load(): Promise<void> {
  if (!props.uid) {
    return
  }
  const mine = ++seq
  loading.value = true
  error.value = ''
  user.value = null
  try {
    const payload = await fetchPublicUser(props.uid)
    if (mine === seq) {
      user.value = payload
    }
  } catch {
    if (mine === seq) {
      error.value = '这位成员的资料暂时看不到（可能不在同院系，或你们之间有拉黑关系）。'
    }
  } finally {
    if (mine === seq) {
      loading.value = false
    }
  }
}

function onKeydown(event: KeyboardEvent): void {
  if (event.key === 'Escape') {
    event.stopPropagation()
    emit('close')
  }
}

watch(
  () => props.open,
  (open) => {
    if (open) {
      lastFocused = document.activeElement as HTMLElement | null
      void loadPromptTitles().then((map) => {
        promptMap.value = map
      })
      void load()
      document.addEventListener('keydown', onKeydown, true)
      requestAnimationFrame(() => panel.value?.focus())
    } else {
      document.removeEventListener('keydown', onKeydown, true)
      lastFocused?.focus()
      lastFocused = null
    }
  },
)

onBeforeUnmount(() => {
  document.removeEventListener('keydown', onKeydown, true)
})
</script>

<template>
  <Teleport to="body">
    <div v-if="open" class="member-profile" @click.self="emit('close')">
      <div
        ref="panel"
        class="dialog-panel member-profile__panel"
        role="dialog"
        aria-modal="true"
        :aria-label="`${user?.nickname || fallbackName || '成员'}的资料`"
        tabindex="-1"
      >
        <header class="member-profile__head">
          <AvatarBadge :name="user?.nickname || fallbackName || '成员'" size="lg" />
          <div class="member-profile__id">
            <h2 class="member-profile__name">{{ user?.nickname || fallbackName || '加载中…' }}</h2>
            <p v-if="user" class="fine">
              {{ [user.college, user.major, gradeText].filter(Boolean).join(' · ') }}
            </p>
            <p v-if="user" class="fine">画像完成度 {{ user.completeness }}%</p>
          </div>
        </header>

        <p v-if="loading" class="fine member-profile__state">正在读取资料…</p>
        <p v-else-if="error" class="field-error member-profile__state">{{ error }}</p>

        <template v-else-if="user">
          <section v-if="user.headline" class="member-profile__section">
            <h3 class="member-profile__label">自述</h3>
            <p class="member-profile__headline">{{ user.headline }}</p>
          </section>

          <section v-if="user.tags.length" class="member-profile__section">
            <h3 class="member-profile__label">标签</h3>
            <p class="member-profile__tags">
              <span v-for="tag in user.tags" :key="tag" class="chip chip-quiet">{{ tag }}</span>
            </p>
          </section>

          <section v-if="promptEntries.length" class="member-profile__section">
            <h3 class="member-profile__label">自述问答</h3>
            <dl class="member-profile__prompts">
              <div v-for="[question, answer] in promptEntries" :key="question">
                <dt class="fine">{{ question }}</dt>
                <dd>{{ answer }}</dd>
              </div>
            </dl>
          </section>

          <p class="fine member-profile__note">
            这里只显示公开信息；联系方式、红线和六维分数不会出现在成员资料里。
          </p>
        </template>

        <div class="member-profile__actions">
          <button type="button" class="btn btn-ghost" @click="emit('close')">关闭</button>
        </div>
      </div>
    </div>
  </Teleport>
</template>

<style scoped>
.member-profile {
  position: fixed;
  inset: 0;
  z-index: 70;
  display: grid;
  place-items: center;
  padding: 20px;
  background: color-mix(in srgb, var(--ink) 32%, transparent);
}

.member-profile__panel {
  display: grid;
  gap: 14px;
  width: min(520px, 100%);
  max-height: min(80vh, 720px);
  padding: 22px 22px 18px;
  overflow: auto;
}

.member-profile__head {
  display: flex;
  align-items: center;
  gap: 14px;
}

.member-profile__id {
  display: grid;
  gap: 3px;
}

.member-profile__name {
  margin: 0;
  font-family: var(--font-display);
  font-size: 26px;
  letter-spacing: -0.02em;
}

.member-profile__state {
  margin: 0;
}

.member-profile__section {
  display: grid;
  gap: 8px;
  padding-top: 12px;
  border-top: 1px dashed var(--line);
}

.member-profile__label {
  margin: 0;
  color: var(--muted);
  font-size: 12px;
  font-weight: 700;
  letter-spacing: 0.12em;
  text-transform: uppercase;
}

.member-profile__headline {
  margin: 0;
  font-family: var(--font-serif);
  font-size: 17px;
  line-height: 1.6;
}

.member-profile__tags {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
  margin: 0;
}

.member-profile__prompts {
  display: grid;
  gap: 10px;
  margin: 0;
}

.member-profile__prompts dd {
  margin: 2px 0 0;
  font-size: 14.5px;
  line-height: 1.6;
}

.member-profile__note {
  margin: 0;
  padding-top: 10px;
  border-top: 1px dashed var(--line);
}

.member-profile__actions {
  display: flex;
  justify-content: flex-end;
  gap: 10px;
  padding-top: 6px;
}
</style>
