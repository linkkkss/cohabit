<script setup lang="ts">
/**
 * 首页。
 *
 * 结构：主视觉（左文案 + 右「合住档案」）→ 机制跑马灯 → 三步 → 能做什么
 * → 规则先行（深色带）→ 引言 → 常见问题 → 收尾 CTA。
 * 不含产品截图：图示交给真实页面，首页只负责把「为什么这样做」讲清楚。
 *
 * 动效约定：
 * - 首屏用 CSS 动画做阶梯入场（不依赖 JS，SSR/降级都安全）；
 * - 滚动进视口用 [data-reveal] + IntersectionObserver 一次性点亮；
 * - 档案卡随指针轻微透视倾斜，触屏与 prefers-reduced-motion 下自动关闭。
 */
import { onBeforeUnmount, onMounted, ref } from 'vue'
import { RouterLink } from 'vue-router'
import FoldText from '@/components/fx/FoldText.vue'
import Magnet from '@/components/fx/Magnet.vue'
import ScrollFloat from '@/components/fx/ScrollFloat.vue'
import ShinyText from '@/components/fx/ShinyText.vue'
import SpecularButton from '@/components/fx/SpecularButton.vue'

const traits = [
  { key: '作息', value: 92 },
  { key: '整洁', value: 88 },
  { key: '社交', value: 76 },
  { key: '声音', value: 84 },
  { key: '边界', value: 95 },
  { key: '开销', value: 70 },
]

const steps = [
  {
    number: '01',
    tag: '画像',
    title: '把话说在前面',
    body: '六维画像 + 红线：作息、整洁、社交、噪声、边界、消费，先对齐再见面。',
  },
  {
    number: '02',
    tag: '确认',
    title: '双向确认，不尴尬',
    body: '邀请或申请都需对方同意；联系方式只在双方确认后出现，不公开、不群发。',
  },
  {
    number: '03',
    tag: '成寝',
    title: '确认，再一起住',
    body: '线下聊清楚后回站二次确认，才正式建寝/入寝；任何一步都能体面退出。',
  },
]

const capabilities = [
  {
    title: '六维画像',
    body: '作息、整洁、社交、声音、边界、开销，每个维度一个 0–100 的分，再合成总契合度。',
  },
  {
    title: '红线清单',
    body: '把「不能接受」的事单独勾出来。踩线的候选仍会列出，但会单独标注、分数封顶 59。',
  },
  {
    title: '同院系候选池',
    body: '只在同一个学院里找人；广场和匹配看到的是同一批候选人，不用反复核对口径。',
  },
  {
    title: '双向确认',
    body: '申请和邀请都要对方点头；任何一步都能退出，不制造「必须成」的压力。',
  },
  {
    title: '联系方式',
    body: '只有双方都同意之后才会出现；请求一关闭或过期就立刻隐藏，不留快照。',
  },
  {
    title: '寝室与门牌',
    body: '2 / 4 / 6 人间，成员满了自动锁定；门牌页只展示人数、标签与成员昵称。',
  },
]

const guardrails = [
  {
    title: '隐私按状态给',
    body: '联系方式只在「已接受 / 待确认」阶段可见，关闭或过期立即隐藏；寝室公开页只返回人数、标签与昵称。',
  },
  {
    title: '边界可以调整',
    body: '可以举报、可以拉黑。拉黑只影响新的匹配与请求；已经成立的寝室不受影响，要分开走退出或解散。',
  },
  {
    title: '管理动作留痕',
    body: '管理员只在处理举报时查看双方联系方式，每次查看都写入审计日志，列表接口保持脱敏。',
  },
]

const faqs = [
  {
    q: '什么时候能看到对方的联系方式？',
    a: '对方同意之后。请求一旦关闭或过期，联系方式立即隐藏，不会留下快照。',
  },
  {
    q: '画像没答完可以用吗？',
    a: '可以浏览广场；进入匹配、发起申请或邀请，需要画像 100%。',
  },
  {
    q: '为什么只看到同学院的人？',
    a: '组寝范围限定在同一个学院里，候选、广场和匹配用的是同一套范围。',
  },
  {
    q: '已经有室友了，还能看匹配吗？',
    a: '可以看，但不能再发起申请或邀请；需要先退出当前寝室，才能重新开始。',
  },
  {
    q: '被标了红线会怎样？',
    a: '候选仍会出现，但会被单独标注、分数封顶 59，要不要继续由你自己判断。',
  },
  {
    q: '我的资料会被谁看到？',
    a: '广场只显示昵称、年级、院系专业与画像分；联系方式按请求状态可见，管理员只在处理举报时查看并留痕。',
  },
]

const tape = [
  '同院系匹配',
  '双向确认才可见联系方式',
  '画像 100% 才开始',
  '红线先讲清楚',
  '2 / 4 / 6 人间',
  '满员自动锁定',
]

const root = ref<HTMLElement | null>(null)
const art = ref<HTMLElement | null>(null)
let observer: IntersectionObserver | null = null
let reduced = false

