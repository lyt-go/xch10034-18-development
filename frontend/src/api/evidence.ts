/** 资格成绩封包子系统的前端接口封装：所有请求可携带当前经办账号身份。 */

export interface EvidenceAccount {
  id: string
  name: string
  role: string
  org?: string
  perms: string[]
  note?: string
  claims?: { claim_no: string; can_view: boolean; can_confirm: boolean }[]
}

export interface GradeVersion {
  version: number
  score: number
  kind: string
  note: string
  actor_id?: string
  actor_name?: string
  recorded_at: string
}

export interface GradeRow {
  id: string
  round_id: string
  person_no: string
  current_score: number
  approved_cert_key: string
  issue_approved: number
  status: string
  person_name: string
  person_id_masked?: string
  person_org?: string
  versions: GradeVersion[]
  pending_correction?: CorrectionNotice | null
}

export interface RoundRow {
  id: string
  code: string
  title: string
  course: string
  round_label: string
  held_at: string
  year: number
  instructor: string
  hours: string
  status: string
  note: string
  grade_count: number
  approved_count: number
  scores: number[]
  grades?: GradeRow[]
  packets?: { id: string; claim_no: string; status: string; target_key: string }[]
}

export interface ScopeItem {
  person_no: string
  name: string
  id_masked?: string
  org?: string
  score: number
  kind: string
  grade_id?: string
  round_id?: string
}

export interface LedgerItem {
  person_no: string
  name: string
  sealed_score: number
  ledger_current_score: number
  corrected_after_seal: boolean
  versions: GradeVersion[]
}

export interface EvidenceEvent {
  id?: number
  at: string
  actor_id: string
  actor_name: string
  packet_id?: string
  claim_no?: string
  renewal_id?: string
  kind: string
  detail: string
}

export interface Confirmation {
  id: string
  packet_id: string
  claim_no: string
  actor_id: string
  actor_name: string
  snapshot_hash: string
  confirmed_at: string
  remark?: string
  snapshot?: Record<string, unknown>
}

export interface Packet {
  id: string
  claim_no: string
  round_id: string
  target_key: string
  title: string
  status: string
  manifest_hash: string
  snapshot: {
    packet_id?: string
    claim_no?: string
    title?: string
    session?: RoundSession
    target_key?: string
    target?: CertTarget
    scope?: ScopeItem[]
    scope_count?: number
    issued_by_name?: string
    issued_at?: string
  }
  session?: RoundSession
  scope?: ScopeItem[]
  target?: CertTarget
  issued_by: string
  issued_by_name: string
  issued_at: string
  sent_at: string
  downloaded_at: string
  downloaded_by: string
  viewed_at: string
  viewed_by: string
  confirmed_at: string
  confirmed_by: string
  events: EvidenceEvent[]
  confirmation: Confirmation | null
  grants?: { actor_id: string; can_view: number; can_confirm: number }[]
  ledger?: LedgerItem[]
}

export interface RoundSession {
  round_id: string
  code: string
  title: string
  course?: string
  round_label: string
  held_at: string
  instructor: string
  hours?: string
}

export interface CertTarget {
  module: string
  entry_id: number
  label: string
  project: string
  org: string
}

export interface CorrectionNotice {
  id: string
  grade_id: string
  round_id: string
  person_no: string
  requested_score: number
  original_score: number
  reason: string
  notice_at: string
  status: string
  applied_at?: string
  applied_by?: string
}

export interface RenewalEvidence {
  id: string
  renewal_id: string
  confirmation_id: string
  packet_id: string
  claim_no: string
  round_id: string
  person_no: string
  snapshot: Record<string, unknown>
  frozen_session?: RoundSession
  frozen_scope?: ScopeItem[]
  registered_by: string
  registered_by_name: string
  registered_at: string
  status: string
}

export interface Renewal {
  id: string
  case_no: string
  person_no: string
  person_name: string
  target_key: string
  title: string
  status: string
  received_at: string
  approved_at: string
  approver: string
  note: string
  evidence: RenewalEvidence | null
  events?: EvidenceEvent[]
  supplements?: unknown[]
}

