<template>
  <section class="page evidence-page" data-testid="certification-evidence-page">
    <header class="page-head">
      <div>
        <h2>实验室认证窗口 · 领取号调阅与换证签认</h2>
        <p class="page-desc">
          认证经办在认证详情页输入下载联上的领取号，调阅培训封包中的现存成绩证明，核对课次与领取范围后签认；
          换证办理窗口凭已确认证据登记课次。未授予领取权限的账号即使拿到链接也无法调阅、签认或提交补件。
        </p>
      </div>
    </header>

    <ActorBar v-model="actorId" :accounts="accounts" />

    <div class="quick-actors" data-testid="quick-actors">
      <span class="quick-label">快速切换身份：</span>
      <button
        v-for="quick in quickActors"
        :key="quick.id"
        type="button"
        class="btn small"
        :class="{ primary: actorId === quick.id }"
        :data-testid="`quick-actor-${quick.id}`"
        @click="actorId = quick.id"
      >
        {{ quick.name }}·{{ quick.role }}
      </button>
    </div>

    <p v-if="banner" class="banner" :class="banner.kind" role="status" data-testid="action-banner">
      {{ banner.text }}
      <button class="banner-close" type="button" aria-label="关闭" @click="banner = null">×</button>
    </p>

    <section class="panel claim-entry">
      <h3 class="panel-title">① 输入下载联领取号调阅证据</h3>
      <div class="claim-form">
        <input
          v-model="claimInput"
          class="claim-input"
          data-testid="claim-input"
          placeholder="例如 LQ-20260912-03"
          @keyup.enter="retrieveClaim"
        />
        <button class="btn primary" data-testid="retrieve-claim" type="button" :disabled="busy" @click="retrieveClaim">
          {{ busy ? '调阅中…' : '凭领取号调阅' }}
        </button>
        <button class="btn" data-testid="confirm-claim" type="button" :disabled="busy || !claimResult" @click="confirmClaim">
          核对无误并签认
        </button>
        <button class="btn" data-testid="submit-supplement" type="button" :disabled="busy || !claimResult" @click="submitSupplement">
          受理补件·核对范围
        </button>
      </div>
      <p class="panel-hint">
        主场景领取号：<b class="mono">{{ boot?.key_numbers.live_claim_no ?? 'LQ-20260912-03' }}</b>
        （培训管理员周训发送，已授权「陈核证」）；旧轮领取号 <b class="mono">LQ-20260418-R1</b> 可查已办结换证。
      </p>
    </section>

    <template v-if="claimResult">
      <section class="panel evidence-panel" data-testid="evidence-panel">
        <div class="evidence-head">
          <div>
            <h3 class="panel-title" style="margin-bottom:4px">② 成绩证明 · {{ claimResult.packet.title }}</h3>
            <div class="claim-no-line">
              领取号 <span class="claim-no" data-testid="opened-claim-no">{{ claimResult.packet.claim_no || claimInput }}</span>
              <span class="status-pill">{{ claimResult.packet.status }}</span>
            </div>
          </div>
          <div class="hash-line">完整性哈希<br /><span class="mono hash">{{ claimResult.snapshot_hash }}</span></div>
        </div>

        <div class="scope-check" data-testid="scope-check">
          <div><b>课次核对：</b>{{ claimResult.session.code }}｜{{ claimResult.session.round_label }}｜{{ claimResult.session.title }}</div>
          <div><b>培训日期：</b>{{ claimResult.session.held_at }}（{{ claimResult.session.instructor }}）</div>
          <div><b>认证目标：</b>{{ claimResult.target?.label }}</div>
          <div>
            <b>领取范围：</b>{{ claimResult.scope.length }} 人，人员编号：
            <span class="mono">{{ claimResult.scope.map((i) => i.person_no).join('、') }}</span>
          </div>
          <div v-if="claimResult.scope_check.only_selected_round" class="check-ok">✓ 全部成绩属于所选课程轮次，未混入其他轮次或同名人 P-1009</div>
        </div>

        <div class="table-scroll">
          <table class="data-table">
            <thead>
              <tr><th>人员编号</th><th>姓名</th><th>单位</th><th>封包批准成绩</th><th>培训台账当前</th><th>更正对照</th></tr>
            </thead>
            <tbody>
              <tr v-for="item in claimResult.packet.ledger ?? []" :key="item.person_no" :data-testid="`evidence-item-${item.person_no}`">
                <td class="mono">{{ item.person_no }}</td>
                <td><b>{{ item.name }}</b></td>
                <td class="org-cell">{{ claimResult.scope.find((s) => s.person_no === item.person_no)?.org ?? '—' }}</td>
                <td><span class="score-big">{{ item.sealed_score }}</span> <span class="muted small">（封包快照）</span></td>
                <td><span :class="{ 'score-corrected': item.corrected_after_seal }">{{ item.ledger_current_score }}</span></td>
                <td>
                  <span v-if="item.corrected_after_seal" class="badge-correct">培训席后续补登 {{ item.ledger_current_score }}，不改变本证据</span>
                  <span v-else class="badge-ok">与封包一致</span>
                </td>
              </tr>
            </tbody>
          </table>
        </div>

        <div v-if="claimResult.confirmation" class="confirmed-box" data-testid="confirmation-box">
          ✓ 已签认：{{ claimResult.confirmation.actor_name }}（{{ claimResult.confirmation.actor_id }}）于
          {{ claimResult.confirmation.confirmed_at }} 签认，确认编号 <span class="mono">{{ claimResult.confirmation.id }}</span>
        </div>

        <h4 class="sub-title">封包流转记录</h4>
        <ul class="event-list">
          <li v-for="(e, i) in claimResult.packet.events" :key="i">
            <span class="event-at">{{ e.at }}</span> <b>{{ e.kind }}</b> — {{ e.detail }}
          </li>
        </ul>
      </section>
    </template>

    <section class="panel renewal-panel" data-testid="renewal-panel">
      <h3 class="panel-title">③ 换证办理窗口 · 登记一份被确认的课次证据</h3>
      <p class="panel-hint">
        换证单 <b class="mono">{{ boot?.key_numbers.live_renewal_id }}</b>（{{ liveRenewal?.case_no }}）受理补件中。
        一号窗、二号窗分别签入登记同一份已确认证据时，系统只允许一份有效课次证据。
      </p>

      <div v-if="registerFeedback" class="register-feedback" :class="registerFeedback.kind" data-testid="register-feedback">
        <b>{{ registerFeedback.kind === 'ok' ? '登记结果' : `登记被拒绝（${registerFeedback.code}）` }}</b>
        <span>{{ registerFeedback.text }}</span>
      </div>

      <div class="renewal-cards">
        <article
          v-for="renewal in boot?.renewals ?? []"
          :key="renewal.id"
          class="renewal-card"
          :class="{ approved: renewal.status === '已获批' }"
          :data-testid="`renewal-row-${renewal.id}`"
        >
          <div class="renewal-head">
            <div>
              <span class="case-no mono">{{ renewal.case_no }}</span>
              <span class="status-pill" :data-status="renewal.status">{{ renewal.status }}</span>
            </div>
            <button class="link" :data-testid="`view-renewal-${renewal.id}`" type="button" @click="renewalModal = renewal">
              打开换证单详情
            </button>
          </div>
          <div class="renewal-title">{{ renewal.title }}</div>
          <div class="renewal-meta">
            申请人：<b>{{ renewal.person_name }}</b>（{{ renewal.person_no }}）｜认证目标：{{ renewal.target_key }}｜受理：{{ renewal.received_at }}
          </div>

          <div v-if="renewal.evidence" class="evidence-slot" :data-testid="`evidence-slot-${renewal.id}`">
            <template v-if="renewal.evidence.status === '有效'">
              <div class="slot-title">✓ 已登记唯一有效课次证据</div>
              <div class="slot-body">
                领取号 <span class="mono">{{ renewal.evidence.claim_no }}</span>｜课次
                <span class="mono">{{ renewal.evidence.round_id }}</span>｜
                登记窗口：{{ renewal.evidence.registered_by_name }}（{{ renewal.evidence.registered_at }}）
              </div>
              <div class="slot-scores">
                固化成绩：
                <span v-for="item in renewal.evidence.frozen_scope ?? []" :key="item.person_no" class="frozen-score">
                  {{ item.name }} {{ item.score }}分
                </span>
              </div>
            </template>
          </div>
          <div v-else class="evidence-slot empty">尚未登记课次证据（等待认证窗口签认后由办理窗口登记）</div>

          <div v-if="renewal.id === boot?.key_numbers.live_renewal_id && renewal.status !== '已获批'" class="window-actions">
            <button class="btn primary" data-testid="register-window-a" type="button" :disabled="busy" @click="registerAs(renewal.id, 'window-a')">
              一号窗口·王换证 签入登记
            </button>
            <button class="btn primary" data-testid="register-window-b" type="button" :disabled="busy" @click="registerAs(renewal.id, 'window-b')">
              二号窗口·李换证 签入登记
            </button>
            <button class="btn" data-testid="register-current" type="button" :disabled="busy" @click="registerCurrent(renewal.id)">
              以当前账号「{{ currentAccountName }}」登记
            </button>
          </div>
          <div v-else-if="renewal.status === '已获批'" class="window-actions">
            <button class="btn" :data-testid="`old-evidence-${renewal.id}`" type="button" @click="renewalModal = renewal">
              打开当时接收的课次与成绩（冻结快照）
            </button>
          </div>
        </article>
      </div>
    </section>

    <section class="panel accounts-panel">
      <h3 class="panel-title">④ 账号领取权限清单（切换账号验证越权拦截）</h3>
      <div class="table-scroll">
        <table class="data-table">
          <thead><tr><th>账号 ID</th><th>姓名</th><th>角色</th><th>权限</th><th>被授权领取号</th></tr></thead>
          <tbody>
            <tr v-for="account in accounts" :key="account.id" :data-testid="`account-row-${account.id}`">
              <td class="mono">{{ account.id }}</td>
              <td>{{ account.name }}</td>
              <td>{{ account.role }}</td>
              <td>
                <span v-if="account.perms.length">{{ account.perms.join('、') }}</span>
                <span v-else class="deny-text">无任何权限</span>
              </td>
              <td>
                <span v-if="account.claims?.length" class="mono small">
                  <span v-for="claim in account.claims" :key="claim.claim_no" class="grant-chip">
                    {{ claim.claim_no }}（{{ claim.can_confirm ? '调阅+签认' : '仅调阅' }}）
                  </span>
                </span>
                <span v-else class="deny-text">无</span>
              </td>
            </tr>
          </tbody>
        </table>
      </div>
    </section>

    <div v-if="renewalModal" class="modal-backdrop" data-testid="renewal-detail-modal" @click.self="renewalModal = null">
      <div class="modal wide-modal">
        <h3>换证单 {{ renewalModal.case_no }}（{{ renewalModal.status }}）</h3>
        <div class="modal-grid">
          <div><b>办理单 ID：</b><span class="mono">{{ renewalModal.id }}</span></div>
          <div><b>申请人：</b>{{ renewalModal.person_name }}（{{ renewalModal.person_no }}）</div>
          <div class="span-2"><b>事项：</b>{{ renewalModal.title }}</div>
          <div><b>认证目标：</b>{{ renewalModal.target_key }}</div>
          <div><b>受理时间：</b>{{ renewalModal.received_at }}</div>
          <div v-if="renewalModal.approved_at"><b>获批时间：</b>{{ renewalModal.approved_at }}（{{ renewalModal.approver }}）</div>
          <div class="span-2"><b>说明：</b>{{ renewalModal.note }}</div>
        </div>

        <template v-if="renewalModal.evidence">
          <h4>当时接收并固化的课次与成绩（后续补登不能覆盖）</h4>
          <div class="frozen-box" data-testid="frozen-evidence-detail">
            <div>领取号：<span class="mono">{{ renewalModal.evidence.claim_no }}</span>｜证据编号：<span class="mono">{{ renewalModal.evidence.id }}</span></div>
            <div>课次：{{ renewalModal.evidence.frozen_session?.code }}｜{{ renewalModal.evidence.frozen_session?.round_label }}｜{{ renewalModal.evidence.frozen_session?.title }}（{{ renewalModal.evidence.frozen_session?.held_at }}）</div>
            <table class="data-table">
              <thead><tr><th>人员编号</th><th>姓名</th><th>当时成绩</th></tr></thead>
              <tbody>
                <tr v-for="item in renewalModal.evidence.frozen_scope ?? []" :key="item.person_no">
                  <td class="mono">{{ item.person_no }}</td>
                  <td>{{ item.name }}</td>
                  <td><span class="score-big">{{ item.score }}</span></td>
                </tr>
              </tbody>
            </table>
            <div class="muted small">登记：{{ renewalModal.evidence.registered_by_name }} 于 {{ renewalModal.evidence.registered_at }}；快照在登记/获批时冻结。</div>
          </div>
        </template>
        <p v-else class="panel-hint">该换证单尚未登记课次证据。</p>

        <h4>办理流转</h4>
        <ul class="event-list">
          <li v-for="(e, i) in renewalModal.events ?? []" :key="i">
            <span class="event-at">{{ e.at }}</span> <b>{{ e.kind }}</b> — {{ e.detail }}
          </li>
        </ul>

        <div class="page-actions">
          <button class="btn primary" type="button" @click="renewalModal = null">关闭</button>
        </div>
      </div>
    </div>
  </section>
