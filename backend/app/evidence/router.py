"""资格成绩封包接口。

主路径按业务域划分（/api/training-evidence、/api/certification-evidence、/api/renewal-evidence），
同时在通用模块前缀下提供等价别名（/api/personnel_train/...、/api/lab_accredit/...），
方便从既有模块页面与脚本按模块语义调用。

身份通过 X-Actor-Id / X-Operator / X-User-Id 请求头、?actor_id= 或请求体 actor_id 传递。
"""
from __future__ import annotations

import json
from urllib.parse import quote

from fastapi import APIRouter, Query, Request
from fastapi.responses import HTMLResponse, JSONResponse, Response
from pydantic import BaseModel, Field

from app.evidence.service import EvidenceError, evidence_service

router = APIRouter(prefix="/api", tags=["资格成绩封包"])


# ── 请求模型 ──────────────────────────────────────────────────────────
class ActorBody(BaseModel):
    actor_id: str | None = None
    remark: str | None = None


class CreatePacketBody(BaseModel):
    actor_id: str | None = None
    target_module: str = "lab_accredit"
    target_entry_id: int = 1
    person_nos: list[str] | None = Field(default=None)


class CorrectGradeBody(BaseModel):
    actor_id: str | None = None
    score: float | str
    note: str | None = None


class ConfirmBody(BaseModel):
    actor_id: str | None = None
    remark: str | None = None


class RetrieveBody(BaseModel):
    claim_no: str
    actor_id: str | None = None


class SupplementBody(BaseModel):
    claim_no: str
    actor_id: str | None = None
    renewal_id: str | None = None
    detail: str | None = None


class RegisterBody(BaseModel):
    actor_id: str | None = None
    claim_no: str | None = None
    confirmation_id: str | None = None


# ── 异常处理 ──────────────────────────────────────────────────────────
async def evidence_error_handler(_request: Request, exc: EvidenceError) -> JSONResponse:
    return JSONResponse(
        status_code=exc.status,
        content={"ok": False, "code": exc.code, "message": exc.message, **exc.extra},
    )


def resolve_actor(request: Request, *explicit: str | None) -> str | None:
    for value in explicit:
        if value and str(value).strip():
            return str(value).strip()
    for header in ("x-actor-id", "x-operator-id", "x-user-id", "x-actor", "x-operator"):
        value = request.headers.get(header)
        if value and value.strip():
            return value.strip()
    auth = request.headers.get("authorization")
    if auth and auth.strip():
        token = auth.strip()
        if token[:7].lower() == "bearer ":
            token = token[7:].strip()
        if token and not token.startswith("ey"):  # 本系统用账号 id 作为轻量身份
            return token
    query_actor = request.query_params.get("actor_id")
    return query_actor.strip() if query_actor and query_actor.strip() else None


def packet_file_headers(claim_no: str, kind: str = "packet", disposition: str = "attachment") -> dict[str, str]:
    if kind == "slip":
        filename = f"成绩封包下载联_{claim_no}.html"
        ascii_name = f"claim-slip_{claim_no}.html"
    else:
        filename = f"认证成绩封包_{claim_no}.json"
        ascii_name = f"grade-packet_{claim_no}.json"
    return {
        "Content-Disposition": f"{disposition}; filename=\"{ascii_name}\"; filename*=UTF-8''{quote(filename)}",
        "Cache-Control": "no-store",
    }


