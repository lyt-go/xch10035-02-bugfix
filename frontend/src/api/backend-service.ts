import { request } from './client'
import { moduleMeta } from '@/data/modules'
import type {
  ActionResult,
  EntryRow,
  FirstAssessApplication,
  FirstAssessResult,
  OverviewResult,
  PageResult,
  TreeFirstHandoverView,
} from '@/data/types'

export { moduleMeta }

export async function listEntries(
  key: string,
  filters: Record<string, string> = {},
): Promise<PageResult> {
  const query = new URLSearchParams(filters)
  query.set('size', '200')
  const items: EntryRow[] = []
  for (let page = 1; ; page++) {
    query.set('page', String(page))
    const response = await request(`/api/${key}?${query}`)
    if (!response.ok) throw new Error('业务数据读取失败')
    const result: PageResult = await response.json()
    items.push(...result.items)
    if (!result.items.length || items.length >= result.total) {
      return { ...result, items, total: items.length }
    }
  }
}

export async function createEntry(
  key: string,
  values: Record<string, string>,
): Promise<ActionResult> {
  const response = await request(`/api/${key}`, {
    method: 'POST',
    body: JSON.stringify({ values }),
  })
  return await response.json()
}

export async function runAction(
  key: string,
  id: number,
  action: string,
): Promise<ActionResult> {
  const response = await request(`/api/${key}/${id}/actions`, {
    method: 'POST',
    body: JSON.stringify({ action }),
  })
  return await response.json()
}

export async function downloadEntries(
  key: string,
  filters: Record<string, string> = {},
): Promise<void> {
  const query = new URLSearchParams(filters).toString()
  const response = await request(`/api/${key}/export?${query}`)
  if (!response.ok) throw new Error('业务数据导出失败')
  const url = URL.createObjectURL(await response.blob())
  const anchor = document.createElement('a')
  anchor.href = url
  anchor.download = `${key}.csv`
  document.body.appendChild(anchor)
  anchor.click()
  document.body.removeChild(anchor)
  URL.revokeObjectURL(url)
}

export async function loadOverview(): Promise<OverviewResult> {
  const response = await request('/api/overview')
  if (!response.ok) throw new Error('运营概览读取失败')
  return await response.json()
}

// ============================ 首测评估回执 ============================

export async function listFirstAssessApplications(
  params: { tree_code?: string; state?: string } = {},
): Promise<{ items: FirstAssessApplication[]; total: number }> {
  const query = new URLSearchParams()
  if (params.tree_code) query.set('tree_code', params.tree_code)
  if (params.state) query.set('state', params.state)
  const suffix = query.toString() ? `?${query.toString()}` : ''
  const response = await request(`/api/first-assess/applications${suffix}`)
  if (!response.ok) throw new Error('首测评估回执读取失败')
  return await response.json()
}

export async function getFirstAssessApplication(
  receiptNo: string,
): Promise<FirstAssessApplication> {
  const response = await request(
    `/api/first-assess/applications/${encodeURIComponent(receiptNo)}`,
  )
  if (!response.ok) throw new Error('首测评估回执详情读取失败')
  return await response.json()
}

export async function getTreeFirstHandover(
  treeCode: string,
): Promise<TreeFirstHandoverView> {
  const response = await request(
    `/api/first-assess/tree/${encodeURIComponent(treeCode)}`,
  )
  if (!response.ok) throw new Error('古树首测接续视图读取失败')
  return await response.json()
}

export async function initiateFirstAssess(body: {
  tree_code?: string
  growth_id?: number
  requester?: string
  requester_role?: string
  idempotency_key?: string
}): Promise<FirstAssessResult> {
  const response = await request('/api/first-assess/initiate', {
    method: 'POST',
    body: JSON.stringify(body),
  })
  return await response.json()
}

export async function submitFirstEvidence(
  receiptNo: string,
  body: {
    source_module?: string
    entry_id?: number
    field?: string
    value?: unknown
    raw_value?: string
    measurer?: string
    measure_date?: string
    remark?: string
    submitter?: string
  },
): Promise<FirstAssessResult> {
  const response = await request(
    `/api/first-assess/applications/${encodeURIComponent(receiptNo)}/evidence`,
    { method: 'POST', body: JSON.stringify(body) },
  )
  return await response.json()
}

export async function confirmFirstAssess(
  receiptNo: string,
  body: { actor?: string; remark?: string } = {},
): Promise<FirstAssessResult> {
  const response = await request(
    `/api/first-assess/applications/${encodeURIComponent(receiptNo)}/confirm`,
    { method: 'POST', body: JSON.stringify(body) },
  )
  return await response.json()
}

export async function handoverFirstAssess(
  receiptNo: string,
  body: { to_name?: string; role?: string; note?: string; from_name?: string },
): Promise<FirstAssessResult> {
  const response = await request(
    `/api/first-assess/applications/${encodeURIComponent(receiptNo)}/handover`,
    { method: 'POST', body: JSON.stringify(body) },
  )
  return await response.json()
}