</template>

<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'

import ActorBar from '@/components/ActorBar.vue'
import {
  EvidenceApiError,
  evidenceApi,
  type Bootstrap,
  type EvidenceAccount,
  type Renewal,
} from '@/api/evidence'

type ClaimView = Awaited<ReturnType<typeof evidenceApi.retrieveClaim>>

const boot = ref<Bootstrap | null>(null)
const accounts = ref<EvidenceAccount[]>([])
const actorId = ref('cert-clerk')
const claimInput = ref('LQ-20260912-03')
const claimResult = ref<ClaimView | null>(null)
const banner = ref<{ kind: 'ok' | 'error'; text: string } | null>(null)
const registerFeedback = ref<{ kind: 'ok' | 'error'; text: string; code?: string } | null>(null)
const busy = ref(false)
const renewalModal = ref<Renewal | null>(null)

const quickActors = [
  { id: 'cert-clerk', name: '陈核证', role: '认证窗口' },
  { id: 'window-a', name: '王换证', role: '一号窗' },
  { id: 'window-b', name: '李换证', role: '二号窗' },
  { id: 'no-perm', name: '赵旁观', role: '未授权账号' },
]

const liveRenewal = computed(() => boot.value?.renewals.find((r) => r.id === boot.value?.key_numbers.live_renewal_id) ?? null)
const currentAccountName = computed(() => accounts.value.find((a) => a.id === actorId.value)?.name ?? actorId.value)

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
    if (!claimInput.value) claimInput.value = boot.value.key_numbers.live_claim_no
  } catch (error) {
    showError(error)
  }
}