def render_slip_html(packet: dict) -> str:
    scope_rows = "".join(
        f"<tr><td>{item['person_no']}</td><td>{item['name']}</td>"
        f"<td>{item.get('org', '')}</td><td class='score'>{item['score']}</td>"
        f"<td>{item.get('kind', '正式成绩')}</td></tr>"
        for item in packet["scope"]
    )
    session = packet["session"] or {}
    target = packet["target"] or {}
    events = "".join(
        f"<li><span>{e['at']}</span> {e['kind']} — {e['detail']}</li>"
        for e in packet.get("events", [])
    )
    return f"""<!doctype html>
<html lang="zh-CN"><head><meta charset="utf-8"><title>认证成绩封包下载联 {packet['claim_no']}</title>
<style>
body{{font-family:"PingFang SC","Microsoft YaHei",sans-serif;background:#f2f5f0;color:#192e27;margin:0;padding:32px;}}
.slip{{max-width:860px;margin:0 auto;background:#fff;border:1px solid #cfdbd5;border-radius:14px;padding:36px 44px;box-shadow:0 12px 40px rgba(22,62,49,.12);}}
h1{{font-size:26px;margin:0 0 4px;}} .sub{{color:#50665e;font-size:13px;margin-bottom:22px;}}
.claim{{border:2px dashed #175849;border-radius:10px;background:#e6ede7;padding:18px 22px;margin:18px 0;display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:10px;}}
.claim .label{{font-size:14px;color:#344e40;}} .claim .no{{font:700 30px/1.2 "IBM Plex Mono",monospace;letter-spacing:2px;color:#173c32;}}
table{{width:100%;border-collapse:collapse;margin:14px 0;font-size:14px;}}
th,td{{border:1px solid #cfdbd5;padding:9px 10px;text-align:left;}} th{{background:#e6ede7;}}
td.score{{font-weight:700;color:#175849;font-family:monospace;}}
.meta{{display:grid;grid-template-columns:1fr 1fr;gap:6px 24px;font-size:14px;margin:10px 0 18px;}}
.meta div b{{color:#50665e;font-weight:400;margin-right:6px;}}
.notice{{background:#fff7ed;border:1px solid #e7c9a0;border-radius:8px;padding:12px 14px;font-size:13px;color:#7c4a12;margin:16px 0;}}
ul.events{{font-size:12px;color:#50665e;line-height:1.9;padding-left:18px;}}
.foot{{margin-top:26px;border-top:1px solid #cfdbd5;padding-top:14px;font-size:12px;color:#50665e;display:flex;justify-content:space-between;}}
@media print{{body{{background:#fff;padding:0;}} .slip{{box-shadow:none;border:none;}} }}
</style></head><body>
<section class="slip">
  <h1>认证成绩封包 · 下载联</h1>
  <div class="sub">重大动物疫病防控系统 · 人员培训→实验室认证资格证据 · 本联由培训课程成绩批准封包生成</div>
  <div class="claim">
    <div><div class="label">领取号（实验室认证窗口凭此号调阅成绩证明）</div>
    <div class="no">{packet['claim_no']}</div></div>
    <div style="font-size:12px;color:#50665e;text-align:right">封包编号 {packet['id']}<br>完整性哈希 {packet['manifest_hash'][:16]}…</div>
  </div>
  <div class="meta">
    <div><b>课程轮次</b>{session.get('code','')} {session.get('round_label','')}</div>
    <div><b>培训日期</b>{session.get('held_at','')}（{session.get('instructor','')}）</div>
    <div><b>认证目标</b>{target.get('label', packet.get('target_key',''))}</div>
    <div><b>封包状态</b>{packet['status']} · 签发 {packet['issued_at']}（{packet['issued_by_name']}）</div>
  </div>
  <table>
    <thead><tr><th>人员编号</th><th>姓名</th><th>单位</th><th>批准成绩</th><th>成绩类型</th></tr></thead>
    <tbody>{scope_rows}</tbody>
  </table>
  <div class="notice">领取范围仅含所选课程轮次且经批准发给该认证的人员；同名不同编号人员、其他课程轮次成绩不在本封包内，不能相互替代。认证窗口须使用已授权账号输入领取号调阅并签认。</div>
  <ul class="events">{events}</ul>
  <div class="foot"><span>培训经办下载留存：{packet.get('downloaded_at') or '尚未下载'}</span><span>打印本联交实验室认证窗口</span></div>
</section></body></html>"""


# ── 场景总览 / 账号 / 重置 ────────────────────────────────────────────
@router.get("/training-evidence/bootstrap")
def evidence_bootstrap() -> dict:
    return evidence_service.bootstrap()


@router.get("/training-evidence/accounts")
def list_accounts() -> dict:
    return {"ok": True, "accounts": evidence_service.list_accounts()}


@router.post("/training-evidence/reset")
def reset_scenario() -> dict:
    return evidence_service.reset_scenario()


# ── 培训侧：轮次 / 人员 / 更正 ──────────────────────────────────────
@router.get("/training-evidence/rounds")
def list_rounds() -> dict:
    return {"ok": True, "rounds": evidence_service.list_rounds()}


@router.get("/training-evidence/rounds/{round_id}")
def get_round(round_id: str) -> dict:
    return {"ok": True, "round": evidence_service.get_round(round_id)}


@router.get("/training-evidence/people")
def list_people(keyword: str | None = Query(default=None)) -> dict:
    return {"ok": True, "people": evidence_service.list_people(keyword)}


@router.get("/training-evidence/corrections")
def list_corrections() -> dict:
    return {"ok": True, "corrections": evidence_service.list_corrections()}


@router.post("/training-evidence/corrections/{notice_id}/apply")
def apply_correction(notice_id: str, body: ActorBody, request: Request) -> dict:
    actor = resolve_actor(request, body.actor_id)
    return evidence_service.apply_correction(notice_id, actor)


