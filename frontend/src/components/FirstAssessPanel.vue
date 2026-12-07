<template>
  <section class="fa-panel" data-testid="first-assess-panel" :data-mode="mode">
    <header class="fa-head">
      <div>
        <h3>{{ mode === 'register' ? '古树首测核查回执 · 交班接续' : '首测评估回执' }}</h3>
        <p class="fa-hint">
          古树登记「确认建档」生成 GROW-AUTO 首测记录；巡护员发起评估后，
          生长监测与古树登记两个入口共用同一份回执。数值必须来自本树已登记的现场测量。
        </p>
      </div>
      <button class="btn" type="button" data-testid="first-assess-refresh" :disabled="loading" @click="refresh">
        {{ loading ? '读取中…' : '刷新回执' }}
      </button>
    </header>

    <p v-if="loadError" class="error-text" role="alert" data-testid="first-assess-load-error">{{ loadError }}</p>
    <p v-if="panelNotice" class="fa-notice" role="status" data-testid="first-assess-notice">{{ panelNotice }}</p>

    <div v-if="treeFilter" class="fa-filter-bar">
      <span>当前筛选古树：<strong>{{ treeFilter }}</strong></span>
      <button class="link" type="button" data-testid="first-assess-clear-filter" @click="treeFilter = ''">清除筛选</button>
    </div>

    <div v-if="!apps.length && !loading" class="fa-empty" data-testid="first-assess-empty">
      暂无首测评估回执。请先在「古树登记」对新发现古树执行「确认建档」，再到「生长监测」
      对 GROW-AUTO 自动记录点击「提交评估」发起首测。
    </div>

    <div v-if="visibleApps.length" class="fa-cards">
      <article
        v-for="app in visibleApps"
        :key="app.receipt_no"
        class="fa-card"
        :data-testid="`first-receipt-card-${app.receipt_no}`"
        :data-state="app.state"
      >
        <div class="fa-card-top">
          <span class="fa-no" data-testid="first-receipt-no">{{ app.receipt_no }}</span>
          <span class="fa-badge" :class="badgeClass(app.state)" :data-testid="`first-state-${app.receipt_no}`">
            {{ app.state }}
          </span>
        </div>
        <dl class="fa-meta">
          <div><dt>古树编号</dt><dd>{{ app.tree_code }}</dd></div>
          <div><dt>首测记录</dt><dd>{{ app.anchor_no }}（#{{ app.anchor_id }}）</dd></div>
          <div><dt>发起办理人</dt><dd>{{ app.requester }}（{{ app.requester_role }}）</dd></div>
          <div>
            <dt>实测依据</dt>
            <dd :data-testid="`first-evidence-text-${app.receipt_no}`">
              <template v-if="app.evidence">
                {{ app.evidence.field }} {{ app.evidence.raw_value }}
                <span class="fa-muted">（{{ app.evidence.record_no }}<template v-if="app.evidence.measurer"> · {{ app.evidence.measurer }}</template>）</span>
              </template>
              <span v-else class="fa-warn">尚未交回同树实测，不能出具已评估结论</span>
            </dd>
          </div>
          <div>
            <dt>核查判定</dt>
            <dd>
              <span :class="app.state === '已生效' ? 'fa-verdict-done' : 'fa-verdict-continue'"
                    :data-testid="`first-verdict-${app.receipt_no}`">
                {{ app.state === '已生效' ? '已办结' : '待接班继续' }}
              </span>
            </dd>
          </div>
          <div class="fa-meta-wide">
            <dt>还可由谁完成</dt>
            <dd class="fa-muted" :data-testid="`first-completable-${app.receipt_no}`">{{ completableBy(app) }}</dd>
          </div>
        </dl>
        <div class="fa-card-actions">
          <button class="btn" type="button" :data-testid="`first-view-${app.receipt_no}`" @click="openReceipt(app.receipt_no)">
            查看回执与实测依据
          </button>
          <button class="btn primary" type="button" :data-testid="`first-evidence-for-${app.receipt_no}`" @click="openEvidence(app)">
            交回当天实测
          </button>
          <button
            v-if="app.state === '已受理'"
            class="btn primary"
            type="button"
            :data-testid="`first-confirm-${app.receipt_no}`"
            :disabled="busyReceipt === app.receipt_no"
            @click="confirmApp(app)"
          >
            {{ busyReceipt === app.receipt_no ? '确认中…' : '确认首测结论' }}
          </button>
          <button
            v-if="app.state !== '已生效'"
            class="btn"
            type="button"
            :data-testid="`first-handover-${app.receipt_no}`"
            @click="openHandover(app)"
          >
            接班延续
          </button>
        </div>
      </article>
    </div>

    <!-- 回执详情：两个入口对得上的核心证据视图 -->
    <div v-if="selected" class="modal-backdrop" data-testid="first-receipt-modal" @click.self="closeDetail">
      <div class="modal fa-modal" role="dialog" aria-label="首测评估回执详情">
        <div class="fa-modal-head">
          <h3>首测评估回执 {{ selected.receipt_no }}</h3>
          <button class="link fa-close" type="button" data-testid="first-receipt-close" @click="closeDetail">关闭 ✕</button>
        </div>

        <div class="fa-state-row">
          <span class="fa-badge" :class="badgeClass(selected.state)" data-testid="first-detail-state">{{ selected.state }}</span>
          <span :class="selected.state === '已生效' ? 'fa-verdict-done' : 'fa-verdict-continue'" data-testid="first-detail-verdict">
            核查{{ selected.state === '已生效' ? '已办结' : '待接班巡护员继续' }}
          </span>
        </div>

        <dl class="fa-detail-grid">
          <div><dt>古树编号</dt><dd>{{ selected.tree_code }}</dd></div>
          <div><dt>首测自动记录</dt><dd>{{ selected.anchor_no }}（生长监测 #{{ selected.anchor_id }}）</dd></div>
          <div><dt>发起办理人</dt><dd>{{ selected.requester }}（{{ selected.requester_role }}）</dd></div>
          <div><dt>发起时间</dt><dd>{{ selected.created_at.replace('T', ' ') }}</dd></div>
          <div v-if="selected.handover"><dt>交班接续</dt>
            <dd>{{ selected.handover.from }} → {{ selected.handover.to }}（{{ selected.handover.role }}）{{ selected.handover.note ? `：${selected.handover.note}` : '' }}</dd>
          </div>
        </dl>

        <section class="fa-evidence-block" data-testid="first-evidence-detail">
          <h4>实测依据（只能来自本树已登记现场测量）</h4>
          <div v-if="selected.evidence" class="fa-evidence-card" :data-testid="`first-evidence-card-${selected.receipt_no}`">
            <table class="fa-evidence-table">
              <tbody>
                <tr><th>来源模块</th><td>{{ sourceLabel(selected.evidence.source_module) }}</td>
                    <th>登记记录</th><td>{{ selected.evidence.record_no }}（#{{ selected.evidence.entry_id }}）</td></tr>
                <tr><th>测量字段</th><td>{{ selected.evidence.field }}</td>
                    <th>实测数值</th><td><strong data-testid="first-evidence-value-detail">{{ selected.evidence.raw_value }}</strong>（解析 {{ selected.evidence.numeric_value }} {{ selected.evidence.unit || 'cm' }}）</td></tr>
                <tr><th>测量人</th><td>{{ selected.evidence.measurer || '—' }}</td>
                    <th>测量日期</th><td>{{ selected.evidence.measure_date || '—' }}</td></tr>
                <tr><th>入库/受理时间</th><td colspan="3">{{ (selected.evidence.received_at || '').replace('T', ' ') }}（{{ selected.evidence.channel || '实测回执' }}）</td></tr>
              </tbody>
            </table>
            <p v-if="selected.conclusion" class="fa-locked-note" data-testid="first-evidence-locked">
              🔒 该观测是生效结论唯一关联的真实测量，后到数据不能替换。
            </p>
          </div>
          <p v-else class="fa-warn fa-missing" data-testid="first-evidence-missing">
            读不到任何实测依据：原申请仍处于「等待实测」，此时不能出具「已评估」结论。
            请同岗补测人员点击「交回当天实测」登记本树当天数据（占位值与邻树记录均会被拒绝）。
          </p>
        </section>

        <section v-if="selected.conclusion" class="fa-conclusion" data-testid="first-conclusion">
          <h4>首测评估结论（已生效）</h4>
          <p>{{ selected.conclusion.summary }}</p>
          <p class="fa-muted">确认人：{{ selected.conclusion.confirmed_by }} ｜ 确认时间：{{ selected.conclusion.confirmed_at.replace('T', ' ') }}</p>
        </section>

        <section v-if="selected.late_receipts.length || selected.additional_evidence.length" class="fa-history">
          <h4>其他到数（留存备查，不参与结论绑定）</h4>
          <ul>
            <li v-for="ev in [...selected.late_receipts, ...selected.additional_evidence]" :key="`${ev.source_module}-${ev.entry_id}`">
              {{ sourceLabel(ev.source_module) }} {{ ev.record_no }}：{{ ev.field }} {{ ev.raw_value }}
              （{{ ev.measurer || '—' }}，{{ ev.measure_date || '—' }}）<span class="fa-tag">未替换结论依据</span>
            </li>
          </ul>
        </section>

        <section class="fa-timeline">
          <h4>回执流转记录</h4>
          <ol>
            <li v-for="(msg, idx) in selected.messages" :key="idx" :data-testid="`first-message-${idx}`">
              <time>{{ msg.at.replace('T', ' ') }}</time>
              <span>{{ msg.text }}</span>
            </li>
          </ol>
        </section>

        <div class="fa-modal-actions">
          <button class="btn" type="button" :data-testid="`first-detail-evidence-${selected.receipt_no}`" @click="openEvidence(selected)">
            交回/补交实测
          </button>
          <button
            v-if="selected.state === '已受理'"
            class="btn primary"
            type="button"
            :data-testid="`first-detail-confirm-${selected.receipt_no}`"
            :disabled="busyReceipt === selected.receipt_no"
            @click="confirmApp(selected)"
          >
            {{ busyReceipt === selected.receipt_no ? '确认中…' : '确认首测结论并办结' }}
          </button>
          <button
            v-if="selected.state !== '已生效'"
            class="btn"
            type="button"
            :data-testid="`first-detail-handover-${selected.receipt_no}`"
            @click="openHandover(selected)"
          >
            接班巡护员延续
          </button>
          <button class="btn" type="button" data-testid="first-receipt-close-bottom" @click="closeDetail">关闭</button>
        </div>
        <p v-if="actionError" class="error-text" role="alert">{{ actionError }}</p>
      </div>
    </div>

    <!-- 补测交回表单 -->
    <div v-if="evidenceForm" class="modal-backdrop" data-testid="first-evidence-modal" @click.self="closeEvidence">
      <form class="modal fa-modal" @submit.prevent="submitEvidence">
        <h3>交回 {{ evidenceForm.tree_code }} 当天实测</h3>
        <p class="fa-hint">
          数值必须来自<strong>本树</strong>现场测量，支持「17cm」「17 厘米」「17」等写法；
          「待首次监测/待排期」等占位内容不是数字，邻树记录不能借用。
        </p>
        <label class="create-field">
          <span>测量项目 / 来源模块</span>
          <select v-model="evidenceForm.source_module" data-testid="first-evidence-source">
            <option value="growth_monitor">新梢长度（生长监测）</option>
            <option value="trunk_measure">胸径CM（树干测量）</option>
          </select>
        </label>
        <label class="create-field">
          <span>实测数值（厘米）</span>
          <input v-model="evidenceForm.value" data-testid="first-evidence-value" placeholder="如 17cm 或 17" required />
        </label>
        <label class="create-field">
          <span>实测人（同岗补测人员）</span>
          <input v-model="evidenceForm.measurer" data-testid="first-evidence-measurer" placeholder="如 周补测" />
        </label>
        <label class="create-field">
          <span>实测日期</span>
          <input v-model="evidenceForm.measure_date" type="date" data-testid="first-evidence-date" />
        </label>
        <label class="create-field">
          <span>备注</span>
          <input v-model="evidenceForm.remark" data-testid="first-evidence-remark" placeholder="如 浏览器中断后补送" />
        </label>
        <p v-if="evidenceError" class="error-text" role="alert" data-testid="first-evidence-error">{{ evidenceError }}</p>
        <div class="page-actions">
          <button class="btn" type="button" @click="closeEvidence">取消</button>
          <button class="btn primary" type="submit" data-testid="first-evidence-submit" :disabled="submitting">
            {{ submitting ? '提交中…' : '交回实测回执' }}
          </button>
        </div>
      </form>
    </div>

    <!-- 交班延续表单 -->
    <div v-if="handoverForm" class="modal-backdrop" data-testid="first-handover-modal" @click.self="handoverForm = null">
      <form class="modal fa-modal" @submit.prevent="submitHandover">
        <h3>接班巡护员延续原回执</h3>
        <p class="fa-hint">
          原回执 <strong>{{ handoverForm.receipt_no }}</strong> 保持有效，接班人直接延续同一申请，
          不会发起第二次评估。
        </p>
        <label class="create-field">
          <span>接班人姓名</span>
          <input v-model="handoverForm.to_name" data-testid="first-handover-name" placeholder="如 李接班" required />
        </label>
        <label class="create-field">
          <span>交班说明</span>
          <input v-model="handoverForm.note" data-testid="first-handover-note" placeholder="如 实测未回，麻烦跟进" />
        </label>
        <p v-if="handoverError" class="error-text" role="alert" data-testid="first-handover-error">{{ handoverError }}</p>
        <div class="page-actions">
          <button class="btn" type="button" @click="handoverForm = null">取消</button>
          <button class="btn primary" type="submit" data-testid="first-handover-submit" :disabled="handingOver">
            {{ handingOver ? '记录中…' : '确认接班延续' }}
          </button>
        </div>
      </form>
    </div>
  </section>