onMounted(() => {
  reduced = window.matchMedia?.('(prefers-reduced-motion: reduce)').matches ?? false
  const targets = root.value?.querySelectorAll<HTMLElement>('[data-reveal]') ?? []
  if (!targets.length) return
  if (reduced || typeof IntersectionObserver === 'undefined') {
    targets.forEach((el) => el.classList.add('is-in'))
    return
  }
  observer = new IntersectionObserver(
    (entries) => {
      entries.forEach((entry) => {
        if (!entry.isIntersecting) return
        entry.target.classList.add('is-in')
        observer?.unobserve(entry.target)
      })
    },
    { rootMargin: '0px 0px -10% 0px', threshold: 0.12 },
  )
  targets.forEach((el) => observer?.observe(el))
})

onBeforeUnmount(() => {
  observer?.disconnect()
  observer = null
})

/** 指针在档案卡上移动时给一点透视，让纸片有厚度。 */
function onArtMove(event: PointerEvent) {
  if (reduced || event.pointerType !== 'mouse') return
  const el = art.value
  if (!el) return
  const rect = el.getBoundingClientRect()
  const dx = (event.clientX - (rect.left + rect.width / 2)) / rect.width
  const dy = (event.clientY - (rect.top + rect.height / 2)) / rect.height
  el.style.setProperty('--rx', `${(-dy * 4).toFixed(2)}deg`)
  el.style.setProperty('--ry', `${(dx * 5).toFixed(2)}deg`)
}

function resetArt() {
  const el = art.value
  if (!el) return
  el.style.setProperty('--rx', '0deg')
  el.style.setProperty('--ry', '0deg')
}
</script>

