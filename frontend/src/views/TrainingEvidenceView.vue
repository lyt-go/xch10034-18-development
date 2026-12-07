<template>
  <section class="page evidence-page" data-testid="training-evidence-page">
    <header class="page-head">
      <div>
        <h2>培训课程成绩 · 认证资格封包</h2>
        <p class="page-desc">
          从课程轮次成绩导出「经过批准的认证成绩封包」：封包只含所选轮次、且批准发给该认证的人员；
          培训经办下载封包与下载联留存，认证窗口凭下载联上的领取号调阅。
        </p>
      </div>
      <div class="page-actions">
        <button class="btn ghost" data-testid="reset-scenario" type="button" :disabled="busy" @click="resetAll">
          重置演示场景
        </button>
      </div>
    </header>

    <ActorBar v-model="actorId" :accounts="accounts" />

    <p v-if="banner" class="banner" :class="banner.kind" role="status" data-testid="action-banner">
      {{ banner.text }}
      <button class="banner-close" type="button" aria-label="关闭" @click="banner = null">×</button>
    </p>

    <div class="stat-row">
      <article class="stat-card"><span class="stat-label">课程轮次</span><strong class="stat-value">{{ boot?.rounds.length ?? 0 }}</strong></article>
      <article class="stat-card"><span class="stat-label">已签发封包</span><strong class="stat-value">{{ boot?.packets.length ?? 0 }}</strong></article>
      <article class="stat-card"><span class="stat-label">待更正补登通知</span><strong class="stat-value">{{ pendingNotices.length }}</strong></article>
      <article class="stat-card"><span class="stat-label">主封包领取号</span><strong class="stat-value claim-stat">{{ boot?.key_numbers.live_claim_no ?? '—' }}</strong></article>
    </div>

    <div class="two-col">
      <div class="panel">
        <h3 class="panel-title">① 选择课程轮次</h3>
        <div class="round-list">
          <button
            v-for="round in boot?.rounds ?? []"
            :key="round.id"
            type="button"
            class="round-card"
            :class="{ active: selectedRoundId === round.id }"
            :data-testid="`round-${round.id}`"
            @click="selectRound(round.id)"
          >
            <div class="round-card-head">
              <span class="round-code">{{ round.code }}</span>
              <span class="round-label">{{ round.round_label }}</span>
            </div>
            <div class="round-title">{{ round.title }}</div>
            <div class="round-meta">{{ round.held_at }} · {{ round.instructor }} · {{ round.hours }}</div>
            <div class="round-foot">
              <span>{{ round.grade_count }} 名学员</span>
              <span class="approved">批准范围 {{ round.approved_count }} 人</span>
              <span class="round-status">{{ round.status }}</span>
            </div>
          </button>
        </div>
      </div>

      <div class="panel">
        <h3 class="panel-title">② 导出认证成绩封包</h3>
        <p class="panel-hint">
          当前轮次：<b>{{ selectedRound?.code }}</b>（{{ selectedRound?.round_label }}，{{ selectedRound?.held_at }}）。
          系统按「该轮次 + 批准发给目标认证的人员」生成固化快照与领取号。
        </p>
        <label class="field-line">
          <span>发给认证目标</span>
          <select v-model="targetKey" data-testid="target-cert-select">
            <option v-for="opt in targetOptions" :key="opt.key" :value="opt.key">{{ opt.label }}</option>
          </select>
        </label>
        <div class="page-actions export-actions">
          <button class="btn primary" data-testid="create-packet" type="button" :disabled="busy || !selectedRound" @click="createAndDownload">
            {{ busy ? '处理中…' : '生成封包并下载（含下载联领取号）' }}
          </button>
        </div>
        <p class="panel-hint muted">
          已存在的主封包可直接在下方「封包台账」下载；重复导出会生成新的领取号，互不影响。
        </p>
      </div>
    </div>

    <section v-if="selectedRound" class="panel" data-testid="round-detail">
      <h3 class="panel-title">③ 轮次成绩与批准范围（{{ selectedRound.title }}）</h3>
      <div class="table-scroll">
        <table class="data-table grade-table">
          <thead>
            <tr>
              <th>人员编号</th><th>姓名</th><th>单位</th><th>当前成绩</th><th>成绩版本</th>
              <th>批准发给认证</th><th>状态</th><th>培训席更正</th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="grade in selectedRound.grades ?? []" :key="grade.id" :data-testid="`grade-row-${grade.id}`">
              <td class="mono">{{ grade.person_no }}</td>
              <td>
                <b>{{ grade.person_name }}</b>
                <span v-if="grade.person_no === 'P-1009'" class="same-name-tag">与 P-1001 同名不同人</span>
                <span v-else-if="grade.person_no === 'P-1001'" class="same-name-tag">主学员（同名另有 P-1009）</span>
              </td>
              <td class="org-cell">{{ grade.person_org || '—' }}</td>
              <td>
                <span class="score-big" :class="{ corrected: grade.current_score !== grade.versions[0]?.score }">{{ grade.current_score }}</span>
                <span v-if="grade.current_score !== grade.versions[0]?.score" class="badge-correct">补登</span>
              </td>
              <td>
                <div class="version-chain">
                  <span v-for="v in grade.versions" :key="v.version" class="version-chip" :class="{ latest: v.version === grade.versions[grade.versions.length - 1].version }">
                    v{{ v.version }} {{ v.score }}分·{{ v.kind }}
                  </span>
                </div>
              </td>
              <td>
                <span v-if="grade.issue_approved === 1" class="badge-ok">{{ grade.approved_cert_key }}</span>
                <span v-else class="badge-no">未批准入封包</span>
              </td>
              <td>{{ grade.status }}</td>
              <td class="correction-cell">
                <button
                  v-if="grade.pending_correction"
                  class="btn small warn"
                  :data-testid="`apply-correction-${grade.pending_correction.id}`"
                  type="button"
                  :disabled="busy"
                  @click="applyNotice(grade.pending_correction)"
                >
                  应用迟到补签 {{ grade.pending_correction.requested_score }} 分
                </button>
                <div v-else class="correct-form">
                  <input
                    v-model="scoreInputs[grade.id]"
                    class="score-input"
                    :data-testid="`score-input-${grade.id}`"
                    type="number"
                    min="0"
                    max="100"
                    placeholder="补登分数"
                  />
                  <button class="link" :data-testid="`correct-grade-${grade.id}`" type="button" @click="submitCorrection(grade)">
                    登记更正
                  </button>
                </div>
              </td>
            </tr>
          </tbody>
        </table>
      </div>
      <p class="round-note">{{ selectedRound.note }}</p>
    </section>

    <section class="panel" data-testid="packet-ledger">
      <h3 class="panel-title">④ 封包台账与下载联</h3>
      <div class="table-scroll">
        <table class="data-table">
          <thead>
            <tr><th>封包编号</th><th>领取号</th><th>课程轮次</th><th>认证目标</th><th>范围</th><th>状态</th><th>签发时间</th><th>操作</th></tr>
          </thead>
          <tbody>
            <tr v-for="packet in boot?.packets ?? []" :key="packet.id" :data-testid="`packet-row-${packet.id}`">
              <td class="mono">{{ packet.id }}</td>
              <td>
                <span class="claim-no" :data-testid="`claim-no-${packet.id}`">{{ packet.claim_no }}</span>
                <button class="link copy-btn" type="button" @click="copyClaim(packet.claim_no)">复制</button>
              </td>
              <td>{{ packet.session?.code }}<br /><span class="muted small">{{ packet.session?.round_label }}</span></td>
              <td class="org-cell">{{ packet.target?.label ?? packet.target_key }}</td>
              <td>{{ packet.scope?.length ?? 0 }} 人</td>
              <td><span class="status-pill" :data-status="packet.status">{{ packet.status }}</span></td>
              <td class="small">{{ packet.issued_at }}</td>
              <td class="row-actions">
                <button class="link" :data-testid="`download-packet-${packet.id}`" type="button" @click="downloadPacket(packet)">下载封包</button>
                <button class="link" :data-testid="`view-slip-${packet.id}`" type="button" @click="openSlip(packet)">下载联/打印</button>
                <button class="link" :data-testid="`detail-packet-${packet.id}`" type="button" @click="packetModal = packet">封包明细</button>
              </td>
            </tr>
          </tbody>
        </table>
      </div>
    </section>

    <section class="panel flow-panel">
      <h3 class="panel-title">验收剧本（与业务验收步骤一致）</h3>
      <ol class="flow-list">
        <li v-for="(step, idx) in boot?.canonical_flow ?? []" :key="idx">{{ step }}</li>
      </ol>
    </section>

    <div v-if="packetModal" class="modal-backdrop" data-testid="packet-detail-modal" @click.self="packetModal = null">
      <div class="modal wide-modal">
        <h3>封包明细 · {{ packetModal.claim_no }}</h3>
        <div class="modal-grid">
          <div><b>封包编号：</b><span class="mono">{{ packetModal.id }}</span></div>
          <div><b>状态：</b>{{ packetModal.status }}</div>
          <div><b>课程轮次：</b>{{ packetModal.session?.code }} {{ packetModal.session?.round_label }}</div>
          <div><b>培训日期：</b>{{ packetModal.session?.held_at }}</div>
          <div class="span-2"><b>认证目标：</b>{{ packetModal.target?.label }}</div>
          <div class="span-2"><b>完整性哈希：</b><span class="mono hash">{{ packetModal.manifest_hash }}</span></div>
        </div>
        <h4>固化领取范围（批准时刻成绩）</h4>
        <table class="data-table">
          <thead><tr><th>人员编号</th><th>姓名</th><th>单位</th><th>封包成绩</th><th>培训台账当前</th></tr></thead>
          <tbody>
            <tr v-for="item in packetModal.ledger ?? packetModal.scope ?? []" :key="item.person_no">
              <td class="mono">{{ item.person_no }}</td>
              <td>{{ item.name }}</td>
              <td class="org-cell">{{ 'org' in item ? (item as ScopeItem).org : '' }}</td>
              <td><b class="score-big">{{ 'sealed_score' in item ? item.sealed_score : item.score }}</b></td>
              <td>
                <span :class="{ corrected: 'corrected_after_seal' in item && item.corrected_after_seal }">
                  {{ 'ledger_current_score' in item ? item.ledger_current_score : item.score }}
                </span>
                <span v-if="'corrected_after_seal' in item && item.corrected_after_seal" class="badge-correct">后续补登不改变封包</span>
              </td>
            </tr>
          </tbody>
        </table>
        <h4>流转记录</h4>
        <ul class="event-list">
          <li v-for="(e, i) in packetModal.events" :key="i"><span class="event-at">{{ e.at }}</span> <b>{{ e.kind }}</b> — {{ e.detail }}</li>
        </ul>
        <div class="page-actions">
          <button class="btn" type="button" @click="packetModal = null">关闭</button>
          <button class="btn primary" type="button" @click="downloadPacket(packetModal)">下载封包文件</button>
        </div>
      </div>
    </div>
  </section>
