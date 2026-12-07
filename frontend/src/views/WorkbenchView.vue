<template>
  <section class="page" :data-module="meta.key">
    <header class="page-head">
      <div>
        <h2>{{ meta.name }}</h2>
        <p class="page-desc">{{ meta.desc }}</p>
      </div>
      <div class="page-actions">
        <button class="btn primary" data-testid="open-create" type="button" @click="openCreate">
          登记{{ meta.entity }}
        </button>
        <button class="btn" data-testid="export" type="button" @click="exportRows">
          导出{{ meta.name }}清单
        </button>
      </div>
    </header>

    <p v-if="notice" class="notice-banner" :class="notice.kind" data-testid="action-notice" role="status">
      <span>{{ notice.text }}</span>
      <button class="link" type="button" data-testid="notice-close" @click="notice = null">关闭</button>
    </p>

    <div class="stat-row">
      <article v-for="item in stats" :key="item.label" class="stat-card">
        <span class="stat-label">{{ item.label }}</span>
        <strong class="stat-value">{{ item.value }}</strong>
      </article>
    </div>

    <p class="status-legend">
      <span v-for="item in statusSummary" :key="item.status" class="legend-item">
        {{ item.status }}：{{ item.count }}
      </span>
    </p>

    <FirstAssessPanel
      v-if="meta.key === 'growth_monitor' || meta.key === 'tree_register'"
      ref="firstPanelRef"
      :mode="meta.key === 'growth_monitor' ? 'growth' : 'register'"
      @changed="reload"
    />

    <form class="filter-bar" @submit.prevent="reload">
      <label v-for="field in filterFields" :key="field" class="filter-item">
        <span>{{ field }}</span>
        <input v-model="filters[field]" :data-testid="`filter-${field}`" :placeholder="`按${field}检索`" />
      </label>
      <button class="btn" data-testid="query" type="submit">查询</button>
      <button class="btn ghost" data-testid="reset" type="button" @click="resetFilters">重置条件</button>
    </form>

    <div class="table-scroll"><table class="data-table">
      <thead>
        <tr>
          <th v-for="column in meta.fields" :key="column">{{ column }}</th>
          <th>当前状态</th>
          <th>可执行动作</th>
        </tr>
      </thead>
      <tbody>
        <tr v-for="row in rows" :key="String(row.id)" :data-testid="`row-${row.id}`" :data-status="String(row.status)">
          <td v-for="column in meta.fields" :key="column">{{ row[column] ?? '—' }}</td>
          <td>
            <span>{{ row.status }}</span>
            <span
              v-if="meta.key === 'growth_monitor' && row.first_assess"
              class="fa-inline-badge"
              :class="row.first_assess.state === '已生效' ? 'badge-done' : row.first_assess.state === '已受理' ? 'badge-accept' : 'badge-wait'"
              :data-testid="`row-receipt-state-${row.id}`"
            >
              回执{{ row.first_assess.state }}
            </span>
            <span
              v-else-if="meta.key === 'growth_monitor' && row.is_first_measure"
              class="fa-inline-badge badge-plain"
              data-testid="row-first-measure-anchor"
            >
              首测待发起
            </span>
            <span
              v-if="meta.key === 'tree_register' && row.first_check && row.first_check.verdict !== '无首测申请'"
              class="fa-inline-badge"
              :class="row.first_check.verdict === '已办结' ? 'badge-done' : 'badge-wait'"
              :data-testid="`tree-first-check-${row.id}`"
            >
              首测核查：{{ row.first_check.verdict }}
            </span>
          </td>
          <td class="row-actions">
            <button
              v-for="action in meta.actions"
              :key="action"
              class="link"
              type="button"
              :data-testid="`action-${row.id}-${action}`"
              @click="runAction(action, row)"
            >
              {{ action }}
            </button>
            <button
              v-if="meta.key === 'growth_monitor'"
              class="link fa-row-link"
              type="button"
              :data-testid="`first-receipt-row-${row.id}`"
              @click="openRowReceipt(row)"
            >
              首测回执
            </button>
            <button
              v-if="meta.key === 'growth_monitor'"
              class="link fa-row-link"
              type="button"
              :data-testid="`first-evidence-row-${row.id}`"
              @click="openRowEvidence(row)"
            >
              补测交数
            </button>
            <button
              v-if="meta.key === 'tree_register'"
              class="link fa-row-link"
              type="button"
              :data-testid="`tree-first-receipt-row-${row.id}`"
              @click="openTreeRowReceipt(row)"
            >
              首测核查回执
            </button>
          </td>
        </tr>
        <tr v-if="!rows.length">
          <td :colspan="meta.fields.length + 2" class="empty-state">
            暂无{{ meta.name }}数据，可先登记{{ meta.entity }}
          </td>
        </tr>
      </tbody>
    </table></div>

    <div v-if="showCreate" class="modal-backdrop" data-testid="create-modal">
      <form class="modal" @submit.prevent="submitCreate">
        <h3>登记{{ meta.entity }}</h3>
        <label v-for="field in meta.fields" :key="field" class="create-field">
          <span>{{ field }}</span>
          <input v-model="createValues[field]" :data-testid="`create-${field}`" :required="meta.fields.slice(0, 3).includes(field)" />
        </label>
        <div class="page-actions">
          <button class="btn" type="button" @click="showCreate = false">取消</button>
          <button class="btn primary" data-testid="submit-create" type="submit" :disabled="creating">
            {{ creating ? '提交中…' : '确认登记' }}
          </button>
        </div>
      </form>
    </div>

    <footer class="page-foot">
      <span>共 {{ total }} 条{{ meta.name }}记录</span>
      <span v-if="errorMessage" class="error-text">{{ errorMessage }}</span>
    </footer>
  </section>