<template>
  <div ref="root" class="hx">
    <section class="hx-hero">
      <div class="container hx-hero__grid">
        <div class="hx-copy">
          <p class="hx-eyebrow"><span class="hx-eyebrow__square" aria-hidden="true"></span>Cohabit · 校园组寝</p>
          <h1 class="hx-display">
            <ScrollFloat text="先聊清楚，" :distance="120" :stretch="1.55" :stagger="0.045" />
            <em><ScrollFloat text="再住一起。" :distance="120" :stretch="1.55" :stagger="0.045" /></em>
          </h1>
          <p class="hx-lede">
            室友不是随机分配。用一份认真的画像，找到作息合拍、边界清楚的人；在交换联系方式之前，先把不能妥协的事讲明白。
          </p>
          <div class="hx-actions">
            <Magnet :padding="72" :strength="2.4" :max-offset="10">
              <SpecularButton to="/onboarding" size="lg" :radius="4" :thickness="1.6">开始完善画像</SpecularButton>
            </Magnet>
            <RouterLink class="hx-textlink" to="/plaza">
              先看看广场 <span aria-hidden="true">→</span>
            </RouterLink>
          </div>
          <ul class="hx-facts">
            <li>同院系</li>
            <li>双方同意才可见</li>
            <li>画像 100% 才开始</li>
            <li>红线先讲清楚</li>
          </ul>
        </div>

        <div class="hx-art" ref="art" aria-hidden="true" @pointermove="onArtMove" @pointerleave="resetArt">
          <span class="hx-art__ring"></span>
          <span class="hx-art__grid"></span>

          <div class="hx-dossier">
            <div class="hx-dossier__top">
              <span>合住档案 / Dossier</span>
              <span class="hx-dossier__no">NO.0193</span>
            </div>

            <div class="hx-person">
              <span class="hx-avatar">周</span>
              <div class="hx-person__meta">
                <b>周予安</b>
                <span>19-化学化工学院 · 193-化学</span>
                <span>男 · 2026 级 · 2 人寝</span>
              </div>
            </div>

            <div class="hx-score">
              <div class="hx-dial">
                <svg viewBox="0 0 100 100" aria-hidden="true">
                  <circle class="hx-dial__track" cx="50" cy="50" r="44" pathLength="100" />
                  <circle class="hx-dial__val" cx="50" cy="50" r="44" pathLength="100" />
                </svg>
              </div>
              <div class="hx-score__text">
                <b>92</b>
                <span>契合度</span>
              </div>
              <p class="hx-score__note">六维加权<br />高于本专业 96%</p>
            </div>

            <ul class="hx-traits">
              <li v-for="(trait, i) in traits" :key="trait.key" :style="{ '--i': i }">
                <span class="hx-traits__key">{{ trait.key }}</span>
                <span class="hx-bar"><i :style="{ '--v': `${trait.value}%` }"></i></span>
                <span class="hx-traits__val">{{ trait.value }}</span>
              </li>
            </ul>

            <div class="hx-dossier__foot">
              <span class="hx-redline">红线 · 寝室里抽烟</span>
              <span class="hx-dossier__hint">踩线候选单独列出，分数封顶 59</span>
            </div>
          </div>

          <div class="hx-seal">同院系<span>ONLY</span></div>
        </div>
      </div>

      <div class="hx-tape" aria-hidden="true">
        <div class="hx-tape__track">
          <span v-for="copy in 2" :key="copy" class="hx-tape__row">
            <span v-for="(item, i) in tape" :key="`${copy}-${i}`" class="hx-tape__item">
              {{ item }}<i>◆</i>
            </span>
          </span>
        </div>
      </div>
    </section>

    <section class="hx-steps container">
      <header class="hx-head" data-reveal>
        <div>
          <p class="hx-eyebrow"><span class="hx-eyebrow__square" aria-hidden="true"></span>How it works</p>
          <h2 class="hx-head__title">
            <FoldText
              text="三步，把“合不合”说清楚"
              trigger="view"
              :angle="88"
              :stagger="0.028"
              :duration="0.6"
              hinge="top"
            />
          </h2>
        </div>
        <p class="hx-head__note">每一步都可以退出；不制造“必须成”的压力。</p>
      </header>

      <ol class="hx-step-grid">
        <li v-for="(step, i) in steps" :key="step.number" class="hx-step" data-reveal :style="{ '--i': i }">
          <div class="hx-step__head">
            <span class="hx-step__no">{{ step.number }}</span>
            <span class="hx-step__rule" aria-hidden="true"></span>
            <span class="hx-step__tag">{{ step.tag }}</span>
          </div>
          <h3>{{ step.title }}</h3>
          <p>{{ step.body }}</p>
          <span class="hx-step__mark" aria-hidden="true">→</span>
        </li>
      </ol>
    </section>

    <section class="hx-caps container">
      <header class="hx-head" data-reveal>
        <div>
          <p class="hx-eyebrow"><span class="hx-eyebrow__square" aria-hidden="true"></span>What you get</p>
          <h2 class="hx-head__title">
            <FoldText
              text="不只是“找个室友”"
              trigger="view"
              :angle="88"
              :stagger="0.03"
              :duration="0.6"
              hinge="top"
            />
          </h2>
        </div>
        <p class="hx-head__note">六件事，把匹配从“看眼缘”拉回到可以讨论的层面。</p>
      </header>

      <ul class="hx-cap-grid">
        <li
          v-for="(cap, i) in capabilities"
          :key="cap.title"
          class="hx-cap"
          data-reveal
          :style="{ '--i': i }"
        >
          <span class="hx-cap__idx">{{ String(i + 1).padStart(2, '0') }}</span>
          <h3>{{ cap.title }}</h3>
          <p>{{ cap.body }}</p>
        </li>
      </ul>
    </section>

    <section class="hx-guard">
      <div class="container hx-guard__grid">
        <div class="hx-guard__lead" data-reveal>
          <p class="hx-eyebrow"><span class="hx-eyebrow__square" aria-hidden="true"></span>Rules first</p>
          <h2>我们先把「不好说」<br />的部分摆上台面。</h2>
          <p class="hx-guard__lede">
            匹配可以交给算法；住在一起，只能靠两个人都把话说清楚。所以在开始之前，先把规则、边界和数据去向写明白。
          </p>
          <RouterLink class="hx-guard__link" to="/rules">
            查看完整规则 <span aria-hidden="true">→</span>
          </RouterLink>
        </div>

        <ol class="hx-guard__list">
          <li v-for="(item, i) in guardrails" :key="item.title" data-reveal :style="{ '--i': i }">
            <span class="hx-guard__no">{{ String(i + 1).padStart(2, '0') }}</span>
            <div>
              <h3>{{ item.title }}</h3>
              <p>{{ item.body }}</p>
            </div>
          </li>
        </ol>
      </div>
    </section>

    <section class="hx-quote">
      <div class="container hx-quote__inner" data-reveal>
        <span class="hx-quote__mark" aria-hidden="true">“</span>
        <blockquote>
          <ShinyText
            text="先把不能接受的说出来，比住进去以后互相忍着更体面。"
            :speed="5.2"
            :angle="104"
            :shine-width="26"
            shine-color="var(--coral-dark)"
            :delay="0.4"
          />
        </blockquote>
        <p class="hx-quote__by">— 写在规则第一条</p>
      </div>
    </section>

    <section class="hx-faq container">
      <header class="hx-head" data-reveal>
        <div>
          <p class="hx-eyebrow"><span class="hx-eyebrow__square" aria-hidden="true"></span>FAQ</p>
          <h2 class="hx-head__title">你可能还想问</h2>
        </div>
        <p class="hx-head__note">「规则说明」里有完整条款。</p>
      </header>

      <div class="hx-faq__list">
        <details
          v-for="(item, i) in faqs"
          :key="item.q"
          class="hx-faq__item"
          data-reveal
          :style="{ '--i': i }"
        >
          <summary>
            <span>{{ item.q }}</span>
            <i aria-hidden="true"></i>
          </summary>
          <p>{{ item.a }}</p>
        </details>
      </div>
    </section>

    <section class="hx-cta">
      <div class="container hx-cta__inner" data-reveal>
        <span class="hx-cta__ring" aria-hidden="true"></span>
        <p class="hx-eyebrow">Start here</p>
        <h2 class="hx-cta__title">从一份画像开始，<br /><em>把话说明白。</em></h2>
        <p class="hx-cta__lede">
          先答完硬问题与六维自评，再决定要不要看候选；不着急也没关系，随时可以退出。
        </p>
        <div class="hx-actions hx-cta__actions">
          <Magnet :padding="72" :strength="2.4" :max-offset="10">
            <SpecularButton to="/onboarding" size="lg" :radius="4" :thickness="1.6">开始完善画像</SpecularButton>
          </Magnet>
          <RouterLink class="hx-textlink" to="/plaza">
            先看看广场 <span aria-hidden="true">→</span>
          </RouterLink>
        </div>
        <p class="hx-cta__note">仅校内学生使用 · 不向第三方开放</p>
      </div>
    </section>
  </div>
