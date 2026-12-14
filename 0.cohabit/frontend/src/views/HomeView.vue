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
</style>

