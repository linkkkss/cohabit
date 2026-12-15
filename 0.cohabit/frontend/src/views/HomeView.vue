<script setup lang="ts">
import { RouterLink } from 'vue-router'
import FoldText from '@/components/fx/FoldText.vue'
import Magnet from '@/components/fx/Magnet.vue'
import ScrollFloat from '@/components/fx/ScrollFloat.vue'
import ShinyText from '@/components/fx/ShinyText.vue'
import SpecularButton from '@/components/fx/SpecularButton.vue'
import shotMatch from '@/assets/previews/match.webp'
import shotGrid from '@/assets/previews/match-grid.webp'
import shotProfile from '@/assets/previews/profile.webp'
import shotRooms from '@/assets/previews/rooms.webp'
import shotRoomPreview from '@/assets/previews/room-preview.webp'

interface PreviewItem {
  label: string
  title: string
  body: string
  to: string
  cta: string
  image: string
  alt: string
  wide?: boolean
}

const previews: PreviewItem[] = [
  {
    label: 'Match',
    title: '今天只推一个',
    body: '按六维契合度排序，红线冲突单独标出；每周一、四更新一次，不按活跃度刷人。',
    to: '/match',
    cta: '去匹配',
    image: shotMatch,
    alt: '今日匹配页面截图',
  },
  {
    label: 'Match · Grid',
    title: '红线先标出来',
    body: '没有冲突的按契合度排；踩到红线的候选单独列出、分数封顶 59，先讲清楚再邀请。',
    to: '/match',
    cta: '看候选',
    image: shotGrid,
    alt: '匹配候选列表截图',
  },
  {
    label: 'Profile',
    title: '画像不是简历',
    body: '完成度、六维、公开内容与红线分开管理；只有你愿意公开的那一页会出现在别人面前。',
    to: '/profile',
    cta: '看画像',
    image: shotProfile,
    alt: '我的画像页面截图',
  },
  {
    label: 'Room',
    title: '寝室一目了然',
    body: '成员、容量、转让与房主动作都在同一页；满员、锁定、解散后的可用动作会跟着变。',
    to: '/rooms',
    cta: '进寝室',
    image: shotRooms,
    alt: '寝室管理页面截图',
  },
  {
    label: 'Room · Preview',
    title: '先在广场看一眼',
    body: '点开广场里的任意一间寝室，就地翻面就能看到学院、专业、房主、成员与标签；满意就申请加入，或进详情慢慢看。',
    to: '/plaza',
    cta: '去广场',
    image: shotRoomPreview,
    alt: '寝室概况预览弹窗截图',
    wide: true,
  },
]

const steps = [
  {
    number: '01',
    title: '把话说在前面',
    body: '六维画像 + 红线：作息、整洁、社交、噪声、边界、消费，先对齐再见面。',
  },
  {
    number: '02',
    title: '双向确认，不尴尬',
    body: '邀请或申请都需对方同意；联系方式只在双方确认后出现，不公开、不群发。',
  },
  {
    number: '03',
    title: '确认，再一起住',
    body: '线下聊清楚后回站二次确认，才正式建寝/入寝；任何一步都能体面退出。',
  },
]

const whyPoints = [
  {
    number: '01',
    title: '作息没说清',
    body: '几点睡、几点起、周末补不补觉。差两个小时，早上就是两种人生。',
  },
  {
    number: '02',
    title: '边界没说清',
    body: '公共区域谁收拾、访客能不能留宿、打游戏开不开麦、空调开多少度。',
  },
  {
    number: '03',
    title: '期待没说清',
    body: '把寝室当卧室还是自习室？提前说清，比住进去以后再忍更体面。',
  },
]

