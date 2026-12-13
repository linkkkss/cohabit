import { createRouter, createWebHistory, type RouteRecordRaw } from 'vue-router'
import { onSessionExpired } from '@/api/client'
import { useAuthStore } from '@/stores/auth'
import { resolveAuthRedirect } from '@/router/redirect'

declare module 'vue-router' {
  interface RouteMeta {
    title?: string
    /** 需要登录；未登录跳 /login 并带上 redirect。 */
    requiresAuth?: boolean
    /** 需要画像 100%；未完成跳 /onboarding。 */
    requiresProfile?: boolean
    /** 已入寝用户不能进入（跳 /rooms）；当前无路由使用，保留供将来页面使用。 */
    requiresNoRoom?: boolean
    /** 仅游客可见（登录页）；已登录用户直接回到落点。 */
    guestOnly?: boolean
    /** 不套站点头尾（开场动画这类整屏页面）。 */
    bare?: boolean
  }
}

const routes: RouteRecordRaw[] = [
  {
    path: '/',
    name: 'home',
    component: () => import('@/views/HomeView.vue'),
    meta: { title: '先聊清楚，再住一起' },
  },
  {
    path: '/intro',
    name: 'intro',
    component: () => import('@/views/IntroView.vue'),
    meta: { title: '穿过光隧道', bare: true },
  },
  {
    path: '/login',
    name: 'login',
    component: () => import('@/views/LoginView.vue'),
    meta: { title: '登录', guestOnly: true },
  },
  {
    path: '/onboarding',
    name: 'onboarding',
    component: () => import('@/views/OnboardingView.vue'),
    meta: { title: '完善画像', requiresAuth: true },
  },
  {
    path: '/match',
    name: 'match',
    component: () => import('@/views/MatchView.vue'),
    // 在寝用户也可只读浏览匹配页（不能发起邀请，由页面内的只读态兜住）。
    meta: {
      title: '匹配',
      requiresAuth: true,
      requiresProfile: true,
    },
  },
  {
    path: '/plaza',
    name: 'plaza',
    component: () => import('@/views/PlazaView.vue'),
    meta: { title: '寝室广场' },
  },
  {
    path: '/connections',
    name: 'connections',
    component: () => import('@/views/ConnectionsView.vue'),
    meta: { title: '组寝请求', requiresAuth: true },
  },
  {
    path: '/connections/:id(\\d+)',
    name: 'connection-detail',
    component: () => import('@/views/ConnectionsView.vue'),
    meta: { title: '请求详情', requiresAuth: true },
  },
  {
    path: '/notifications',
    name: 'notifications',
    component: () => import('@/views/NotificationsView.vue'),
    meta: { title: '通知', requiresAuth: true },
  },
  {
    path: '/rooms',
    name: 'rooms',
    component: () => import('@/views/RoomsView.vue'),
    meta: { title: '我的寝室', requiresAuth: true },
  },
  {
    path: '/rooms/:code',
    name: 'room-detail',
    component: () => import('@/views/RoomDetailView.vue'),
    meta: { title: '寝室详情' },
  },
  {
    // 公开分享页（docs/05 §7.1，P4 新增）：无鉴权，只展示寝室概况。
    path: '/r/:code',
    name: 'public-room',
    component: () => import('@/views/PublicRoomView.vue'),
    meta: { title: '寝室分享' },
  },
  {
    path: '/profile',
    name: 'profile',
    component: () => import('@/views/ProfileView.vue'),
    meta: { title: '我的画像', requiresAuth: true },
  },
  {
    // 设置（docs/05 §7）：基础资料、联系方式、拉黑列表、注销；需要登录。
    path: '/settings',
    name: 'settings',
    component: () => import('@/views/settings/SettingsPage.vue'),
    meta: { title: '设置', requiresAuth: true },
  },
  {
    // 规则说明（公开静态页，未登录可读）。
    path: '/rules',
    name: 'rules',
    component: () => import('@/views/content/RulesPage.vue'),
    meta: { title: '规则说明' },
  },
  {
    // 隐私说明（公开静态页，未登录可读）。
    path: '/privacy',
    name: 'privacy',
    component: () => import('@/views/content/PrivacyPage.vue'),
    meta: { title: '隐私说明' },
  },
  {
    path: '/:pathMatch(.*)*',
    name: 'not-found',
    component: () => import('@/views/NotFoundView.vue'),
    meta: { title: '页面不存在' },
  },
]