</template>

<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'

import ActorBar from '@/components/ActorBar.vue'
import { listEntries } from '@/api/backend-service'
import {
  EvidenceApiError,
  evidenceApi,
  downloadPacketFile,
  openClaimSlip,
  saveBlob,
  type Bootstrap,
  type CorrectionNotice,
  type EvidenceAccount,
  type GradeRow,
  type Packet,
  type ScopeItem,
} from '@/api/evidence'

const boot = ref<Bootstrap | null>(null)
const accounts = ref<EvidenceAccount[]>([])
const actorId = ref('train-handler')
const targetOptions = ref<{ key: string; label: string }[]>([])
const selectedRoundId = ref('TR-2026-R3')
const targetKey = ref('lab_accredit#1')
const scoreInputs = ref<Record<string, string>>({})
const banner = ref<{ kind: 'ok' | 'error'; text: string } | null>(null)
const busy = ref(false)
const packetModal = ref<Packet | null>(null)
const copied = ref('')

const pendingNotices = computed(() => (boot.value?.corrections ?? []).filter((c) => c.status !== '已更正登记'))
const selectedRound = computed(() => boot.value?.rounds.find((r) => r.id === selectedRoundId.value) ?? null)

function showError(error: unknown) {
  if (error instanceof EvidenceApiError) {
    banner.value = { kind: 'error', text: `${error.code}：${error.message}` }
  } else if (error instanceof Error) {
    banner.value = { kind: 'error', text: error.message }
  } else {
    banner.value = { kind: 'error', text: '操作失败' }
  }
}