const features = [
  {
    number: '01',
    tag: '范围',
    title: '只匹配同院同性别',
    body: '匹配池只包含同学院、同性别的同学；跨院、跨性别直接查不到，不做信息探测。',
  },
  {
    number: '02',
    tag: '可解释',
    title: '六维画像 + 红线',
    body: '11 道硬指标、6 道软指标、9 条红线，算出作息、整洁、社交、噪声、边界、消费六个维度；红线冲突分数封顶 59，但候选不会消失，冲突原因逐条写出。',
  },
  {
    number: '03',
    tag: '双向确认',
    title: '两次点头，才成为室友',
    body: '先同意，联系方式才在双方之间解锁；线下聊过，再各自确认一次，才建寝或入寝。任何一步都能撤回，其余在途请求自动关闭。',
  },
  {
    number: '04',
    tag: '边界',
    title: '只承接关系，不分配床位',
    body: '系统只管组寝关系：2/4/6 人的寝室、成员与转让。不对接教务或宿管，也不替你决定谁睡哪张床。',
  },
  {
    number: '05',
    tag: '隐私',
    title: '隐私默认关闭',
    body: '不采集真实姓名；联系方式独立存放，列表、通知、导出与审计都不出现；举报匿名，拉黑双向生效。',
  },
  {
    number: '06',
    tag: '治理',
    title: '按学院开放的时间窗',
    body: '每个学院有自己的组寝窗口；窗口结束，寝室自动归档为只读历史。管理员只做开窗、禁用、强制解散与导出，不能代替学生确认。',
  },
]

const facts = [
  { value: '11', label: '道硬指标' },
  { value: '6', label: '道软指标' },
  { value: '9', label: '条红线' },
  { value: '6', label: '个画像维度' },
  { value: '2', label: '次确认' },
  { value: '0', label: '公开联系方式' },
]
</script>