async function refresh() {
  try {
    const previousModalId = renewalModal.value?.id
    boot.value = await evidenceApi.bootstrap()
    accounts.value = boot.value.accounts
    if (previousModalId) {
      renewalModal.value = boot.value.renewals.find((r) => r.id === previousModalId) ?? null
    }
  } catch (error) {
    showError(error)
  }
}

async function retrieveClaim() {
  const claimNo = claimInput.value.trim()
  if (!claimNo) {
    banner.value = { kind: 'error', text: '请输入下载联上的领取号' }
    return
  }
  busy.value = true
  banner.value = null
  try {
    claimResult.value = await evidenceApi.retrieveClaim(claimNo, actorId.value)
    banner.value = { kind: 'ok', text: claimResult.value.message }
    await refresh()
  } catch (error) {
    claimResult.value = null
    showError(error)
  } finally {
    busy.value = false
  }
}

async function confirmClaim() {
  const claimNo = (claimResult.value?.packet.claim_no || claimInput.value).trim()
  busy.value = true
  banner.value = null
  try {
    const result = await evidenceApi.confirmClaim(claimNo, actorId.value, '认证窗口核对课次与领取范围无误，签认证据')
    banner.value = { kind: 'ok', text: result.message }
    await retrieveClaimSilent(claimNo)
    await refresh()
  } catch (error) {
    showError(error)
  } finally {
    busy.value = false
  }
}

