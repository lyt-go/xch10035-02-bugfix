/** 工作台的记录、分页结果与操作回执。 */

export type EntryRow = {
  id: number
  status: string
  pending: boolean
  abnormal: boolean
  first_assess?: FirstAssessProjection | null
  is_first_measure?: boolean
  first_check?: TreeFirstCheck | null
  [field: string]: unknown
}

export type ModuleMeta = {
  key: string
  name: string
  entity: string
  desc: string
  fields: string[]
  statuses: string[]
  actions: string[]
  actionTargets: Record<string, string>
  hold?: { action: string; source: string; match_field: string; source_status: string; message: string } | null
  metrics: string[]
}

export type PageResult = {
  items: EntryRow[]
  total: number
  page: number
  size: number
}

export type ActionResult = {
  ok: boolean
  message: string
  entry?: EntryRow | null
}

export type OverviewResult = {
  cards: { label: string; value: number }[]
  modules: { name: string; created: number; pending: number; abnormal: number }[]
}

// ============================ 首测评估回执 ============================

export type FirstAssessEvidence = {
  source_module: string
  source_label?: string
  entry_id: number
  record_no: string
  field: string
  numeric_value: number
  unit?: string
  raw_value: string
  tree_code: string
  measurer?: string
  measure_date?: string
  received_at?: string
  channel?: string
  linked?: boolean
}

export type FirstAssessMessage = {
  at: string
  type: string
  text: string
}

export type FirstAssessConclusion = {
  result: string
  summary: string
  evidence: FirstAssessEvidence
  confirmed_by: string
  confirmed_at: string
  remark?: string
  idempotent?: boolean
}

export type FirstHandover = {
  from: string
  to: string
  role: string
  note?: string
  at: string
}

export type FirstAssessState = '等待实测' | '已受理' | '已生效' | string

export type FirstAssessApplication = {
  receipt_no: string
  kind: string
  tree_code: string
  anchor_module: string
  anchor_id: number
  anchor_no: string
  state: FirstAssessState
  requester: string
  requester_role: string
  idempotency_key?: string | null
  created_at: string
  updated_at: string
  evidence: FirstAssessEvidence | null
  evidence_history: FirstAssessEvidence[]
  additional_evidence: FirstAssessEvidence[]
  late_receipts: FirstAssessEvidence[]
  conclusion: FirstAssessConclusion | null
  handover: FirstHandover | null
  messages: FirstAssessMessage[]
}

/** 挂在生长监测行上的轻量回执投影。 */
export type FirstAssessProjection = {
  receipt_no: string
  state: FirstAssessState
  verdict: string
  tree_code: string
  anchor_id: number
  anchor_no: string
  requester: string
  evidence: FirstAssessEvidence | null
  concluded: boolean
  completable_by: string
  updated_at: string
}

/** 挂在古树登记行上的首测核查判定。 */
export type TreeFirstCheck = {
  verdict: '已办结' | '待接班继续' | '无首测申请' | string
  receipt_no: string | null
  state: FirstAssessState | null
  latest_receipt_no: string | null
  evidence: FirstAssessEvidence | null
  updated_at: string | null
  completable_by: string | null
}

export type TreeFirstHandoverView = {
  tree_code: string
  tree: EntryRow | null
  applications: FirstAssessApplication[]
  latest: FirstAssessApplication | null
  verdict: string
  can_continue: boolean
}

export type FirstAssessResult = ActionResult & {
  application?: FirstAssessApplication | null
}