<template>
  <div>
    <section class="hero">
      <div class="container hero-grid">
        <div>
          <p class="eyebrow">Cohabit · 校园组寝</p>
          <h1 class="display">
            <ScrollFloat text="先聊清楚，" :distance="120" :stretch="1.55" :stagger="0.045" />
            <em><ScrollFloat text="再住一起。" :distance="120" :stretch="1.55" :stagger="0.045" /></em>
          </h1>
          <p class="lede">
            室友不是随机分配。用一份认真的画像，找到作息合拍、边界清楚的人；在交换联系方式之前，先把不能妥协的事讲明白。
          </p>
          <div class="hero-actions">
            <Magnet :padding="72" :strength="2.4" :max-offset="10">
              <SpecularButton to="/onboarding" size="lg" :radius="4" :thickness="1.6">开始完善画像</SpecularButton>
            </Magnet>
            <RouterLink class="btn btn-ghost" to="/plaza">先看看广场</RouterLink>
            <RouterLink class="hero-intro-link" to="/intro">看开场动画 →</RouterLink>
          </div>
          <p class="fine">仅限同学院、同性别；不采集真实姓名；联系方式在双方同意后可见。</p>
        </div>

        <div class="hero-art" aria-hidden="true">
          <div class="portrait-card">
            <div class="portrait-top">
              <span class="avatar">林</span>
              <div>
                <div class="portrait-name">早睡 · 安静</div>
                <div class="portrait-meta">计算机学院 · 4 人寝</div>
              </div>
            </div>
            <div class="portrait-lines">
              <span class="portrait-line"></span>
              <span class="portrait-line short"></span>
              <span class="portrait-line"></span>
            </div>
          </div>
          <div class="portrait-card">
            <div class="portrait-top">
              <span class="avatar">周</span>
              <div>
                <div class="portrait-name">整洁 · 有边界</div>
                <div class="portrait-meta">外国语学院 · 6 人寝</div>
              </div>
            </div>
            <div class="portrait-lines">
              <span class="portrait-line"></span>
              <span class="portrait-line"></span>
              <span class="portrait-line short"></span>
            </div>
          </div>
          <div class="portrait-card">
            <div class="portrait-top">
              <span class="avatar">陈</span>
              <div>
                <div class="portrait-name">周末一起做饭</div>
                <div class="portrait-meta">计算机学院 · 2 人寝</div>
              </div>
            </div>
            <div class="portrait-lines">
              <span class="portrait-line short"></span>
              <span class="portrait-line"></span>
            </div>
          </div>
          <div class="hero-stamp">less<br />small talk</div>
        </div>
      </div>
    </section>

    <section class="section container why-section">
      <div class="why-grid">
        <div class="why-copy">
          <p class="eyebrow">Why Cohabit</p>
          <h2 class="why-title">
            随机分配，<br />
            <em>是四年矛盾的起点。</em>
          </h2>
          <p class="why-lede">
            同学院随机分到的室友，矛盾很少是因为“人不好”。更多时候，是作息差了两个小时、公共区域没人收拾、访客边界事先没问过——这些事，本该在搬进去之前就聊清楚。
          </p>
          <p class="why-lede">
            Cohabit 把这段对话提前：先各自写下自己的习惯和底线，再让画像替你们开口。
          </p>
          <p class="why-foot">不做随机分配 · 不做看照片滑卡 · 不公开联系方式</p>
        </div>
        <ol class="why-list">
          <li v-for="w in whyPoints" :key="w.number" class="why-item">
            <span class="why-no">{{ w.number }}</span>
            <div>
              <h3>{{ w.title }}</h3>
              <p>{{ w.body }}</p>
            </div>
          </li>
        </ol>
      </div>
    </section>

    <section class="section container">
      <div class="section-head">
        <div>
          <p class="eyebrow">How it works</p>
          <h2>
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
        <p class="fine" style="max-width: 260px">每一步都可以退出；不制造“必须成”的压力。</p>
      </div>
      <div class="step-grid">
        <article v-for="step in steps" :key="step.number" class="step-card">
          <div class="step-number">{{ step.number }}</div>
          <h3>{{ step.title }}</h3>
          <p>{{ step.body }}</p>
        </article>
      </div>
    </section>

    <section class="section container feature-section">
      <div class="section-head">
        <div>
          <p class="eyebrow">Traits</p>
          <h2>六个特点</h2>
        </div>
        <p class="fine" style="max-width: 300px">
          每一条都落在代码里：不是口号，是权限、状态机和字段约束。
        </p>
      </div>
      <div class="feature-grid">
        <article v-for="f in features" :key="f.number" class="feature-card">
          <div class="feature-top">
            <span class="feature-no">{{ f.number }}</span>
            <span class="feature-tag">{{ f.tag }}</span>
          </div>
          <h3>{{ f.title }}</h3>
          <p>{{ f.body }}</p>
        </article>
      </div>
      <div class="facts" aria-label="关键设计数字">
        <div v-for="fact in facts" :key="fact.label" class="fact">
          <strong>{{ fact.value }}</strong>
          <span>{{ fact.label }}</span>
        </div>
      </div>
    </section>

    <section class="section container preview-section">
      <div class="section-head">
        <div>
          <p class="eyebrow">Preview</p>
          <h2>先看一眼，再决定要不要开始</h2>
        </div>
        <p class="fine" style="max-width: 280px">
          真实页面截图：匹配、候选、画像、寝室与广场预览。每个入口都可以先看，再决定。
        </p>
      </div>
      <div class="preview-grid">
        <article v-for="p in previews" :key="p.label" class="preview-card" :class="{ 'preview-card--wide': p.wide }">
          <div class="preview-frame">
            <div class="preview-bar">
              <i></i><i></i><i></i>
              <em>{{ p.label }}</em>
            </div>
            <img :src="p.image" :alt="p.alt" width="1200" height="700" loading="lazy" />
          </div>
          <div class="preview-copy">
            <h3>{{ p.title }}</h3>
            <p>{{ p.body }}</p>
            <RouterLink class="preview-link" :to="p.to">{{ p.cta }} →</RouterLink>
          </div>
        </article>
      </div>
    </section>

    <section class="section-tight container">
      <blockquote class="quote">
        <ShinyText
          text="“先把不能接受的说出来，比住进去以后互相忍着更体面。”"
          :speed="5.2"
          :angle="104"
          :shine-width="26"
          shine-color="var(--coral-dark)"
          :delay="0.4"
        />
      </blockquote>
    </section>
  </div>