</template>

<style scoped>
.hx {
  overflow-x: clip;
}

/* ---------------------------------------------------------------- 主视觉 */
.hx-hero {
  position: relative;
  border-bottom: var(--bd);
  padding: 76px 0 0;
}

.hx-hero__grid {
  display: grid;
  grid-template-columns: minmax(0, 1.04fr) minmax(0, 0.96fr);
  align-items: center;
  gap: 56px;
  padding-bottom: 72px;
}

.hx-copy > * {
  animation: hx-rise 0.8s var(--ease-out) both;
}

.hx-copy > :nth-child(2) {
  animation-delay: 0.06s;
}

.hx-copy > :nth-child(3) {
  animation-delay: 0.16s;
}

.hx-copy > :nth-child(4) {
  animation-delay: 0.26s;
}

.hx-copy > :nth-child(5) {
  animation-delay: 0.34s;
}

.hx-eyebrow {
  display: inline-flex;
  align-items: center;
  gap: 9px;
  margin: 0 0 16px;
  color: var(--coral-dark);
  font-size: 11px;
  font-weight: 700;
  letter-spacing: 0.18em;
  text-transform: uppercase;
}

.hx-eyebrow__square {
  width: 9px;
  height: 9px;
  background: var(--coral);
  box-shadow: 3px 3px 0 var(--ink);
}

.hx-display {
  margin: 0;
  font-family: var(--font-serif);
  font-size: clamp(44px, 6.6vw, 78px);
  font-weight: 500;
  letter-spacing: 0;
  line-height: 0.99;
}

.hx-display em {
  color: var(--coral-display);
  font-style: italic;
}

.hx-lede {
  max-width: 540px;
  margin: 22px 0 0;
  color: var(--muted);
  font-size: 16px;
  line-height: 1.8;
}

.hx-actions {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 20px;
  margin-top: 30px;
}

.hx-textlink {
  display: inline-flex;
  align-items: center;
  gap: 7px;
  border-bottom: 1px solid var(--line-strong);
  padding-bottom: 3px;
  color: var(--ink);
  font-size: 13px;
  font-weight: 600;
  text-decoration: none;
  transition:
    color 0.18s ease,
    border-color 0.18s ease;
}

.hx-textlink span {
  transition: transform 0.22s var(--ease-spring);
}

.hx-textlink:hover {
  border-color: var(--ink);
  color: var(--coral-dark);
}

.hx-textlink:hover span {
  transform: translateX(4px);
}

.hx-facts {
  display: flex;
  flex-wrap: wrap;
  gap: 6px 18px;
  margin: 26px 0 0;
  padding: 0;
  list-style: none;
  color: var(--muted);
  font-size: 11.5px;
  letter-spacing: 0.04em;
}

.hx-facts li {
  position: relative;
  padding-left: 13px;
}

.hx-facts li::before {
  position: absolute;
  top: 0.62em;
  left: 0;
  width: 5px;
  height: 5px;
  background: var(--coral);
  content: "";
}

/* ---------------------------------------------------------------- 档案卡 */
.hx-art {
  position: relative;
  min-height: 440px;
  perspective: 900px;
}

.hx-art__ring {
  position: absolute;
  top: -22px;
  left: -26px;
  width: 190px;
  height: 190px;
  border: 2px solid var(--coral);
  border-radius: 999px;
  opacity: 0.5;
}

.hx-art__grid {
  position: absolute;
  right: -18px;
  bottom: 26px;
  width: 150px;
  height: 150px;
  border: 2px solid var(--ink);
  transform: rotate(9deg);
  opacity: 0.18;
}

.hx-dossier {
  position: relative;
  z-index: 2;
  max-width: 452px;
  margin-left: auto;
  border: var(--bd);
  padding: 20px 22px 18px;
  background: var(--paper-raised);
  box-shadow: 9px 9px 0 var(--ink);
  transform: rotateX(var(--rx, 0deg)) rotateY(var(--ry, 0deg)) rotate(-1.1deg);
  transition: transform 0.35s var(--ease-out-soft);
  animation: hx-rise 0.9s var(--ease-out) 0.24s both;
}

