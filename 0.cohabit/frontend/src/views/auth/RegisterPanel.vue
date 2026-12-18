<script setup lang="ts">
import { computed, nextTick, onMounted, onUnmounted, reactive, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { apiErrorCode, apiErrorMessage } from '@/api/client'
import {
  collegeOptions,
  fetchCatalog,
  findCollege,
  findMajor,
  majorBelongsToCollege,
  majorOptions,
  type CatalogPayload,
} from '@/api/catalog'
import CatalogCombobox from '@/components/catalog/CatalogCombobox.vue'
import { useAuthStore, type Gender } from '@/stores/auth'
import { resolveAuthRedirect } from '@/router/redirect'
import { isEmailLike, toFieldErrors, validationSummary } from '@/views/auth/form'

const props = defineProps<{ active: boolean }>()
const emit = defineEmits<{
  (event: 'switch', mode: 'login'): void
}>()

const auth = useAuthStore()
const route = useRoute()
const router = useRouter()

const form = reactive({
  email: '',
  code: '',
  password: '',
  nickname: '',
  gender: 'MALE' as Gender,
  college_code: '',
  major_code: '',
  invite_code: '',
})

const fieldErrors = ref<Record<string, string>>({})
const formError = ref('')
const submitting = ref(false)
const sending = ref(false)
const countdown = ref(0)
const codeNotice = ref('')
const devCodeHint = ref('')
const emailTaken = ref(false)
const emailInput = ref<HTMLInputElement | null>(null)

const catalog = ref<CatalogPayload | null>(null)
const catalogLoading = ref(false)
const catalogError = ref('')

const collegeOptionsList = computed(() => collegeOptions(catalog.value))
const majorOptionsList = computed(() => majorOptions(catalog.value, form.college_code || undefined))
const selectedCollege = computed(() => findCollege(catalog.value, form.college_code))

const catalogDisabled = computed(() => catalogLoading.value || Boolean(catalogError.value))
const collegePlaceholder = computed(() => {
  if (catalogLoading.value) {
    return '正在加载学院目录…'
  }
  if (catalogError.value) {
    return '目录加载失败'
  }
  return '搜索学院代码或名称，例如 09 / 计算机'
})
const majorPlaceholder = computed(() => {
  if (catalogLoading.value) {
    return '正在加载专业目录…'
  }
  if (catalogError.value) {
    return '目录加载失败'
  }
  if (selectedCollege.value) {
    return `搜索 ${selectedCollege.value.name} 的专业`
  }
  return '可搜索全部专业，例如 090 / 计算机'
})

const sendLabel = computed(() => {
  if (sending.value) {
    return '发送中…'
  }
  if (countdown.value > 0) {
    return `${countdown.value}s 后重发`
  }
  return '发送验证码'
})

let timer: ReturnType<typeof setInterval> | null = null

function stopTimer(): void {
  if (timer !== null) {
    clearInterval(timer)
    timer = null
  }
}

function startCountdown(seconds = 60): void {
  stopTimer()
  countdown.value = seconds
  timer = setInterval(() => {
    countdown.value -= 1
    if (countdown.value <= 0) {
      countdown.value = 0
      stopTimer()
    }
  }, 1000)
}

onUnmounted(stopTimer)

function focusEmail(): void {
  void nextTick(() => emailInput.value?.focus())
}

async function loadCatalog(): Promise<void> {
  catalogLoading.value = true
  catalogError.value = ''
  try {
    catalog.value = await fetchCatalog()
  } catch {
    catalog.value = null
    catalogError.value = '学院与专业目录加载失败，请重试。'
  } finally {
    catalogLoading.value = false
  }
}

function clearFieldError(field: string): void {
  if (!fieldErrors.value[field]) {
    return
  }
  const next = { ...fieldErrors.value }
  delete next[field]
  fieldErrors.value = next
}

/** 切换学院：保留本院专业，清空不兼容专业（§7.2）。 */
function onCollegeChange(code: string): void {
  form.college_code = code
  clearFieldError('college_code')
  if (form.major_code && !majorBelongsToCollege(catalog.value, form.major_code, code)) {
    form.major_code = ''
    clearFieldError('major_code')
  }
}

/** 选择专业：未选学院或跨学院搜索时，自动回填所属学院（§7.2）。 */
function onMajorChange(code: string): void {
  form.major_code = code
  clearFieldError('major_code')
  if (!code) {
    return
  }
  const major = findMajor(catalog.value, code)
  if (major && major.college_code !== form.college_code) {
    form.college_code = major.college_code
    clearFieldError('college_code')
  }
}

onMounted(() => {
  void loadCatalog()
  if (props.active) {
    focusEmail()
  }
})

watch(
  () => props.active,
  (active) => {
    if (active) {
      focusEmail()
    }
  },
)

function applyServerError(caught: unknown): void {
  const code = apiErrorCode(caught)
  if (code === 'VALIDATION_ERROR') {
    fieldErrors.value = { ...fieldErrors.value, ...toFieldErrors(caught) }
    formError.value = validationSummary(fieldErrors.value)
    return
  }
  if (code === 'EMAIL_TAKEN') {
    const message = '这个邮箱已经注册过了，直接登录？'
    fieldErrors.value = { ...fieldErrors.value, email: message }
    emailTaken.value = true
    formError.value = message
    return
  }
  if (code === 'INVITE_INVALID' || code === 'INVITE_REQUIRED') {
    const message = apiErrorMessage(caught)
    fieldErrors.value = { ...fieldErrors.value, invite_code: message }
    formError.value = message
    return
  }
  if (code === 'CODE_INVALID' || code === 'CODE_EXPIRED') {
    const message = apiErrorMessage(caught)
    fieldErrors.value = { ...fieldErrors.value, code: message }
    formError.value = message
    return
  }
  formError.value = apiErrorMessage(caught)
}

async function sendCode(): Promise<void> {
  formError.value = ''
  codeNotice.value = ''
  devCodeHint.value = ''
  const email = form.email.trim()
  if (!isEmailLike(email)) {
    fieldErrors.value = { ...fieldErrors.value, email: '请输入有效邮箱，例如 name@example.com。' }
    return
  }
  sending.value = true
  try {
    const devCode = await auth.sendCode(email)
    if (devCode) {
      devCodeHint.value = `演示模式验证码：${devCode}（不会自动填入）`
    } else {
      codeNotice.value = '验证码已发送，请查收邮箱，10 分钟内有效。'
    }
    startCountdown()
  } catch (caught) {
    applyServerError(caught)
  } finally {
    sending.value = false
  }
}

async function submit(): Promise<void> {
  formError.value = ''
  fieldErrors.value = {}
  emailTaken.value = false

  const email = form.email.trim()
  const nickname = form.nickname.trim()
  const invite = form.invite_code.trim()
  const errors: Record<string, string> = {}

  if (!isEmailLike(email)) {
    errors.email = '请输入有效邮箱，例如 name@example.com。'
  }
  if (!/^\d{6}$/.test(form.code.trim())) {
    errors.code = '请输入 6 位数字验证码。'
  }
  if (form.password.length < 8) {
    errors.password = '密码至少 8 位。'
  } else if (form.password.length > 64) {
    errors.password = '密码最多 64 位。'
  }
  if (!nickname) {
    errors.nickname = '请填写昵称。'
  } else if (nickname.length > 20) {
    errors.nickname = '昵称最多 20 个字。'
  }
  if (!form.college_code) {
    errors.college_code = '请选择学院。'
  } else if (catalog.value && !findCollege(catalog.value, form.college_code)) {
    errors.college_code = '请从目录中选择学院。'
  }
  if (!form.major_code) {
    errors.major_code = '请选择专业。'
  } else if (catalog.value && !findMajor(catalog.value, form.major_code)) {
    errors.major_code = '请从目录中选择专业。'
  } else if (
    form.college_code &&
    catalog.value &&
    !majorBelongsToCollege(catalog.value, form.major_code, form.college_code)
  ) {
    errors.major_code = '所选专业不属于该学院，请重新选择。'
  }

  if (Object.keys(errors).length > 0) {
    fieldErrors.value = errors
    formError.value = validationSummary(errors)
    return
  }

  submitting.value = true
  try {
    await auth.register({
      email,
      code: form.code.trim(),
      password: form.password,
      nickname,
      gender: form.gender,
      college_code: form.college_code,
      major_code: form.major_code,
      invite_code: invite,
    })
    await router.push(resolveAuthRedirect(auth, route.query.redirect))
  } catch (caught) {
    applyServerError(caught)
  } finally {
    submitting.value = false
  }
}
</script>

<template>
  <form class="form-grid" :aria-busy="submitting" @submit.prevent="submit">
    <p v-if="formError" class="error-box" role="alert">{{ formError }}</p>

    <div class="field">
      <label for="reg-email">校园邮箱</label>
      <div class="code-row">
        <input
          id="reg-email"
          ref="emailInput"
          v-model.trim="form.email"
          type="email"
          name="email"
          autocomplete="email"
          inputmode="email"
          placeholder="name@stu.edu.cn"
          required
          :aria-invalid="Boolean(fieldErrors.email)"
          :aria-describedby="fieldErrors.email ? 'reg-email-error' : undefined"
        />
        <button
          class="btn btn-ghost btn-small"
          type="button"
          :disabled="sending || countdown > 0"
          @click="sendCode"
        >
          {{ sendLabel }}
        </button>
      </div>
      <p v-if="fieldErrors.email" id="reg-email-error" class="field-error">
        {{ fieldErrors.email }}
      </p>
      <button
        v-if="emailTaken"
        class="link-button"
        type="button"
        @click="emit('switch', 'login')"
      >
        直接登录
      </button>
      <p v-if="devCodeHint" class="fine dev-hint" role="status">{{ devCodeHint }}</p>
      <p v-else-if="codeNotice" class="fine" role="status">{{ codeNotice }}</p>
    </div>

    <div class="field">
      <label for="reg-code">验证码</label>
      <input
        id="reg-code"
        v-model.trim="form.code"
        type="text"
        name="one-time-code"
        inputmode="numeric"
        autocomplete="one-time-code"
        maxlength="6"
        placeholder="6 位数字"
        required
        :aria-invalid="Boolean(fieldErrors.code)"
        :aria-describedby="fieldErrors.code ? 'reg-code-error' : undefined"
      />
      <p v-if="fieldErrors.code" id="reg-code-error" class="field-error">
        {{ fieldErrors.code }}
      </p>
    </div>

    <div class="field">
      <label for="reg-password">密码</label>
      <input
        id="reg-password"
        v-model="form.password"
        type="password"
        name="new-password"
        autocomplete="new-password"
        placeholder="8–64 位，避免纯数字或常见密码"
        required
        :aria-invalid="Boolean(fieldErrors.password)"
        :aria-describedby="fieldErrors.password ? 'reg-password-error' : undefined"
      />
      <p v-if="fieldErrors.password" id="reg-password-error" class="field-error">
        {{ fieldErrors.password }}
      </p>
    </div>

    <div class="form-row">
      <div class="field">
        <label for="reg-nickname">昵称</label>
        <input
          id="reg-nickname"
          v-model.trim="form.nickname"
          type="text"
          name="nickname"
          autocomplete="nickname"
          maxlength="20"
          placeholder="别人怎么称呼你"
          required
          :aria-invalid="Boolean(fieldErrors.nickname)"
          :aria-describedby="fieldErrors.nickname ? 'reg-nickname-error' : undefined"
        />
        <p v-if="fieldErrors.nickname" id="reg-nickname-error" class="field-error">
          {{ fieldErrors.nickname }}
        </p>
      </div>

      <div class="field readonly-field">
        <span class="readonly-label">年级</span>
        <p id="reg-grade" class="readonly-value">2026 级</p>
        <p class="fine">注册即 2026 级，不可修改。</p>
      </div>
    </div>

    <fieldset class="field choice-field">
      <legend class="field-legend">性别</legend>
      <div class="choice-group">
        <label class="choice" :class="{ selected: form.gender === 'MALE' }">
          <input v-model="form.gender" type="radio" name="gender" value="MALE" />
          <span>男</span>
        </label>
        <label class="choice" :class="{ selected: form.gender === 'FEMALE' }">
          <input v-model="form.gender" type="radio" name="gender" value="FEMALE" />
          <span>女</span>
        </label>
      </div>
      <p class="fine">为了同性别组寝，注册后不能修改。</p>
    </fieldset>

    <div v-if="catalogError" class="catalog-status" role="alert">
      <p class="field-error">{{ catalogError }}</p>
      <button class="link-button" type="button" @click="loadCatalog">重试加载目录</button>
    </div>

    <div class="form-row">
      <div class="field">
        <label for="reg-college">学院</label>
        <CatalogCombobox
          input-id="reg-college"
          name="college"
          aria-label="学院"
          :model-value="form.college_code"
          :options="collegeOptionsList"
          :placeholder="collegePlaceholder"
          :disabled="catalogDisabled"
          empty-text="没有匹配的学院，请检查代码或名称"
          @update:model-value="onCollegeChange"
        />
        <p v-if="fieldErrors.college_code" id="reg-college-error" class="field-error">
          {{ fieldErrors.college_code }}
        </p>
      </div>

      <div class="field">
        <label for="reg-major">专业</label>
        <CatalogCombobox
          input-id="reg-major"
          name="major"
          aria-label="专业"
          :model-value="form.major_code"
          :options="majorOptionsList"
          :placeholder="majorPlaceholder"
          :disabled="catalogDisabled"
          empty-text="没有匹配的专业，请检查代码或名称"
          @update:model-value="onMajorChange"
        />
        <p v-if="fieldErrors.major_code" id="reg-major-error" class="field-error">
          {{ fieldErrors.major_code }}
        </p>
        <p v-else-if="!catalogDisabled" class="fine">
          {{ selectedCollege ? '仅显示本院专业；清空学院可搜索全部专业。' : '可搜索全部专业，选中后自动填学院。' }}
        </p>
      </div>
    </div>

    <p class="fine catalog-notice">学院与专业注册后不可修改，请确认后再提交。</p>

    <div class="field">
      <label for="reg-invite">邀请码（如有）</label>
      <input
        id="reg-invite"
        v-model.trim="form.invite_code"
        type="text"
        name="invite-code"
        autocomplete="off"
        maxlength="12"
        placeholder="没有可留空"
        :aria-invalid="Boolean(fieldErrors.invite_code)"
        :aria-describedby="fieldErrors.invite_code ? 'reg-invite-error' : undefined"
      />
      <p v-if="fieldErrors.invite_code" id="reg-invite-error" class="field-error">
        {{ fieldErrors.invite_code }}
      </p>
    </div>

    <button class="btn btn-primary btn-block" type="submit" :disabled="submitting">
      {{ submitting ? '正在创建账号…' : '用校园邮箱开始' }}
    </button>

    <p class="fine">
      资料只用于同学院、同性别的舍友匹配；联系方式默认不可见，双方同意后才展示。
    </p>
  </form>

  <p class="fine auth-switch">
    已有账号？
    <button class="link-button" type="button" @click="emit('switch', 'login')">直接登录</button>
  </p>
</template>

<style scoped>
.readonly-field {
  align-content: start;
  border: 1px dashed var(--line);
  border-radius: 12px;
  padding: 10px 13px;
  background: var(--sand);
}

.readonly-label {
  color: var(--muted);
  font-size: 12px;
}

.readonly-value {
  margin: 0;
  font-size: 15px;
}

.readonly-field .fine {
  margin: 0;
}

.catalog-status {
  display: grid;
  gap: 6px;
  justify-items: start;
}

.catalog-status .field-error {
  margin: 0;
}

.catalog-notice {
  margin: 0;
}
</style>