</template>

<style scoped>
.preview-grid {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 22px;
  margin-top: 31px;
}


.preview-card {
  display: flex;
  flex-direction: column;
  border: 2px solid var(--ink);
  background: var(--paper-raised);
  box-shadow: 6px 6px 0 rgba(54, 54, 54, 0.16);
  transition:
    transform 0.18s ease,
    box-shadow 0.18s ease;
}

.preview-card:hover {
  transform: translate(-2px, -2px);
  box-shadow: 8px 8px 0 rgba(54, 54, 54, 0.2);
}

.preview-frame {
  border-bottom: 2px solid var(--ink);
  background: var(--paper-deep);
  overflow: hidden;
}

.preview-bar {
  display: flex;
  align-items: center;
  gap: 6px;
  padding: 9px 12px;
  border-bottom: 1.5px solid var(--line);
}

.preview-bar i {
  width: 7px;
  height: 7px;
  border: 1.5px solid var(--ink);
  border-radius: 999px;
}

.preview-bar i:nth-child(1) {
  background: var(--coral);
}

.preview-bar i:nth-child(3) {
  background: var(--amber);
}

.preview-bar em {
  margin-left: auto;
  font-style: normal;
  font-size: 10px;
  letter-spacing: 0.18em;
  text-transform: uppercase;
  color: var(--muted);
}

.preview-frame img {
  display: block;
  width: 100%;
  height: auto;
}

.preview-copy {
  display: flex;
  flex: 1;
  flex-direction: column;
  gap: 6px;
  padding: 16px 18px 18px;
}

.preview-copy h3 {
  margin: 0;
  font-size: 18px;
}

.preview-copy p {
  margin: 0;
  color: var(--muted);
  font-size: 13.5px;
  line-height: 1.65;
}

.preview-link {
  width: fit-content;
  margin-top: auto;
  padding-top: 10px;
  border-bottom: 1px solid transparent;
  color: var(--coral-dark);
  font-size: 12px;
  letter-spacing: 0.14em;
  text-decoration: none;
  text-transform: uppercase;
}

.preview-link:hover {
  border-color: var(--coral-dark);
}

/* 第 5 张：广场寝室概况预览，横跨两列，图在左、文案在右 */
.preview-card--wide {
  grid-column: 1 / -1;
  flex-direction: row;
  align-items: stretch;
}

.preview-card--wide .preview-frame {
  flex: 0 0 62%;
  border-bottom: 0;
  border-right: 2px solid var(--ink);
}

.preview-card--wide .preview-copy {
  flex: 1;
  justify-content: center;
  padding: 24px 26px 26px;
}

.preview-card--wide .preview-copy h3 {
  font-size: 22px;
}

.preview-card--wide .preview-copy p {
  font-size: 14.5px;
}

@media (max-width: 760px) {
  .preview-grid {
    grid-template-columns: 1fr;
  }

  .preview-card--wide {
    flex-direction: column;
  }

  .preview-card--wide .preview-frame {
    flex: none;
    border-right: 0;
    border-bottom: 2px solid var(--ink);
  }

  .preview-card--wide .preview-copy {
    padding: 16px 18px 18px;
  }

  .preview-card--wide .preview-copy h3 {
    font-size: 17px;
  }

  .preview-card--wide .preview-copy p {
    font-size: 13.5px;
  }
}

@media (max-width: 620px) {
  .preview-copy h3 {
    font-size: 17px;
  }
}

.why-grid {
  display: grid;
  grid-template-columns: 1.05fr 0.95fr;
  gap: 56px;
  align-items: start;
}