/** 用户是否偏好减少动效（docs/05 §2.4）。 */
function prefersReducedMotion(): boolean {
  return (
    typeof window !== 'undefined' &&
    typeof window.matchMedia === 'function' &&
    window.matchMedia('(prefers-reduced-motion: reduce)').matches
  )
}

/** sticky 头部 + 离线横条占位，供锚点滚动让位；高度由 AppShell 实测写入。 */
function stickyOffset(): number {
  if (typeof window === 'undefined') return 88
  const styles = window.getComputedStyle(document.documentElement)
  const header = Number.parseInt(styles.getPropertyValue('--shell-header-h'), 10)
  const notice = Number.parseInt(styles.getPropertyValue('--shell-notice-h'), 10)
  return (Number.isFinite(header) && header > 0 ? header : 72) + (Number.isFinite(notice) ? notice : 0) + 16
}

/** 站内锚点（规则/隐私页的页内目录）跳转前先确认目标存在，避免选择器异常。 */
function hasAnchor(hash: string): boolean {
  if (!hash || hash === '#' || typeof document === 'undefined') return false
  try {
    return document.querySelector(hash) !== null
  } catch {
    return false
  }
}

const router = createRouter({
  history: createWebHistory(import.meta.env.BASE_URL),
  routes,
  scrollBehavior(to, _from, savedPosition) {
    if (savedPosition) return savedPosition
    if (to.hash && hasAnchor(to.hash)) {
      return {
        el: to.hash,
        top: stickyOffset(),
        behavior: prefersReducedMotion() ? 'auto' : 'smooth',
      }
    }
    return { top: 0 }
  },
})

/** 本次打开页面时是否落在站点根路径（决定要不要放过场动画） */
const bootedAtRoot =
  typeof window !== 'undefined' && (window.location.pathname === '/' || window.location.pathname === '')
let introPlayed = false

router.beforeEach(async (to) => {
  const auth = useAuthStore()
  const needsSession = Boolean(
    to.meta.requiresAuth || to.meta.requiresProfile || to.meta.requiresNoRoom || to.meta.guestOnly,
  )

  // 受保护页面必须等静默 refresh 完成；公开页面后台恢复，避免后端不可用时首屏被拖住。
  if (needsSession) {
    await auth.ensureReady()
  } else {
    void auth.ensureReady()
  }

  // 每次「打开网站」（刷新或新开标签落在 /）都先放过场动画；
  // 用模块级标记只拦一次，站内点「首页」不会再被弹回动画。
  if (bootedAtRoot && !introPlayed && to.name === 'home') {
    introPlayed = true
    return { name: 'intro', replace: true }
  }

  if (to.meta.guestOnly && auth.isAuthenticated) {
    return resolveAuthRedirect(auth, to.query.redirect)
  }
  if (to.meta.requiresAuth && !auth.isAuthenticated) {
    return { name: 'login', query: { redirect: to.fullPath } }
  }
  if (to.meta.requiresProfile && !auth.isProfileComplete) {
    return { name: 'onboarding', query: { redirect: to.fullPath } }
  }
  if (to.meta.requiresNoRoom && auth.hasRoom) {
    return { name: 'rooms' }
  }
  return true
})

router.afterEach((to) => {
  document.title = to.meta.title ? `${to.meta.title} · Cohabit` : 'Cohabit · 寝投意合'
})

// 单航班刷新失败后：清空内存会话，并保证只跳一次登录页。
let redirectingToLogin = false
onSessionExpired(() => {
  const auth = useAuthStore()
  const current = router.currentRoute.value
  auth.handleSessionExpired()

  const needsRedirect = Boolean(current.meta.requiresAuth || current.meta.requiresProfile)
  if (!needsRedirect || redirectingToLogin) {
    return
  }
  redirectingToLogin = true
  void router
    .replace({ name: 'login', query: { redirect: current.fullPath } })
    .catch(() => undefined)
    .finally(() => {
      redirectingToLogin = false
    })
})

export default router