</template>

<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'

import {
  confirmFirstAssess,
  getFirstAssessApplication,
  getTreeFirstHandover,
  handoverFirstAssess,
  initiateFirstAssess,
  listFirstAssessApplications,
  submitFirstEvidence,
} from '@/api/backend-service'
import type {
  EntryRow,
  FirstAssessApplication,
} from '@/data/types'

const props = defineProps<{ mode: 'growth' | 'register' }>()
const emit = defineEmits<{ changed: [] }>()

const apps = ref<FirstAssessApplication[]>([])
const loading = ref(false)
const loadError = ref('')
const panelNotice = ref('')
const treeFilter = ref('')

const selected = ref<FirstAssessApplication | null>(null)
const actionError = ref('')
const busyReceipt = ref('')

const evidenceForm = ref<{
  receipt_no: string
  tree_code: string
  source_module: 'growth_monitor' | 'trunk_measure'
  value: string
  measurer: string
  measure_date: string
  remark: string
} | null>(null)
const evidenceError = ref('')
const submitting = ref(false)

const handoverForm = ref<{ receipt_no: string; to_name: string; note: string } | null>(null)
const handoverError = ref('')
const handingOver = ref(false)

const visibleApps = computed(() =>
  treeFilter.value ? apps.value.filter((app) => app.tree_code === treeFilter.value) : apps.value,
)