.why-title {
  margin: 0 0 20px;
  font-family: var(--font-serif);
  font-size: clamp(30px, 4.2vw, 48px);
  font-weight: 500;
  letter-spacing: 0;
  line-height: 1.12;
}

.why-title em {
  color: var(--coral-display);
  font-style: italic;
}

.why-lede {
  max-width: 480px;
  margin: 0 0 14px;
  color: var(--muted);
  font-size: 14.5px;
  line-height: 1.8;
}

.why-foot {
  margin: 22px 0 0;
  padding-left: 12px;
  border-left: 2px solid var(--coral);
  color: var(--coral-dark);
  font-size: 12px;
  letter-spacing: 0.04em;
}

.why-list {
  margin: 8px 0 0;
  padding: 0;
  list-style: none;
  border-top: 2px solid var(--ink);
}

.why-item {
  display: flex;
  gap: 18px;
  padding: 20px 2px;
  border-bottom: 1px solid var(--line);
}

.why-no {
  min-width: 34px;
  color: var(--coral-dark);
  font-family: var(--font-serif);
  font-size: 24px;
  line-height: 1.1;
}

.why-item h3 {
  margin: 0 0 6px;
  font-size: 16px;
}

.why-item p {
  margin: 0;
  color: var(--muted);
  font-size: 13.5px;
  line-height: 1.7;
}

.feature-grid {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 18px;
  margin-top: 8px;
}

.feature-card {
  border: 2px solid var(--ink);
  padding: 18px 18px 20px;
  background: var(--paper-raised);
  box-shadow: 5px 5px 0 rgba(54, 54, 54, 0.14);
  transition:
    transform 0.18s ease,
    box-shadow 0.18s ease;
}

.feature-card:hover {
  transform: translate(-2px, -2px);
  box-shadow: 7px 7px 0 rgba(54, 54, 54, 0.18);
}

.feature-top {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
  margin-bottom: 14px;
}

.feature-no {
  color: var(--coral-dark);
  font-family: var(--font-serif);
  font-size: 30px;
  line-height: 1;
}

.feature-tag {
  border: 1.5px solid var(--ink);
  padding: 3px 8px;
  background: var(--paper-deep);
  color: var(--ink-soft);
  font-size: 10.5px;
  font-weight: 700;
  letter-spacing: 0.12em;
}

.feature-card h3 {
  margin: 0 0 8px;
  font-size: 16.5px;
  line-height: 1.4;
}

.feature-card p {
  margin: 0;
  color: var(--muted);
  font-size: 13px;
  line-height: 1.7;
}

.facts {
  display: grid;
  grid-template-columns: repeat(6, minmax(0, 1fr));
  margin-top: 30px;
  border-top: 2px solid var(--ink);
  border-bottom: 2px solid var(--ink);
}

.fact {
  display: flex;
  flex-direction: column;
  gap: 6px;
  padding: 16px 8px;
  border-left: 1px solid var(--line);
  text-align: center;
}

.fact:first-child {
  border-left: 0;
}

.fact strong {
  color: var(--ink);
  font-family: var(--font-serif);
  font-size: 30px;
  font-weight: 500;
  line-height: 1;
}

.fact span {
  color: var(--muted);
  font-size: 11px;
  letter-spacing: 0.06em;
}

@media (max-width: 920px) {
  .why-grid {
    grid-template-columns: 1fr;
    gap: 32px;
  }

  .feature-grid {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }
}

@media (max-width: 640px) {
  .feature-grid {
    grid-template-columns: 1fr;
  }

  .facts {
    grid-template-columns: repeat(3, minmax(0, 1fr));
  }

  .fact:nth-child(4) {
    border-left: 0;
  }

  .fact:nth-child(n + 4) {
    border-top: 1px solid var(--line);
  }

  .why-title {
    font-size: 28px;
  }

  .why-item {
    padding: 16px 2px;
  }
}
</style>