</template>

<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'

import FirstAssessPanel from '@/components/FirstAssessPanel.vue'
import {
  createEntry,
  downloadEntries,
  listEntries,
  moduleMeta,
  runAction as applyAction,
} from '@/api/backend-service'
import type { EntryRow, FirstAssessProjection } from '@/data/types'

type FirstPanelExpose = {
  refresh: () => Promise<void>
  openReceipt: (receiptNo: string) => Promise<void>
  openEvidenceForAnchor: (row: EntryRow) => Promise<void>
  openTreeReceipt: (treeCode: string) => Promise<void>
}

const props = defineProps<{ moduleKey: string }>()
const meta = moduleMeta(props.moduleKey)
const rows = ref<EntryRow[]>([])
const total = ref(0)
const errorMessage = ref('')
const notice = ref<{ kind: 'info' | 'error'; text: string } | null>(null)
const firstPanelRef = ref<FirstPanelExpose | null>(null)
let noticeTimer: ReturnType<typeof setTimeout> | undefined

function showNotice(kind: 'info' | 'error', text: string) {
  notice.value = { kind, text }
  if (noticeTimer) clearTimeout(noticeTimer)
  noticeTimer = setTimeout(() => {
    notice.value = null
  }, 15000)
}
const filters = ref<Record<string, string>>({})
const filterFields = meta.fields.slice(0, 3)
const showCreate = ref(false)
const creating = ref(false)
const createValues = ref<Record<string, string>>({})
const stats = computed(() => [
  { label: meta.metrics[0], value: total.value },
  { label: meta.metrics[1], value: rows.value.filter((row) => row.status === meta.statuses[1]).length },
  {
    label: meta.metrics[2],
    value: rows.value.filter((row) => row.status === (meta.statuses.includes('已确认') ? '已确认' : meta.statuses[meta.statuses.length - 1])).length,
  },
])
const statusSummary = computed(() =>
  meta.statuses.map((status) => ({
    status,
    count: rows.value.filter((row) => String(row.status) === status).length,
  })),
)

function resetFilters() {
  filters.value = {}
  void reload()
}

async function exportRows() {
  errorMessage.value = ''
  try {
    await downloadEntries(meta.key, filters.value)
  } catch (error) {
    errorMessage.value = error instanceof Error ? error.message : '导出失败'
  }
}