function todayInput(): string {
  const d = new Date()
  const m = String(d.getMonth() + 1).padStart(2, '0')
  const day = String(d.getDate()).padStart(2, '0')
  return `${d.getFullYear()}-${m}-${day}`
}

function badgeClass(state: string): string {
  if (state === '已生效') return 'fa-badge-done'
  if (state === '已受理') return 'fa-badge-accept'
  return 'fa-badge-wait'
}

function sourceLabel(module: string): string {
  return module === 'trunk_measure' ? '树干测量' : '生长监测'
}

function completableBy(app: FirstAssessApplication): string {
  if (app.state === '等待实测') {
    return '同岗补测人员可代交本树当天实测；受理后由原发起巡护员或接班巡护员确认结论'
  }
  if (app.state === '已受理') {
    return '实测已受理，原发起巡护员或接班巡护员可直接确认首测结论'
  }
  return '结论已生效并锁定唯一实测，无需任何人再次确认'
}

async function refresh(): Promise<void> {
  loading.value = true
  loadError.value = ''
  try {
    const res = await listFirstAssessApplications()
    apps.value = res.items
    if (selected.value) {
      const fresh = apps.value.find((a) => a.receipt_no === selected.value?.receipt_no)
      if (fresh) selected.value = fresh
    }
  } catch (error) {
    loadError.value = error instanceof Error ? error.message : '回执读取失败'
  } finally {
    loading.value = false
  }
}