.hx-dossier__top {
  display: flex;
  align-items: center;
  justify-content: space-between;
  border-bottom: 1.5px dashed var(--line-strong);
  padding-bottom: 10px;
  color: var(--muted);
  font-size: 10px;
  letter-spacing: 0.16em;
  text-transform: uppercase;
}

.hx-dossier__no {
  color: var(--coral-dark);
  font-weight: 700;
}

.hx-person {
  display: flex;
  align-items: center;
  gap: 13px;
  padding: 15px 0 13px;
}

.hx-avatar {
  display: grid;
  width: 52px;
  height: 52px;
  flex: 0 0 auto;
  place-items: center;
  border: var(--bd);
  background: var(--sand);
  font-family: var(--font-serif);
  font-size: 24px;
  line-height: 1;
}

.hx-person__meta {
  display: flex;
  flex-direction: column;
  gap: 2px;
  min-width: 0;
}

.hx-person__meta b {
  font-family: var(--font-serif);
  font-size: 21px;
  font-weight: 600;
  letter-spacing: 0.01em;
  line-height: 1.2;
}

.hx-person__meta span {
  color: var(--muted);
  font-size: 11.5px;
  line-height: 1.5;
}

.hx-score {
  display: flex;
  align-items: center;
  gap: 12px;
  border-block: 1.5px solid var(--ink);
  padding: 12px 0;
}

.hx-dial {
  width: 62px;
  height: 62px;
  flex: 0 0 auto;
}

.hx-dial svg {
  display: block;
  width: 100%;
  height: 100%;
  transform: rotate(-90deg);
}

.hx-dial__track,
.hx-dial__val {
  fill: none;
  stroke-width: 7;
}

.hx-dial__track {
  stroke: var(--sand-deep);
}

.hx-dial__val {
  stroke: var(--coral);
  stroke-dasharray: 100;
  stroke-dashoffset: 100;
  animation: hx-dial 1.3s var(--ease-out) 0.5s forwards;
}

.hx-score__text {
  display: flex;
  flex-direction: column;
  line-height: 1;
}

.hx-score__text b {
  font-family: var(--font-serif);
  font-size: 36px;
  font-weight: 600;
}

.hx-score__text span {
  margin-top: 4px;
  color: var(--muted);
  font-size: 10.5px;
  letter-spacing: 0.16em;
}

.hx-score__note {
  margin: 0 0 0 auto;
  color: var(--muted);
  font-size: 10.5px;
  line-height: 1.55;
  text-align: right;
}

.hx-traits {
  display: grid;
  gap: 7px;
  margin: 14px 0 0;
  padding: 0;
  list-style: none;
}

.hx-traits li {
  display: grid;
  grid-template-columns: 32px minmax(0, 1fr) 24px;
  align-items: center;
  gap: 9px;
}

.hx-traits__key {
  color: var(--ink-soft);
  font-size: 11px;
}

.hx-traits__val {
  color: var(--muted);
  font-size: 10.5px;
  text-align: right;
  font-variant-numeric: tabular-nums;
}

.hx-bar {
  display: block;
  height: 7px;
  border: 1.5px solid var(--ink);
  background: var(--paper-deep);
}

.hx-bar i {
  display: block;
  width: 0;
  height: 100%;
  background: var(--coral);
  animation: hx-bar 0.9s var(--ease-out) both;
  animation-delay: calc(0.62s + var(--i) * 0.07s);
}

.hx-dossier__foot {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 8px 10px;
  border-top: 1.5px dashed var(--line-strong);
  margin-top: 15px;
  padding-top: 12px;
}

.hx-redline {
  border: 1.5px solid var(--coral-dark);
  padding: 3px 8px;
  background: var(--coral-soft);
  color: var(--coral-dark);
  font-size: 10.5px;
  font-weight: 600;
  letter-spacing: 0.02em;
}

.hx-dossier__hint {
  color: var(--muted);
  font-size: 10px;
}

.hx-seal {
  position: absolute;
  bottom: -26px;
  left: -26px;
  z-index: 3;
  display: grid;
  width: 86px;
  height: 86px;
  place-items: center;
  border: var(--bd);
  background: var(--paper);
  box-shadow: 4px 4px 0 var(--ink);
  color: var(--coral-dark);
  font-family: var(--font-serif);
  font-size: 13px;
  font-weight: 600;
  line-height: 1.35;
  text-align: center;
  transform: rotate(8deg);
  animation: hx-float 7s ease-in-out 1.2s infinite;
}

.hx-seal span {
  display: block;
  margin-top: 1px;
  font-family: inherit;
  font-size: 7px;
  font-weight: 700;
  letter-spacing: 0.2em;
  opacity: 0.66;
}

/* ---------------------------------------------------------------- 跑马灯 */
.hx-tape {
  overflow: hidden;
  border-top: var(--bd);
  background: var(--ink);
  color: var(--paper);
}