export interface Bootstrap {
  ok: boolean
  seed_version: string
  today: string
  accounts: EvidenceAccount[]
  targets: Record<string, CertTarget>
  rounds: RoundRow[]
  packets: Packet[]
  renewals: Renewal[]
  corrections: CorrectionNotice[]
  canonical_flow: string[]
  key_numbers: {
    live_claim_no: string
    live_packet_id: string
    live_round_id: string
    live_renewal_id: string
    old_renewal_id: string
    same_name_person_nos: string[]
    scores: Record<string, number>
  }
}

export class EvidenceApiError extends Error {
  status: number
  code: string
  body: Record<string, unknown>

  constructor(status: number, body: Record<string, unknown>) {
    super(String(body?.message || `接口请求失败（HTTP ${status}）`))
    this.name = 'EvidenceApiError'
    this.status = status
    this.code = String(body?.code || 'EVIDENCE_ERROR')
    this.body = body
  }
}

interface RequestOptions {
  method?: string
  body?: unknown
  actorId?: string | null
}

async function evRequest<T>(path: string, options: RequestOptions = {}): Promise<T> {
  const headers: Record<string, string> = { Accept: 'application/json' }
  if (options.body !== undefined) headers['Content-Type'] = 'application/json'
  if (options.actorId) headers['X-Actor-Id'] = options.actorId
  const resp = await fetch(`/api${path}`, {
    method: options.method ?? 'GET',
    headers,
    body: options.body !== undefined ? JSON.stringify(options.body) : undefined,
  })
  const text = await resp.text()
  let data: Record<string, unknown> | null = null
  if (text) {
    try {
      data = JSON.parse(text) as Record<string, unknown>
    } catch {
      data = { message: text }
    }
  }
  if (!resp.ok || (data && data.ok === false)) {
    throw new EvidenceApiError(resp.status, data ?? { message: `HTTP ${resp.status}` })
  }
  return data as T
}