async function openReceipt(receiptNo: string): Promise<void> {
  actionError.value = ''
  const known = apps.value.find((a) => a.receipt_no === receiptNo)
  if (known) {
    selected.value = known
    return
  }
  try {
    selected.value = await getFirstAssessApplication(receiptNo)
  } catch (error) {
    panelNotice.value = error instanceof Error ? error.message : '回执详情读取失败'
  }
}

function closeDetail(): void {
  selected.value = null
  actionError.value = ''
}

function openEvidence(app: FirstAssessApplication): void {
  evidenceError.value = ''
  evidenceForm.value = {
    receipt_no: app.receipt_no,
    tree_code: app.tree_code,
    source_module: app.evidence?.source_module === 'trunk_measure' ? 'trunk_measure' : 'growth_monitor',
    value: '',
    measurer: '',
    measure_date: todayInput(),
    remark: '',
  }
}

async function openEvidenceForAnchor(row: EntryRow): Promise<void> {
  let receiptNo = row.first_assess?.receipt_no ?? ''
  let treeCode = String(row['古树编号'] ?? '')
  if (!receiptNo) {
    try {
      const res = await initiateFirstAssess({ growth_id: Number(row.id) })
      if (!res.ok || !res.application) {
        panelNotice.value = res.message || '无法发起首测评估'
        return
      }
      receiptNo = res.application.receipt_no
      treeCode = res.application.tree_code
      await refresh()
      emit('changed')
    } catch (error) {
      panelNotice.value = error instanceof Error ? error.message : '发起评估失败'
      return
    }
  }
  evidenceError.value = ''
  evidenceForm.value = {
    receipt_no: receiptNo,
    tree_code: treeCode,
    source_module: 'growth_monitor',
    value: '',
    measurer: '',
    measure_date: todayInput(),
    remark: '',
  }
}