async function load() {
  try {
    boot.value = await evidenceApi.bootstrap()
    accounts.value = boot.value.accounts
    for (const round of boot.value.rounds) {
      for (const grade of round.grades ?? []) {
        if (scoreInputs.value[grade.id] === undefined) scoreInputs.value[grade.id] = String(grade.current_score)
      }
    }
    try {
      const page = await listEntries('lab_accredit')
      const options = page.items.map((row) => ({
        key: `lab_accredit#${Number(row.id)}`,
        label: `${row['实验室名称'] ?? ''} · ${row['认证项目'] ?? ''}（id=${row.id}）`,
      }))
      const known = new Set(options.map((o) => o.key))
      for (const [key, target] of Object.entries(boot.value.targets)) {
        if (!known.has(key)) options.unshift({ key, label: target.label })
      }
      targetOptions.value = options
      if (!options.some((o) => o.key === targetKey.value) && options.length) targetKey.value = options[0].key
    } catch {
      targetOptions.value = Object.entries(boot.value.targets).map(([key, target]) => ({ key, label: target.label }))
    }
  } catch (error) {
    showError(error)
  }
}

async function refresh() {
  try {
    boot.value = await evidenceApi.bootstrap()
    accounts.value = boot.value.accounts
  } catch (error) {
    showError(error)
  }
}