.hx-tape__track {
  display: flex;
  width: max-content;
  animation: hx-tape 34s linear infinite;
}

.hx-tape__row {
  display: flex;
  flex: 0 0 auto;
}

.hx-tape__item {
  display: inline-flex;
  align-items: center;
  gap: 14px;
  padding: 11px 0 11px 14px;
  font-size: 11px;
  letter-spacing: 0.2em;
  white-space: nowrap;
}

.hx-tape__item i {
  color: var(--coral);
  font-size: 9px;
  font-style: normal;
}

/* ---------------------------------------------------------------- 三步 */
.hx-steps {
  padding: 78px 0 84px;
}

.hx-head {
  display: flex;
  align-items: end;
  justify-content: space-between;
  gap: 32px;
  margin-bottom: 34px;
}

.hx-head__title {
  margin: 0;
  font-family: var(--font-serif);
  font-size: clamp(28px, 4vw, 42px);
  font-weight: 500;
  letter-spacing: 0;
  line-height: 1.08;
}

.hx-head__note {
  max-width: 250px;
  margin: 0 0 4px;
  color: var(--muted);
  font-size: 12px;
  line-height: 1.7;
}

.hx-step-grid {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 18px;
  margin: 0;
  padding: 0;
  list-style: none;
  counter-reset: none;
}

.hx-step {
  position: relative;
  border: var(--bd);
  padding: 22px 22px 54px;
  background: var(--paper-raised);
  box-shadow: 5px 5px 0 rgba(54, 54, 54, 0.12);
  transition:
    transform 0.28s var(--ease-out),
    box-shadow 0.28s var(--ease-out),
    background 0.28s ease;
}

.hx-step:hover {
  transform: translate(-3px, -3px);
  box-shadow: 8px 8px 0 var(--ink);
}

.hx-step__head {
  display: flex;
  align-items: center;
  gap: 10px;
  margin-bottom: 20px;
}

.hx-step__no {
  color: transparent;
  font-family: var(--font-serif);
  font-size: 46px;
  font-weight: 600;
  line-height: 0.8;
  -webkit-text-stroke: 1.4px var(--ink);
  transition: color 0.28s ease;
}

.hx-step:hover .hx-step__no {
  color: var(--coral);
}

.hx-step__rule {
  flex: 1;
  height: 1.5px;
  background: var(--line-strong);
}

.hx-step__tag {
  color: var(--muted);
  font-size: 10px;
  letter-spacing: 0.2em;
}

.hx-step h3 {
  margin: 0 0 9px;
  font-family: var(--font-serif);
  font-size: 20px;
  font-weight: 600;
  letter-spacing: 0.01em;
}

.hx-step p {
  margin: 0;
  color: var(--muted);
  font-size: 13px;
  line-height: 1.75;
}

.hx-step__mark {
  position: absolute;
  right: 20px;
  bottom: 18px;
  display: grid;
  width: 32px;
  height: 32px;
  place-items: center;
  border: 1.5px solid var(--ink);
  color: var(--ink);
  font-size: 13px;
  transition:
    background 0.24s ease,
    color 0.24s ease,
    transform 0.24s var(--ease-spring);
}

.hx-step:hover .hx-step__mark {
  background: var(--coral);
  color: var(--paper);
  transform: translateX(3px);
}

/* ---------------------------------------------------------------- 引言 */
.hx-quote {
  border-block: var(--bd);
  padding: 68px 0;
  background: var(--paper-deep);
}

.hx-quote__inner {
  position: relative;
  padding-left: 74px;
}

.hx-quote__mark {
  position: absolute;
  top: -52px;
  left: 2px;
  color: var(--coral);
  font-family: Georgia, "Times New Roman", serif;
  font-size: 138px;
  line-height: 1;
  opacity: 0.85;
}

.hx-quote blockquote {
  max-width: 820px;
  margin: 0;
  font-family: var(--font-serif);
  font-size: clamp(21px, 2.3vw, 30px);
  font-weight: 500;
  letter-spacing: 0.01em;
  line-height: 1.52;
}

.hx-quote__by {
  margin: 18px 0 0;
  color: var(--muted);
  font-size: 11px;
  letter-spacing: 0.18em;
}

/* ---------------------------------------------------------------- 能力总览 */
.hx-caps {
  padding: 84px 0 0;
}

.hx-cap-grid {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 18px;
  margin: 0;
  padding: 0;
  list-style: none;
}

.hx-cap {
  display: flex;
  flex-direction: column;
  border: var(--bd);
  padding: 24px 22px 26px;
  background: var(--paper-raised);
  box-shadow: 5px 5px 0 rgba(54, 54, 54, 0.1);
  transition:
    transform 0.28s var(--ease-out),
    box-shadow 0.28s var(--ease-out);
}

.hx-cap:hover {
  transform: translate(-3px, -3px);
  box-shadow: 8px 8px 0 var(--ink);
}

.hx-cap__idx {
  color: var(--coral-display);
  font-size: 10px;
  font-weight: 700;
  letter-spacing: 0.2em;
}