async function openTreeReceipt(treeCode: string): Promise<void> {
  treeFilter.value = treeCode
  panelNotice.value = ''
  try {
    const view = await getTreeFirstHandover(treeCode)
    await refresh()
    if (view.latest) {
      selected.value = view.latest
    } else {
      panelNotice.value = `古树 ${treeCode} 尚未发起首测评估：请先确认建档并在生长监测页对 GROW-AUTO 记录提交评估`
    }
  } catch {
    panelNotice.value = `未找到古树 ${treeCode} 的登记或首测申请`
  }
}

function closeEvidence(): void {
  evidenceForm.value = null
  evidenceError.value = ''
}

async function submitEvidence(): Promise<void> {
  const form = evidenceForm.value
  if (!form) return
  if (!form.value.trim()) {
    evidenceError.value = '请填写实测数值（如 17cm）'
    return
  }
  submitting.value = true
  evidenceError.value = ''
  try {
    const res = await submitFirstEvidence(form.receipt_no, {
      source_module: form.source_module,
      value: form.value.trim(),
      measurer: form.measurer.trim(),
      measure_date: form.measure_date,
      remark: form.remark.trim(),
    })
    if (!res.ok || !res.application) {
      evidenceError.value = res.message || '实测回执交回失败'
      return
    }
    evidenceForm.value = null
    await refresh()
    selected.value = res.application
    panelNotice.value = res.message
    emit('changed')
  } catch (error) {
    evidenceError.value = error instanceof Error ? error.message : '实测回执交回失败'
  } finally {
    submitting.value = false
  }
}