function openCreate() {
  createValues.value = Object.fromEntries(meta.fields.map((field) => [field, '']))
  errorMessage.value = ''
  showCreate.value = true
}

async function submitCreate() {
  creating.value = true
  errorMessage.value = ''
  try {
    const result = await createEntry(meta.key, createValues.value)
    if (!result.ok) throw new Error(result.message)
    showNotice('info', result.message || `${meta.entity}已登记`)
    showCreate.value = false
    await reload()
    await firstPanelRef.value?.refresh()
  } catch (error) {
    errorMessage.value = error instanceof Error ? error.message : '登记失败'
  } finally {
    creating.value = false
  }
}

async function runAction(action: string, row: EntryRow) {
  errorMessage.value = ''
  try {
    const result = await applyAction(meta.key, Number(row.id), action)
    if (!result.ok) throw new Error(result.message)
    showNotice('info', result.message)
    await reload()
    if (meta.key === 'growth_monitor') {
      await firstPanelRef.value?.refresh()
      // 首测自动记录的「提交评估」是状态化回执入口：直接打开回执，
      // 让原办理人在浏览器中断后也能立刻分清「已生效」还是「仍缺实测」。
      const projection = result.entry?.first_assess as FirstAssessProjection | null | undefined
      if (projection?.receipt_no) {
        await firstPanelRef.value?.openReceipt(projection.receipt_no)
      }
    } else if (meta.key === 'tree_register') {
      await firstPanelRef.value?.refresh()
    }
  } catch (error) {
    const message = error instanceof Error ? error.message : '操作失败'
    errorMessage.value = message
    showNotice('error', message)
  }
}

async function openRowReceipt(row: EntryRow) {
  const receiptNo = row.first_assess?.receipt_no
  if (receiptNo) {
    await firstPanelRef.value?.openReceipt(receiptNo)
    return
  }
  if (row.is_first_measure) {
    // 自动首测记录尚未发起：等价于点击「提交评估」，生成回执后自动打开。
    await runAction('提交评估', row)
    return
  }
  showNotice('info', '该记录不是建档自动生成的首测记录，没有对应的首测评估回执')
}

async function openRowEvidence(row: EntryRow) {
  await firstPanelRef.value?.openEvidenceForAnchor(row)
}

async function openTreeRowReceipt(row: EntryRow) {
  const treeCode = String(row['古树编号'] ?? '')
  if (treeCode) await firstPanelRef.value?.openTreeReceipt(treeCode)
}

let requestNumber = 0
async function reload() {
  const current = ++requestNumber
  errorMessage.value = ''
  try {
    const payload = await listEntries(meta.key, filters.value)
    if (current !== requestNumber) return
    rows.value = payload.items
    total.value = payload.total
  } catch (error) {
    if (current === requestNumber) errorMessage.value = error instanceof Error ? error.message : '业务列表读取失败'
  }
}

onMounted(reload)
</script>

<style scoped>
.notice-banner {
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 12px;
  margin: 4px 0 10px;
  padding: 8px 12px;
  border-radius: 8px;
  font-size: 13px;
  line-height: 1.6;
  border: 1px solid transparent;
}
.notice-banner.info { background: #e8f1ff; border-color: #b6d0ff; color: #15499e; }
.notice-banner.error { background: #fef3f2; border-color: #fecdca; color: #b42318; }
.notice-banner .link { white-space: nowrap; font-size: 12px; }
.fa-inline-badge {
  display: inline-block;
  margin-left: 6px;
  padding: 1px 8px;
  border-radius: 999px;
  font-size: 11px;
  font-weight: 600;
  white-space: nowrap;
  vertical-align: middle;
}
.fa-inline-badge.badge-wait { background: #fef3c7; color: #92400e; }
.fa-inline-badge.badge-accept { background: #dbeafe; color: #1d4ed8; }
.fa-inline-badge.badge-done { background: #dcfce7; color: #166534; }
.fa-inline-badge.badge-plain { background: #eef2f7; color: #475569; }
.fa-row-link { margin-left: 8px; white-space: nowrap; font-size: 12.5px; }
.row-actions { flex-wrap: wrap; }
</style>