async function retrieveClaimSilent(claimNo: string) {
  try {
    claimResult.value = await evidenceApi.retrieveClaim(claimNo, actorId.value)
  } catch {
    /* 签认后刷新调阅失败不阻断提示 */
  }
}

async function submitSupplement() {
  const claimNo = (claimResult.value?.packet.claim_no || claimInput.value).trim()
  const renewalId = boot.value?.key_numbers.live_renewal_id
  busy.value = true
  banner.value = null
  try {
    const result = await evidenceApi.submitSupplement(claimNo, actorId.value, renewalId, '受理补件：已核对课次与领取范围')
    banner.value = { kind: 'ok', text: result.message }
  } catch (error) {
    showError(error)
  } finally {
    busy.value = false
  }
}

async function registerAs(renewalId: string, actor: string) {
  actorId.value = actor
  await doRegister(renewalId, actor)
}

async function registerCurrent(renewalId: string) {
  await doRegister(renewalId, actorId.value)
}

async function doRegister(renewalId: string, actor: string) {
  const claimNo = (claimResult.value?.packet.claim_no || claimInput.value).trim()
  if (!claimNo) {
    registerFeedback.value = { kind: 'error', code: 'MISSING_CLAIM', text: '请先输入并调阅领取号对应的证据' }
    return
  }
  busy.value = true
  registerFeedback.value = null
  banner.value = null
  try {
    const result = await evidenceApi.registerEvidence(renewalId, actor, { claim_no: claimNo })
    registerFeedback.value = { kind: 'ok', text: result.message }
    banner.value = { kind: 'ok', text: result.message }
    await refresh()
  } catch (error) {
    if (error instanceof EvidenceApiError) {
      registerFeedback.value = { kind: 'error', code: error.code, text: error.message }
      banner.value = { kind: 'error', text: `${error.code}：${error.message}` }
    } else {
      showError(error)
    }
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
  border-radius: 8px; padding: 10px 14px; font-size: 13px; margin: 12px 0; border: 1px solid;
}
.banner.ok { background: #eaf6ee; border-color: #b7dfc4; color: #16502f; }
.banner.error { background: #fdecec; border-color: #f3c2c2; color: #9b1c1c; }
.banner-close { border: none; background: none; font-size: 18px; cursor: pointer; color: inherit; }
.quick-actors { display: flex; align-items: center; gap: 8px; flex-wrap: wrap; margin: 12px 0; }
.quick-label { font-size: 13px; color: var(--muted); }
.btn.small { min-height: 34px; padding: 5px 12px; font-size: 12px; }
.panel { background: #fff; border: 1px solid var(--border); border-radius: 12px; padding: 16px 18px; margin-bottom: 14px; }
.panel-title { margin: 0 0 12px; font-size: 16px; color: #173c32; }
.panel-hint { font-size: 13px; color: var(--muted); line-height: 1.7; margin: 10px 0 0; }
.muted { color: var(--muted); }
.small { font-size: 12px; }
.mono { font-family: "IBM Plex Mono", ui-monospace, monospace; font-size: 12px; }
.claim-form { display: flex; gap: 10px; flex-wrap: wrap; align-items: center; }
.claim-input {
  flex: 1; min-width: 260px; font: 700 16px "IBM Plex Mono", monospace; letter-spacing: 1px;
  border: 1px solid #9eafa4; border-radius: 8px; padding: 11px 14px;
}
.evidence-head { display: flex; justify-content: space-between; gap: 16px; flex-wrap: wrap; align-items: flex-start; }
.claim-no-line { font-size: 14px; display: flex; align-items: center; gap: 10px; flex-wrap: wrap; }
.claim-no { font: 700 22px/1.2 "IBM Plex Mono", monospace; color: #175849; letter-spacing: 1px; }
.hash-line { font-size: 11px; color: var(--muted); text-align: right; max-width: 320px; word-break: break-all; }
.hash { font-size: 11px; }
.status-pill { font-size: 12px; border-radius: 999px; padding: 2px 10px; background: #e6ede7; color: #163e32; border: 1px solid #cfdbd5; white-space: nowrap; }
.status-pill[data-status*="签认"] { background: #dce9cc; }
.status-pill[data-status="已获批"] { background: #d7e8dd; color: #0f5132; }
.scope-check {
  margin: 14px 0; padding: 12px 14px; background: #f4f7f5; border: 1px solid var(--border);
  border-radius: 10px; font-size: 13px; line-height: 2; color: #344e40;
}
.check-ok { color: #16502f; font-weight: 600; }
.org-cell { max-width: 200px; font-size: 12px; color: #50665e; }
.score-big { font: 700 18px/1.2 "IBM Plex Mono", monospace; color: #173c32; }
.score-corrected { font: 700 16px "IBM Plex Mono", monospace; color: #b45309; }
.badge-correct { font-size: 11px; background: #fef3c7; color: #92400e; border: 1px solid #f3d488; border-radius: 4px; padding: 1px 6px; white-space: nowrap; }
.badge-ok { font-size: 12px; background: #e6ede7; color: #163e32; border-radius: 4px; padding: 2px 8px; white-space: nowrap; }
.confirmed-box {
  margin-top: 12px; padding: 10px 14px; border-radius: 8px; background: #eaf6ee;
  border: 1px solid #b7dfc4; color: #16502f; font-size: 13px;
}
.sub-title { margin: 16px 0 8px; font-size: 14px; color: #173c32; }
.event-list { list-style: none; margin: 0; padding: 0; font-size: 12px; line-height: 1.9; color: #50665e; }
.event-at { font-family: monospace; color: #7a8a82; margin-right: 6px; }
.register-feedback {
  border-radius: 8px; padding: 10px 14px; font-size: 13px; margin-bottom: 12px;
  display: flex; flex-direction: column; gap: 2px; border: 1px solid;
}
.register-feedback.ok { background: #eaf6ee; border-color: #b7dfc4; color: #16502f; }
.register-feedback.error { background: #fdecec; border-color: #f3c2c2; color: #9b1c1c; }
.renewal-cards { display: grid; grid-template-columns: repeat(auto-fit, minmax(420px, 1fr)); gap: 12px; }
.renewal-card { border: 1px solid var(--border); border-radius: 12px; padding: 14px 16px; background: #fafcfb; display: flex; flex-direction: column; gap: 8px; }
.renewal-card.approved { background: #f3f8f4; border-color: #b7dfc4; }
.renewal-head { display: flex; justify-content: space-between; align-items: center; gap: 10px; }
.renewal-head > div { display: flex; gap: 8px; align-items: center; flex-wrap: wrap; }
.case-no { font-weight: 700; color: #173c32; }
.renewal-title { font-size: 14px; font-weight: 600; }
.renewal-meta { font-size: 12px; color: var(--muted); line-height: 1.7; }
.evidence-slot { border-radius: 8px; padding: 10px 12px; font-size: 13px; line-height: 1.8; }
.evidence-slot:not(.empty) { background: #eaf6ee; border: 1px solid #b7dfc4; color: #16502f; }
.evidence-slot.empty { background: #f4f7f5; border: 1px dashed var(--border); color: var(--muted); }
.slot-title { font-weight: 700; margin-bottom: 2px; }
.slot-scores { margin-top: 4px; }
.frozen-score { display: inline-block; margin-right: 10px; font-family: "IBM Plex Mono", monospace; font-weight: 700; }
.window-actions { display: flex; gap: 8px; flex-wrap: wrap; margin-top: 2px; }
.deny-text { color: #b42318; font-size: 12px; }
.grant-chip { display: inline-block; margin: 2px 6px 2px 0; background: #eef3f0; border: 1px solid var(--border); border-radius: 4px; padding: 1px 7px; }
.wide-modal { width: min(900px, 100%); }
.modal-grid { display: grid; grid-template-columns: 1fr 1fr; gap: 8px 18px; font-size: 13px; margin: 10px 0 14px; }
.modal-grid .span-2 { grid-column: span 2; }
.modal-grid b { color: var(--muted); font-weight: 500; }
.frozen-box { background: #f4f7f5; border: 1px solid var(--border); border-radius: 10px; padding: 12px 14px; font-size: 13px; line-height: 2; }
</style>