function openHandover(app: FirstAssessApplication): void {
  handoverError.value = ''
  handoverForm.value = { receipt_no: app.receipt_no, to_name: '', note: '' }
}

async function submitHandover(): Promise<void> {
  const form = handoverForm.value
  if (!form) return
  if (!form.to_name.trim()) {
    handoverError.value = '请填写接班人姓名'
    return
  }
  handingOver.value = true
  handoverError.value = ''
  try {
    const res = await handoverFirstAssess(form.receipt_no, {
      to_name: form.to_name.trim(),
      note: form.note.trim(),
    })
    if (!res.ok || !res.application) {
      handoverError.value = res.message || '接班延续登记失败'
      return
    }
    handoverForm.value = null
    await refresh()
    selected.value = res.application
    panelNotice.value = res.message
    emit('changed')
  } catch (error) {
    handoverError.value = error instanceof Error ? error.message : '接班延续登记失败'
  } finally {
    handingOver.value = false
  }
}

async function confirmApp(app: FirstAssessApplication): Promise<void> {
  busyReceipt.value = app.receipt_no
  actionError.value = ''
  try {
    const res = await confirmFirstAssess(app.receipt_no, { actor: app.requester })
    if (!res.ok || !res.application) {
      actionError.value = res.message || '结论确认失败'
      return
    }
    await refresh()
    selected.value = res.application
    panelNotice.value = res.message
    emit('changed')
  } catch (error) {
    actionError.value = error instanceof Error ? error.message : '结论确认失败'
  } finally {
    busyReceipt.value = ''
  }
}

// 供 WorkbenchView 行内按钮调用
defineExpose({ refresh, openReceipt, openEvidenceForAnchor, openTreeReceipt })

onMounted(refresh)
// 切换模式（路由复用同一组件实例的场景不存在，但保留 prop 响应）时无需重载。
void props
</script>