function selectRound(id: string) {
  selectedRoundId.value = id
  banner.value = null
}

async function applyNotice(notice: CorrectionNotice | null | undefined) {
  if (!notice) return
  busy.value = true
  banner.value = null
  try {
    const result = await evidenceApi.applyCorrection(notice.id, actorId.value)
    banner.value = { kind: 'ok', text: result.message }
    await refresh()
  } catch (error) {
    showError(error)
  } finally {
    busy.value = false
  }
}

async function submitCorrection(grade: GradeRow) {
  const raw = (scoreInputs.value[grade.id] ?? '').trim()
  const score = Number(raw)
  if (raw === '' || Number.isNaN(score) || score < 0 || score > 100) {
    banner.value = { kind: 'error', text: '请输入 0-100 之间的补登分数' }
    return
  }
  busy.value = true
  banner.value = null
  try {
    const result = await evidenceApi.correctGrade(grade.id, actorId.value, score, '培训席课程更正补登')
    banner.value = { kind: 'ok', text: result.message }
    await refresh()
  } catch (error) {
    showError(error)
  } finally {
    busy.value = false
  }
}

async function createAndDownload() {
  if (!selectedRound.value) return
  const entryId = Number(targetKey.value.split('#')[1] ?? '1')
  busy.value = true
  banner.value = null
  try {
    const created = await evidenceApi.createPacket(selectedRound.value.id, {
      actor_id: actorId.value,
      target_module: 'lab_accredit',
      target_entry_id: entryId,
    })
    banner.value = { kind: 'ok', text: `${created.message}，开始下载封包文件` }
    const file = await downloadPacketFile(created.packet, actorId.value)
    saveBlob(file.blob, file.filename)
    await refresh()
  } catch (error) {
    showError(error)
  } finally {
    busy.value = false
  }
}