@router.post("/training-evidence/grades/{grade_id}/correct")
def correct_grade(grade_id: str, body: CorrectGradeBody, request: Request) -> dict:
    actor = resolve_actor(request, body.actor_id)
    return evidence_service.correct_grade(grade_id, actor, body.score, body.note)


# ── 培训侧：封包生成 / 列表 / 详情 / 下载 ────────────────────────────
@router.get("/training-evidence/packets")
def list_packets(round_id: str | None = Query(default=None)) -> dict:
    return {"ok": True, "packets": evidence_service.list_packets(round_id)}


@router.post("/training-evidence/rounds/{round_id}/packets")
@router.post("/personnel_train/rounds/{round_id}/packets")
def create_packet(round_id: str, body: CreatePacketBody, request: Request) -> dict:
    actor = resolve_actor(request, body.actor_id)
    return evidence_service.create_packet(
        round_id, actor,
        target_module=body.target_module, target_entry_id=body.target_entry_id,
        person_nos=body.person_nos,
    )


@router.get("/training-evidence/packets/{packet_id}")
def get_packet(packet_id: str) -> dict:
    return {"ok": True, "packet": evidence_service.get_packet(packet_id)}


@router.get("/training-evidence/packets/{packet_id}/download")
def download_packet(
    packet_id: str,
    request: Request,
    actor_id: str | None = Query(default=None),
    format: str = Query(default="json"),
) -> Response:
    actor = resolve_actor(request, actor_id)
    if format in ("slip", "html"):
        evidence_service.record_download(packet_id, actor, via="slip")
        packet = evidence_service.get_packet(packet_id)
        # 下载联在新标签页内联渲染，供窗口核对与打印；用户可在页面内打印/另存。
        return HTMLResponse(
            render_slip_html(packet),
            headers=packet_file_headers(packet["claim_no"], "slip", disposition="inline"),
        )
    envelope = evidence_service.download_envelope(packet_id, actor)
    packet = envelope["packet"]
    content = json.dumps(envelope, ensure_ascii=False, indent=2)
    return Response(
        content=content.encode("utf-8"),
        media_type="application/json; charset=utf-8",
        headers=packet_file_headers(packet["claim_no"], "packet"),
    )


@router.post("/training-evidence/packets/{packet_id}/download")
def mark_packet_downloaded(packet_id: str, body: ActorBody, request: Request) -> dict:
    actor = resolve_actor(request, body.actor_id)
    return evidence_service.record_download(packet_id, actor, via="packet")


# ── 认证窗口侧：领取号调阅 / 签认 / 补件 ─────────────────────────────
@router.get("/certification-evidence/claims/{claim_no}")
@router.get("/lab_accredit/claims/{claim_no}")
def retrieve_claim(claim_no: str, request: Request, actor_id: str | None = Query(default=None)) -> dict:
    actor = resolve_actor(request, actor_id)
    return evidence_service.retrieve_claim(claim_no, actor)


@router.post("/certification-evidence/claims/retrieve")
def retrieve_claim_post(body: RetrieveBody, request: Request) -> dict:
    actor = resolve_actor(request, body.actor_id)
    return evidence_service.retrieve_claim(body.claim_no, actor)


@router.post("/certification-evidence/claims/{claim_no}/confirm")
@router.post("/lab_accredit/claims/{claim_no}/confirm")
def confirm_claim(claim_no: str, body: ConfirmBody, request: Request) -> dict:
    actor = resolve_actor(request, body.actor_id)
    return evidence_service.confirm_claim(claim_no, actor, body.remark)


@router.post("/certification-evidence/supplements")
def submit_supplement(body: SupplementBody, request: Request) -> dict:
    actor = resolve_actor(request, body.actor_id)
    return evidence_service.submit_supplement(
        body.claim_no, actor, renewal_id=body.renewal_id, detail=body.detail)


# ── 换证办理侧：办理单与窗口登记 ─────────────────────────────────────
@router.get("/renewal-evidence/renewals")
def list_renewals() -> dict:
    return {"ok": True, "renewals": evidence_service.list_renewals()}


@router.get("/renewal-evidence/renewals/{renewal_id}")
def get_renewal(renewal_id: str) -> dict:
    return {"ok": True, "renewal": evidence_service.get_renewal(renewal_id)}


@router.post("/renewal-evidence/renewals/{renewal_id}/register")
@router.post("/lab_accredit/renewals/{renewal_id}/evidence")
def register_renewal_evidence(renewal_id: str, body: RegisterBody, request: Request) -> dict:
    actor = resolve_actor(request, body.actor_id)
    return evidence_service.register_renewal_evidence(
        renewal_id, actor, claim_no=body.claim_no, confirmation_id=body.confirmation_id)
