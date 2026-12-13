/**
 * 导航图标（Dock 与胶囊导航共用一套）。
 *
 * 统一 24×24 视图框、描边风格；`fill` 里放需要实心的小点（如信封内的光线）。
 * 只放“路径数据”，不引入组件，避免两处各写一份 SVG 漂移。
 */
export interface NavIcon {
  /** 描边路径（stroke=currentColor） */
  paths: string[]
  /** 需要实心的小元素（可选），同样是 path 的 d */
  solids?: string[]
  /** 圆形（cx cy r） */
  circles?: Array<[number, number, number]>
  /** 椭圆（cx cy rx ry） */
  ellipses?: Array<[number, number, number, number]>
  /** 矩形（x y w h r） */
  rects?: Array<[number, number, number, number, number]>
}

export const NAV_ICONS: Record<'plaza' | 'match' | 'requests' | 'rooms', NavIcon> = {
  // 广场：一片楼
  plaza: {
    paths: [
      'M3 20V10.5h5.2V20',
      'M8.2 20V5.2h7.6V20',
      'M15.8 20v-6.6H21V20',
      'M2.4 20h19.2',
      'M10.6 8.4h.01M13.4 8.4h.01M10.6 11.6h.01M13.4 11.6h.01',
    ],
  },
  // 匹配：两个人
  match: {
    paths: [
      'M3.5 19c.6-3 2.8-4.6 5.5-4.6S14 16 14.6 19',
      'M15.5 18.4c.4-2 1.8-3.2 3.6-3.2 1.2 0 2.2.5 2.9 1.4',
    ],
    circles: [
      [9, 9, 3.2],
      [16.5, 10.5, 2.4],
    ],
  },
  // 请求：信封
  requests: {
    paths: ['M3.8 7.4 12 13.2l8.2-5.8'],
    rects: [[3.2, 5.6, 17.6, 12.8, 2.2]],
  },
  // 寝室：上下铺
  rooms: {
    paths: [
      'M4 3.5v17',
      'M4 7.6h13.4',
      'M4 10.6h13.4',
      'M17.4 7.6v12.9',
      'M17.4 12h2.7M17.4 14.6h2.7M17.4 17.2h2.7',
      'M20.1 7.6v12.9',
      'M6.6 16.4h10.8',
      'M8.4 16.4v4.1M15.2 16.4v4.1',
    ],
    ellipses: [[8.7, 5.9, 3.05, 1.9]],
    rects: [[10.8, 17.5, 2.4, 1.5, 0.6]],
  },
}

/** 把图标数据渲染成 SVG 子元素时用的顺序，两个组件共用 */
export function iconKey(icon: string): keyof typeof NAV_ICONS {
  return icon === 'plaza' || icon === 'match' || icon === 'requests' ? icon : 'rooms'
}