async function downloadPacket(packet: Packet) {
  banner.value = null
  try {
    const file = await downloadPacketFile(packet, actorId.value)
    saveBlob(file.blob, file.filename)
    banner.value = { kind: 'ok', text: `封包 ${packet.claim_no} 已下载留存` }
    await refresh()
  } catch (error) {
    showError(error)
  }
}

function openSlip(packet: Packet) {
  openClaimSlip(packet.id, actorId.value)
}

async function copyClaim(claimNo: string) {
  try {
    await navigator.clipboard.writeText(claimNo)
    copied.value = claimNo
    setTimeout(() => (copied.value = ''), 1500)
  } catch {
    banner.value = { kind: 'error', text: `领取号：${claimNo}（请手动复制）` }
  }
}

async function resetAll() {
  if (!window.confirm('确定重置资格证据场景？所有调阅、签认、登记与更正操作将恢复为初始种子。')) return
  busy.value = true
  try {
    await evidenceApi.reset()
    banner.value = { kind: 'ok', text: '场景已重置为初始数据' }
    selectedRoundId.value = 'TR-2026-R3'
    await load()
  } catch (error) {
    showError(error)
  } finally {
    busy.value = false
  }
}

onMounted(load)
</script>

<style scoped>
.evidence-page { max-width: 1480px; }
.banner {
  display: flex; align-items: center; justify-content: space-between; gap: 12px;
  border-radius: 8px; padding: 10px 14px; font-size: 13px; margin: 12px 0;
  border: 1px solid;
}
.banner.ok { background: #eaf6ee; border-color: #b7dfc4; color: #16502f; }
.banner.error { background: #fdecec; border-color: #f3c2c2; color: #9b1c1c; }
.banner-close { border: none; background: none; font-size: 18px; cursor: pointer; color: inherit; }
.stat-value.claim-stat { font-size: 17px; letter-spacing: 1px; }
.two-col { display: grid; grid-template-columns: 1.2fr 1fr; gap: 14px; margin: 14px 0; }
@media (max-width: 1100px) { .two-col { grid-template-columns: 1fr; } }
.panel {
  background: #fff; border: 1px solid var(--border); border-radius: 12px;
  padding: 16px 18px; margin-bottom: 14px;
}
.panel-title { margin: 0 0 12px; font-size: 16px; color: #173c32; }
.panel-hint { font-size: 13px; color: var(--muted); line-height: 1.7; margin: 6px 0 12px; }
.muted { color: var(--muted); }
.small { font-size: 12px; }
.round-list { display: grid; grid-template-columns: repeat(auto-fill, minmax(250px, 1fr)); gap: 10px; }
.round-card {
  text-align: left; font: inherit; cursor: pointer; background: #fafcfb;
  border: 1px solid var(--border); border-radius: 10px; padding: 12px 14px;
  display: flex; flex-direction: column; gap: 6px; transition: border-color .15s, box-shadow .15s;
}
.round-card:hover { border-color: #708c70; }
.round-card.active { border-color: #175849; box-shadow: 0 0 0 2px rgba(23, 88, 73, .18); background: #f1f7f3; }
.round-card-head { display: flex; justify-content: space-between; gap: 8px; align-items: center; }
.round-code { font-family: "IBM Plex Mono", monospace; font-weight: 700; color: #173c32; font-size: 13px; }
.round-label { font-size: 11px; background: #e6ede7; color: #344e40; border-radius: 999px; padding: 2px 8px; white-space: nowrap; }
.round-title { font-size: 13px; font-weight: 600; line-height: 1.5; }
.round-meta { font-size: 12px; color: var(--muted); }
.round-foot { display: flex; gap: 10px; flex-wrap: wrap; font-size: 12px; color: #50665e; border-top: 1px dashed var(--border); padding-top: 8px; }
.round-foot .approved { color: #175849; font-weight: 600; }
.round-status { margin-left: auto; }
.field-line { display: flex; flex-direction: column; gap: 6px; font-size: 13px; color: #344e40; margin-bottom: 12px; }
.field-line select { font: inherit; border: 1px solid #9eafa4; border-radius: 6px; padding: 9px 10px; background: #fff; }
.export-actions { margin: 4px 0; }
.grade-table td { vertical-align: top; }
.mono { font-family: "IBM Plex Mono", ui-monospace, monospace; font-size: 12px; }
.org-cell { max-width: 220px; font-size: 12px; color: #50665e; }
.same-name-tag {
  display: inline-block; margin-left: 6px; font-size: 11px; color: #8a4b08;
  background: #fff4e2; border: 1px solid #ecd0a4; border-radius: 4px; padding: 1px 6px;
}
.score-big { font: 700 18px/1.2 "IBM Plex Mono", monospace; color: #173c32; }
.score-big.corrected { color: #b45309; }
.badge-correct {
  margin-left: 6px; font-size: 11px; background: #fef3c7; color: #92400e;
  border: 1px solid #f3d488; border-radius: 4px; padding: 1px 6px; white-space: nowrap;
}
.badge-ok { font-size: 12px; background: #e6ede7; color: #163e32; border-radius: 4px; padding: 2px 8px; white-space: nowrap; }
.badge-no { font-size: 12px; background: #f1f3f2; color: #64748b; border-radius: 4px; padding: 2px 8px; white-space: nowrap; }
.version-chain { display: flex; flex-direction: column; gap: 3px; }
.version-chip { font-size: 11px; color: #50665e; background: #f4f7f5; border: 1px solid var(--border); border-radius: 4px; padding: 1px 6px; width: fit-content; }
.version-chip.latest { color: #163e32; border-color: #9ec2ac; background: #eaf6ee; font-weight: 600; }
.correction-cell { min-width: 150px; }
.btn.small { min-height: 32px; padding: 4px 10px; font-size: 12px; }
.btn.warn { background: #fff7ed; border-color: #e7c9a0; color: #7c4a12; }
.correct-form { display: flex; gap: 6px; align-items: center; }
.score-input { width: 74px; font: inherit; border: 1px solid #9eafa4; border-radius: 6px; padding: 6px 8px; }
.round-note { font-size: 12px; color: var(--muted); margin: 10px 0 0; line-height: 1.7; }
.claim-no { font-family: "IBM Plex Mono", monospace; font-weight: 700; color: #175849; letter-spacing: .5px; }
.copy-btn { margin-left: 6px; font-size: 12px; }
.status-pill { font-size: 12px; border-radius: 999px; padding: 2px 10px; background: #e6ede7; color: #163e32; border: 1px solid #cfdbd5; white-space: nowrap; }
.status-pill[data-status*="签认"] { background: #dce9cc; color: #163e32; }
.status-pill[data-status*="获批"] { background: #d7e8dd; color: #0f5132; }
.flow-panel { background: #fbfcf9; }
.flow-list { margin: 0; padding-left: 20px; font-size: 13px; line-height: 2; color: #344e40; }
.wide-modal { width: min(960px, 100%); }
.modal-grid { display: grid; grid-template-columns: 1fr 1fr; gap: 8px 18px; font-size: 13px; margin: 10px 0 14px; }
.modal-grid .span-2 { grid-column: span 2; }
.modal-grid b { color: var(--muted); font-weight: 500; }
.hash { word-break: break-all; font-size: 11px; }
.modal h4 { margin: 16px 0 8px; font-size: 14px; color: #173c32; }
.event-list { list-style: none; margin: 0; padding: 0; font-size: 12px; line-height: 1.9; color: #50665e; }
.event-at { font-family: monospace; color: #7a8a82; margin-right: 6px; }
</style>