<style scoped>
.fa-panel {
  background: #fff;
  border: 1px solid var(--border);
  border-radius: 10px;
  padding: 14px 16px;
  margin: 12px 0 16px;
}
.fa-head { display: flex; justify-content: space-between; align-items: flex-start; gap: 12px; }
.fa-head h3 { margin: 0 0 4px; font-size: 15px; }
.fa-hint { margin: 0; color: var(--muted); font-size: 12px; line-height: 1.6; max-width: 760px; }
.fa-notice {
  margin: 10px 0 0; padding: 8px 12px; border-radius: 6px;
  background: #e8f1ff; border: 1px solid #b6d0ff; color: #15499e; font-size: 13px;
}
.fa-filter-bar { display: flex; gap: 10px; align-items: center; margin-top: 10px; font-size: 13px; }
.fa-empty { margin-top: 12px; padding: 18px; border: 1px dashed var(--border); border-radius: 8px; color: var(--muted); font-size: 13px; line-height: 1.7; background: #fafbfc; }
.fa-cards { display: grid; grid-template-columns: repeat(auto-fill, minmax(380px, 1fr)); gap: 12px; margin-top: 12px; }
.fa-card { border: 1px solid var(--border); border-radius: 10px; padding: 12px 14px; background: #fcfdff; display: flex; flex-direction: column; gap: 8px; }
.fa-card[data-state='已生效'] { border-color: #9bd3ae; background: #f6fdf8; }
.fa-card[data-state='等待实测'] { border-color: #e6cf9a; background: #fffdf6; }
.fa-card[data-state='已受理'] { border-color: #9cc2f5; background: #f7faff; }
.fa-card-top { display: flex; justify-content: space-between; align-items: center; gap: 8px; }
.fa-no { font-family: ui-monospace, SFMono-Regular, Menlo, monospace; font-size: 13px; font-weight: 700; color: #1e3a8a; }
.fa-badge { display: inline-block; padding: 2px 10px; border-radius: 999px; font-size: 12px; font-weight: 600; white-space: nowrap; }
.fa-badge-wait { background: #fef3c7; color: #92400e; }
.fa-badge-accept { background: #dbeafe; color: #1d4ed8; }
.fa-badge-done { background: #dcfce7; color: #166534; }
.fa-meta { margin: 0; display: grid; grid-template-columns: 1fr 1fr; gap: 6px 14px; }
.fa-meta > div { min-width: 0; }
.fa-meta-wide { grid-column: 1 / -1; }
.fa-meta dt { font-size: 11px; color: var(--muted); }
.fa-meta dd { margin: 2px 0 0; font-size: 13px; line-height: 1.5; word-break: break-word; }
.fa-muted { color: var(--muted); font-size: 12px; }
.fa-warn { color: #b45309; font-size: 12.5px; }
.fa-verdict-done { color: #166534; font-weight: 700; font-size: 13px; }
.fa-verdict-continue { color: #b45309; font-weight: 700; font-size: 13px; }
.fa-card-actions { display: flex; flex-wrap: wrap; gap: 6px; margin-top: 2px; }
.fa-card-actions .btn { padding: 5px 10px; font-size: 12.5px; }

.fa-modal { width: min(720px, 100%); }
.fa-modal-head { display: flex; justify-content: space-between; align-items: center; gap: 12px; }
.fa-modal-head h3 { margin: 0; font-size: 16px; }
.fa-close { font-size: 13px; }
.fa-state-row { display: flex; align-items: center; gap: 10px; margin: 12px 0; }
.fa-detail-grid { display: grid; grid-template-columns: 1fr 1fr; gap: 8px 16px; margin: 0 0 12px; }
.fa-detail-grid dt { font-size: 11px; color: var(--muted); }
.fa-detail-grid dd { margin: 2px 0 0; font-size: 13px; }
.fa-evidence-block { border-top: 1px solid var(--border); padding-top: 10px; }
.fa-evidence-block h4, .fa-conclusion h4, .fa-history h4, .fa-timeline h4 { margin: 0 0 8px; font-size: 13.5px; }
.fa-evidence-card { border: 1px solid #cfe3d6; background: #f6fdf8; border-radius: 8px; padding: 10px 12px; }
.fa-evidence-table { width: 100%; border-collapse: collapse; font-size: 12.5px; }
.fa-evidence-table th { width: 84px; text-align: left; color: var(--muted); font-weight: 500; padding: 3px 6px 3px 0; vertical-align: top; }
.fa-evidence-table td { padding: 3px 0; }
.fa-locked-note { margin: 8px 0 0; color: #166534; font-size: 12px; }
.fa-missing { background: #fff7ed; border: 1px solid #fed7aa; border-radius: 8px; padding: 10px 12px; line-height: 1.7; }
.fa-conclusion { margin-top: 12px; border: 1px solid #9bd3ae; background: #f6fdf8; border-radius: 8px; padding: 10px 12px; font-size: 13px; line-height: 1.7; }
.fa-history { margin-top: 12px; }
.fa-history ul { margin: 0; padding-left: 18px; font-size: 12.5px; line-height: 1.8; }
.fa-tag { display: inline-block; background: #f1f5f9; border: 1px solid var(--border); border-radius: 4px; padding: 0 6px; font-size: 11px; color: var(--muted); margin-left: 6px; }
.fa-timeline { margin-top: 12px; border-top: 1px solid var(--border); padding-top: 10px; }
.fa-timeline ol { margin: 0; padding: 0; list-style: none; max-height: 180px; overflow: auto; }
.fa-timeline li { display: flex; gap: 10px; font-size: 12px; line-height: 1.6; padding: 4px 0; border-bottom: 1px dashed #eef2f7; }
.fa-timeline time { flex-shrink: 0; width: 132px; color: var(--muted); font-variant-numeric: tabular-nums; }
.fa-modal-actions { display: flex; flex-wrap: wrap; gap: 8px; justify-content: flex-end; margin-top: 14px; }
</style>