.hx-cap h3 {
  margin: 16px 0 8px;
  font-family: var(--font-serif);
  font-size: 20px;
  font-weight: 600;
  letter-spacing: 0.01em;
}

.hx-cap p {
  margin: 0;
  color: var(--muted);
  font-size: 13px;
  line-height: 1.75;
}

/* ---------------------------------------------------------------- 规则先行 */
.hx-guard {
  margin-top: 88px;
  border-block: var(--bd);
  padding: 76px 0;
  background: var(--ink);
  color: var(--paper);
}

.hx-guard__grid {
  display: grid;
  grid-template-columns: minmax(0, 0.92fr) minmax(0, 1.08fr);
  align-items: start;
  gap: 64px;
}

.hx-guard .hx-eyebrow {
  color: var(--coral);
}

.hx-guard__lead h2 {
  margin: 0;
  color: var(--paper);
  font-family: var(--font-serif);
  font-size: clamp(26px, 3.4vw, 40px);
  font-weight: 500;
  letter-spacing: 0;
  line-height: 1.26;
}

.hx-guard__lede {
  max-width: 380px;
  margin: 20px 0 0;
  color: color-mix(in srgb, var(--paper) 60%, transparent);
  font-size: 13.5px;
  line-height: 1.85;
}

.hx-guard__link {
  display: inline-flex;
  align-items: center;
  gap: 8px;
  margin-top: 28px;
  padding-bottom: 3px;
  border-bottom: 1px solid color-mix(in srgb, var(--paper) 34%, transparent);
  color: var(--paper);
  font-size: 12px;
  letter-spacing: 0.06em;
  transition:
    gap 0.2s var(--ease-out),
    color 0.2s ease,
    border-color 0.2s ease;
}

.hx-guard__link:hover {
  gap: 13px;
  border-color: var(--coral);
  color: var(--coral);
}

.hx-guard__list {
  margin: 0;
  padding: 0;
  list-style: none;
}

.hx-guard__list li {
  display: grid;
  grid-template-columns: 40px minmax(0, 1fr);
  gap: 16px;
  padding: 22px 0;
  border-top: 1px solid color-mix(in srgb, var(--paper) 16%, transparent);
}

.hx-guard__list li:first-child {
  padding-top: 0;
  border-top: 0;
}

.hx-guard__no {
  color: var(--coral);
  font-family: var(--font-serif);
  font-size: 16px;
  letter-spacing: 0.06em;
}

.hx-guard__list h3 {
  margin: 0 0 6px;
  color: var(--paper);
  font-family: var(--font-serif);
  font-size: 18px;
  font-weight: 600;
}

.hx-guard__list p {
  margin: 0;
  color: color-mix(in srgb, var(--paper) 64%, transparent);
  font-size: 13px;
  line-height: 1.78;
}

/* ---------------------------------------------------------------- 常见问题 */
.hx-faq {
  padding: 84px 0 0;
}

.hx-faq__list {
  border-top: var(--bd);
}

.hx-faq__item {
  border-bottom: 1.5px solid var(--line-strong);
}

.hx-faq__item summary {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 24px;
  padding: 20px 2px;
  cursor: pointer;
  list-style: none;
  font-family: var(--font-serif);
  font-size: 17px;
  font-weight: 600;
  transition: color 0.2s ease;
}

.hx-faq__item summary::-webkit-details-marker {
  display: none;
}

.hx-faq__item summary:hover {
  color: var(--coral-display);
}

.hx-faq__item summary i {
  position: relative;
  flex: none;
  width: 24px;
  height: 24px;
  border: 1.5px solid var(--ink);
  border-radius: 50%;
  transition:
    background 0.28s ease,
    transform 0.28s var(--ease-out);
}

.hx-faq__item summary i::before,
.hx-faq__item summary i::after {
  position: absolute;
  top: 50%;
  left: 50%;
  width: 9px;
  height: 1.5px;
  background: var(--ink);
  content: '';
  transform: translate(-50%, -50%);
}

.hx-faq__item summary i::after {
  transform: translate(-50%, -50%) rotate(90deg);
  transition: transform 0.28s var(--ease-out);
}

.hx-faq__item[open] summary i {
  background: var(--coral);
}

.hx-faq__item[open] summary i::after {
  transform: translate(-50%, -50%) rotate(0deg);
}

.hx-faq__item p {
  max-width: 720px;
  margin: 0;
  padding: 0 0 22px;
  color: var(--muted);
  font-size: 13.5px;
  line-height: 1.85;
}

/* ---------------------------------------------------------------- 收尾 CTA */
.hx-cta {
  margin-top: 88px;
  border-top: var(--bd);
  padding: 92px 0 96px;
  background: var(--paper-deep);
}

.hx-cta__inner {
  position: relative;
  text-align: center;
}