export const evidenceApi = {
  bootstrap: () => evRequest<Bootstrap>('/training-evidence/bootstrap'),
  accounts: () => evRequest<{ ok: boolean; accounts: EvidenceAccount[] }>('/training-evidence/accounts'),
  reset: () => evRequest<{ ok: boolean; message: string; bootstrap: Bootstrap }>('/training-evidence/reset', { method: 'POST' }),
  rounds: () => evRequest<{ ok: boolean; rounds: RoundRow[] }>('/training-evidence/rounds'),
  round: (id: string) => evRequest<{ ok: boolean; round: RoundRow }>(`/training-evidence/rounds/${encodeURIComponent(id)}`),
  people: (keyword?: string) =>
    evRequest<{ ok: boolean; people: Array<Record<string, unknown>> }>(
      `/training-evidence/people${keyword ? `?keyword=${encodeURIComponent(keyword)}` : ''}`,
    ),
  corrections: () => evRequest<{ ok: boolean; corrections: CorrectionNotice[] }>('/training-evidence/corrections'),
  applyCorrection: (noticeId: string, actorId: string) =>
    evRequest<{ ok: boolean; message: string; new_score: number }>(
      `/training-evidence/corrections/${encodeURIComponent(noticeId)}/apply`,
      { method: 'POST', body: { actor_id: actorId } },
    ),
  correctGrade: (gradeId: string, actorId: string, score: number | string, note?: string) =>
    evRequest<{ ok: boolean; message: string; new_score: number }>(
      `/training-evidence/grades/${encodeURIComponent(gradeId)}/correct`,
      { method: 'POST', body: { actor_id: actorId, score, note } },
    ),
  packets: (roundId?: string) =>
    evRequest<{ ok: boolean; packets: Packet[] }>(
      `/training-evidence/packets${roundId ? `?round_id=${encodeURIComponent(roundId)}` : ''}`,
    ),
  packet: (id: string) => evRequest<{ ok: boolean; packet: Packet }>(`/training-evidence/packets/${encodeURIComponent(id)}`),
  createPacket: (roundId: string, body: {
    actor_id: string
    target_module?: string
    target_entry_id?: number
    person_nos?: string[]
  }) => evRequest<{ ok: boolean; message: string; claim_no: string; packet: Packet }>(
    `/training-evidence/rounds/${encodeURIComponent(roundId)}/packets`,
    { method: 'POST', body },
  ),
  retrieveClaim: (claimNo: string, actorId: string) =>
    evRequest<{
      ok: boolean
      message: string
      actor: { id: string; name: string; role: string }
      packet: Packet
      session: RoundSession
      scope: ScopeItem[]
      target: CertTarget
      snapshot_hash: string
      confirmation: Confirmation | null
      scope_check: Record<string, unknown>
    }>(`/certification-evidence/claims/${encodeURIComponent(claimNo)}`, { actorId }),
  confirmClaim: (claimNo: string, actorId: string, remark?: string) =>
    evRequest<{ ok: boolean; already_confirmed?: boolean; message: string; confirmation: Confirmation; packet: Packet }>(
      `/certification-evidence/claims/${encodeURIComponent(claimNo)}/confirm`,
      { method: 'POST', body: { actor_id: actorId, remark } },
    ),
  submitSupplement: (claimNo: string, actorId: string, renewalId?: string, detail?: string) =>
    evRequest<{ ok: boolean; message: string; supplement_id: string; scope_check: Record<string, unknown> }>(
      '/certification-evidence/supplements',
      { method: 'POST', body: { claim_no: claimNo, actor_id: actorId, renewal_id: renewalId, detail } },
    ),
  renewals: () => evRequest<{ ok: boolean; renewals: Renewal[] }>('/renewal-evidence/renewals'),
  renewal: (id: string) => evRequest<{ ok: boolean; renewal: Renewal }>(`/renewal-evidence/renewals/${encodeURIComponent(id)}`),
  registerEvidence: (renewalId: string, actorId: string, payload: { claim_no?: string; confirmation_id?: string }) =>
    evRequest<{ ok: boolean; message: string; evidence: RenewalEvidence; renewal: Renewal }>(
      `/renewal-evidence/renewals/${encodeURIComponent(renewalId)}/register`,
      { method: 'POST', body: { actor_id: actorId, ...payload } },
    ),
}

/** 下载封包 JSON（带身份头），返回文件名与 Blob。 */
export async function downloadPacketFile(packet: Packet, actorId: string): Promise<{ filename: string; blob: Blob }> {
  const resp = await fetch(`/api/training-evidence/packets/${encodeURIComponent(packet.id)}/download?actor_id=${encodeURIComponent(actorId)}`, {
    headers: { 'X-Actor-Id': actorId },
  })
  if (!resp.ok) {
    const text = await resp.text()
    let message = text
    try {
      message = JSON.parse(text).message ?? text
    } catch {
      /* keep text */
    }
    throw new EvidenceApiError(resp.status, { message })
  }
  const blob = await resp.blob()
  const disposition = resp.headers.get('Content-Disposition') ?? ''
  const star = /filename\*=UTF-8''([^;]+)/i.exec(disposition)
  const plain = /filename="([^"]+)"/i.exec(disposition)
  const filename = star ? decodeURIComponent(star[1]) : plain ? plain[1] : `认证成绩封包_${packet.claim_no}.json`
  return { filename, blob }
}

/** 打开可打印的下载联 HTML（新标签页）。 */
export function openClaimSlip(packetId: string, actorId: string) {
  const url = `/api/training-evidence/packets/${encodeURIComponent(packetId)}/download?format=slip&actor_id=${encodeURIComponent(actorId)}`
  window.open(url, '_blank', 'noopener')
}

export function saveBlob(blob: Blob, filename: string) {
  const url = URL.createObjectURL(blob)
  const anchor = document.createElement('a')
  anchor.href = url
  anchor.download = filename
  document.body.appendChild(anchor)
  anchor.click()
  document.body.removeChild(anchor)
  setTimeout(() => URL.revokeObjectURL(url), 4000)
}
