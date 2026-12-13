import { reactive } from 'vue'

/**
 * 纸飞机投递：点「发起邀请」后，一架纸飞机从按钮起飞，飞进「请求」入口。
 * 用一个模块级单例维护，页面里任何地方都能调，浮层只挂一次（AppShell）。
 */
export type Point = { x: number; y: number }

export type PaperPlaneState = {
  active: boolean
  from: Point
  to: Point
  /** 落地后要高亮一下的「请求」入口 */
  target: Element | null
  token: number
}

export const paperPlaneState = reactive<PaperPlaneState>({
  active: false,
  from: { x: 0, y: 0 },
  to: { x: 0, y: 0 },
  target: null,
  token: 0,
})

/** 找「请求」入口：桌面是胶囊导航，移动端是底部 Dock，都找不到就落到右上角。 */
export function resolveRequestsTarget(): Element | null {
  if (typeof document === 'undefined') {
    return null
  }
  const items = Array.from(
    document.querySelectorAll('.pill-nav-item, .dock-item, a, button'),
  )
  const hit = items.find((element) => {
    const text = (element.textContent ?? '').trim()
    return text.startsWith('请求') && !element.closest('dialog')
  })
  return hit ?? null
}

function centerOf(element: Element | null): Point | null {
  if (!element) {
    return null
  }
  const box = element.getBoundingClientRect()
  if (!box.width || !box.height) {
    return null
  }
  return { x: box.left + box.width / 2, y: box.top + box.height / 2 }
}

/** 起飞：from 一般是按钮的 rect，to 省略时自动找「请求」入口。 */
export function sendPaperPlane(from: Element | DOMRect | Point | null, to?: Element | null): void {
  const start =
    from instanceof Element
      ? centerOf(from)
      : from && 'x' in from && 'y' in from
        ? { x: (from as Point).x, y: (from as Point).y }
        : from
          ? {
              x: (from as DOMRect).left + (from as DOMRect).width / 2,
              y: (from as DOMRect).top + (from as DOMRect).height / 2,
            }
          : null
  if (!start) {
    return
  }
  const target = to ?? resolveRequestsTarget()
  const end = centerOf(target) ?? { x: window.innerWidth - 48, y: 44 }

  paperPlaneState.from = start
  paperPlaneState.to = end
  paperPlaneState.target = target
  paperPlaneState.token += 1
  paperPlaneState.active = true
}