.hx-cta__ring {
  position: absolute;
  top: -34px;
  left: 50%;
  width: 260px;
  height: 260px;
  border: 1.5px dashed color-mix(in srgb, var(--ink) 22%, transparent);
  border-radius: 50%;
  transform: translateX(-50%);
  pointer-events: none;
}

.hx-cta__title {
  max-width: 720px;
  margin: 0 auto;
  font-family: var(--font-serif);
  font-size: clamp(30px, 4.2vw, 50px);
  font-weight: 500;
  letter-spacing: 0;
  line-height: 1.18;
}

.hx-cta__title em {
  color: var(--coral-display);
  font-style: italic;
}

.hx-cta__lede {
  max-width: 520px;
  margin: 18px auto 0;
  color: var(--muted);
  font-size: 13.5px;
  line-height: 1.85;
}

.hx-cta__actions {
  justify-content: center;
  margin-top: 30px;
}

.hx-cta__note {
  margin: 22px 0 0;
  color: var(--muted);
  font-size: 11px;
  letter-spacing: 0.08em;
}

/* ---------------------------------------------------------------- 滚动点亮 */
[data-reveal] {
  opacity: 0;
  transform: translateY(16px);
  transition:
    opacity 0.7s var(--ease-out),
    transform 0.7s var(--ease-out);
  transition-delay: calc(var(--i, 0) * 90ms);
}

[data-reveal].is-in {
  opacity: 1;
  transform: none;
}

/* ---------------------------------------------------------------- 关键帧 */
@keyframes hx-rise {
  from {
    opacity: 0;
    transform: translateY(20px);
  }

  to {
    opacity: 1;
    transform: translateY(0);
  }
}

@keyframes hx-dial {
  to {
    stroke-dashoffset: 8;
  }
}

@keyframes hx-bar {
  from {
    width: 0;
  }

  to {
    width: var(--v);
  }
}

@keyframes hx-float {
  0%,
  100% {
    transform: rotate(8deg) translateY(0);
  }

  50% {
    transform: rotate(5.5deg) translateY(-6px);
  }
}

@keyframes hx-tape {
  from {
    transform: translateX(0);
  }

  to {
    transform: translateX(-50%);
  }
}

/* ---------------------------------------------------------------- 响应式 */
@media (max-width: 980px) {
  .hx-hero__grid {
    grid-template-columns: 1fr;
    gap: 40px;
    padding-bottom: 56px;
  }

  .hx-art {
    min-height: 0;
  }

  .hx-dossier {
    max-width: 520px;
    margin: 0 auto;
  }

  .hx-seal {
    left: 4px;
    bottom: -22px;
  }

  .hx-head {
    flex-direction: column;
    align-items: flex-start;
    gap: 12px;
  }

  .hx-head__note {
    max-width: 420px;
  }

  .hx-step-grid {
    grid-template-columns: 1fr;
  }

  .hx-cap-grid {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }

  .hx-guard {
    margin-top: 72px;
    padding: 64px 0;
  }

  .hx-guard__grid {
    grid-template-columns: 1fr;
    gap: 36px;
  }

  .hx-guard__lead h2 br {
    display: none;
  }

  .hx-guard__lede {
    max-width: none;
  }

  .hx-cta {
    margin-top: 72px;
    padding: 76px 0;
  }
}

@media (max-width: 560px) {
  .hx-hero {
    padding-top: 52px;
  }

  .hx-steps {
    padding: 56px 0 64px;
  }

  .hx-quote {
    padding: 52px 0;
  }

  .hx-quote__inner {
    padding-left: 44px;
  }

  .hx-quote__mark {
    font-size: 78px;
    top: -20px;
  }

  .hx-dossier {
    padding: 16px 16px 14px;
  }

  .hx-seal {
    width: 70px;
    height: 70px;
    font-size: 11.5px;
    left: -10px;
    bottom: -18px;
  }

  .hx-caps,
  .hx-faq {
    padding-top: 56px;
  }

  .hx-cap-grid {
    grid-template-columns: 1fr;
  }

  .hx-guard {
    margin-top: 60px;
    padding: 52px 0;
  }

  .hx-faq__item summary {
    font-size: 15.5px;
    padding: 17px 2px;
  }

  .hx-cta {
    margin-top: 60px;
    padding: 64px 0 68px;
  }

  .hx-cta__ring {
    top: -22px;
    width: 200px;
    height: 200px;
    opacity: 0;
  }

  .hx-cap {
    padding: 20px 18px 22px;
  }
}

/* ---------------------------------------------------------------- 降级 */
@media (prefers-reduced-motion: reduce) {
  .hx-copy > *,
  .hx-dossier,
  .hx-seal,
  .hx-tape__track,
  .hx-dial__val,
  .hx-bar i {
    animation: none !important;
  }

  .hx-bar i {
    width: var(--v);
  }

  .hx-dial__val {
    stroke-dashoffset: 8;
  }

  [data-reveal] {
    opacity: 1;
    transform: none;
    transition: none;
  }

  .hx-dossier {
    transform: rotate(-1.1deg);
  }
}
</style>
