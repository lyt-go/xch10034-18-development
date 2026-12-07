"""资格成绩封包领域服务：封包生成、领取授权、调阅签认、更正补登、换证证据登记。

不变量（对应验收场景）：
1. 封包只含所选课程轮次、且被批准发给目标认证的人员；同名人/其他轮次成绩绝不进入快照。
2. 封包快照在批准时刻固化（含哈希），培训席之后的 94 分补登只改培训台账，不改已封包/已签认证据。
3. 每个换证办理单最多一份「有效」课次证据（数据库 UNIQUE + 服务层重复校验），两个窗口并发/先后登记只有一份生效。
4. 领取号调阅与签认必须命中账号×领取号授权；未授权账号一律 403，拿到链接也不能提交补件。
5. 已获批换证持有独立冻结快照（旧轮 86 分），后续任何补登都不覆盖原结论。
"""
from __future__ import annotations

import json
import sqlite3
import uuid
from contextlib import closing
from datetime import datetime
from typing import Any

from app.evidence import seed as scenario_seed
from app.evidence.snapshot import build_packet_snapshot, hash_snapshot  # re-exported for routers
from app.evidence.store import evidence_store


class EvidenceError(Exception):
    def __init__(self, message: str, *, status: int = 400, code: str = "EVIDENCE_ERROR",
                 extra: dict[str, Any] | None = None):
        super().__init__(message)
        self.message = message
        self.status = status
        self.code = code
        self.extra = extra or {}


def now_str() -> str:
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def today_compact() -> str:
    return datetime.now().strftime("%Y%m%d")


class EvidenceService:
    # ── 账号与授权 ──────────────────────────────────────────────────────
    def list_accounts(self) -> list[dict[str, Any]]:
        rows = evidence_store.query_all(
            "SELECT * FROM ev_accounts ORDER BY sort, id"
        )
        grants = evidence_store.query_all("SELECT actor_id, claim_no, can_view, can_confirm FROM ev_grants")
        grant_map: dict[str, list[dict[str, Any]]] = {}
        for grant in grants:
            grant_map.setdefault(grant["actor_id"], []).append({
                "claim_no": grant["claim_no"],
                "can_view": bool(grant["can_view"]),
                "can_confirm": bool(grant["can_confirm"]),
            })
        accounts = []
        for row in rows:
            accounts.append({
                "id": row["id"],
                "name": row["name"],
                "role": row["role"],
                "org": row["org"],
                "perms": json.loads(row["perms"] or "[]"),
                "note": row["note"],
                "claims": grant_map.get(row["id"], []),
            })
        return accounts

    def get_account(self, actor_id: str | None) -> dict[str, Any]:
        if not actor_id or not str(actor_id).strip():
            raise EvidenceError("未提供经办账号身份（请在页面右上角选择账号，或请求头携带 X-Actor-Id）",
                                status=403, code="ACTOR_REQUIRED")
        row = evidence_store.query_one("SELECT * FROM ev_accounts WHERE id=?", (str(actor_id).strip(),))
        if row is None:
            raise EvidenceError(f"账号「{actor_id}」不存在，无法办理", status=403, code="ACTOR_UNKNOWN")
        return {
            "id": row["id"], "name": row["name"], "role": row["role"], "org": row["org"],
            "perms": json.loads(row["perms"] or "[]"), "note": row["note"],
        }

    @staticmethod
    def require_perm(account: dict[str, Any], perm: str) -> None:
        if perm not in account["perms"]:
            raise EvidenceError(
                f"账号「{account['name']}（{account['role']}）」没有「{perm}」权限，操作被拒绝",
                status=403, code="PERMISSION_DENIED",
                extra={"required_perm": perm, "actor_id": account["id"]},
            )

    def require_claim_grant(self, actor_id: str | None, claim_no: str, *, confirm: bool = False) -> dict[str, Any]:
        account = self.get_account(actor_id)
        grant = evidence_store.query_one(
            "SELECT * FROM ev_grants WHERE actor_id=? AND claim_no=?",
            (account["id"], claim_no),
        )
        if grant is None or not grant["can_view"]:
            raise EvidenceError(
                f"账号「{account['name']}」未被授予领取号 {claim_no} 的领取权限；"
                "仅凭别处获得的链接或领取号不能调阅证据",
                status=403, code="CLAIM_NOT_GRANTED",
                extra={"actor_id": account["id"], "claim_no": claim_no},
            )
        if confirm and not grant["can_confirm"]:
            raise EvidenceError(
                f"账号「{account['name']}」对领取号 {claim_no} 只有调阅权限，不能签认/提交补件",
                status=403, code="CLAIM_CONFIRM_FORBIDDEN",
                extra={"actor_id": account["id"], "claim_no": claim_no},
            )
        return {"account": account, "grant": grant}

    # ── 场景总览（供页面与验收脚本发现全部编号） ───────────────────────
    def bootstrap(self) -> dict[str, Any]:
        return {
            "ok": True,
            "seed_version": scenario_seed.SEED_VERSION,
            "today": datetime.now().strftime("%Y-%m-%d"),
            "accounts": self.list_accounts(),
            "targets": scenario_seed.TARGETS,
            "rounds": [self.get_round(row["id"]) for row in evidence_store.query_all("SELECT id FROM ev_rounds ORDER BY held_at")],
            "packets": [self.get_packet(row["id"]) for row in evidence_store.query_all("SELECT id FROM ev_packets ORDER BY issued_at")],
            "renewals": [self.get_renewal(row["id"]) for row in evidence_store.query_all("SELECT id FROM ev_renewals ORDER BY received_at")],
            "corrections": self.list_corrections(),
            "canonical_flow": scenario_seed.CANONICAL_FLOW,
            "key_numbers": {
                "live_claim_no": scenario_seed.LIVE_PACKET["claim_no"],
                "live_packet_id": scenario_seed.LIVE_PACKET["id"],
                "live_round_id": scenario_seed.LIVE_PACKET["round_id"],
                "live_renewal_id": scenario_seed.LIVE_RENEWAL["id"],
                "old_renewal_id": scenario_seed.HISTORICAL_RENEWAL["id"],
                "same_name_person_nos": ["P-1001", "P-1009"],
                "scores": {"old_round": 86, "current_record": 90, "supplement": 94,
                           "other_round_same_person": 88, "same_name_other_course": 93},
            },
        }

    # ── 课程轮次与成绩 ─────────────────────────────────────────────────
    def list_rounds(self) -> list[dict[str, Any]]:
        rounds = evidence_store.query_all("SELECT * FROM ev_rounds ORDER BY held_at")
        result = []
        for row in rounds:
            grades = evidence_store.query_all("SELECT * FROM ev_grades WHERE round_id=? ORDER BY person_no", (row["id"],))
            result.append({
                **row,
                "grade_count": len(grades),
                "approved_count": sum(bool(g["issue_approved"]) for g in grades),
                "scores": [g["current_score"] for g in grades],
            })
        return result

    def get_round(self, round_id: str) -> dict[str, Any]:
        row = evidence_store.query_one("SELECT * FROM ev_rounds WHERE id=?", (round_id,))
        if row is None:
            raise EvidenceError(f"课程轮次 {round_id} 不存在", status=404, code="ROUND_NOT_FOUND")
        grades_rows = evidence_store.query_all(
            "SELECT * FROM ev_grades WHERE round_id=? ORDER BY person_no", (round_id,)
        )
        grades = []
        for grade in grades_rows:
            person = evidence_store.query_one("SELECT * FROM ev_people WHERE person_no=?", (grade["person_no"],))
            versions = evidence_store.query_all(
                "SELECT * FROM ev_grade_versions WHERE grade_id=? ORDER BY version", (grade["id"],)
            )
            notice = evidence_store.query_one(
                "SELECT * FROM ev_corrections WHERE grade_id=? AND status!='已更正登记' ORDER BY notice_at DESC LIMIT 1",
                (grade["id"],),
            )
            grades.append({
                **grade,
                "person_name": person["name"] if person else grade["person_no"],
                "person_id_masked": person["id_masked"] if person else "",
                "person_org": person["org"] if person else "",
                "versions": versions,
                "pending_correction": notice,
            })
        packets = evidence_store.query_all("SELECT id, claim_no, status, target_key FROM ev_packets WHERE round_id=? ORDER BY issued_at", (round_id,))
        return {**row, "grades": grades, "packets": packets}

    def list_people(self, keyword: str | None = None) -> list[dict[str, Any]]:
        rows = evidence_store.query_all("SELECT * FROM ev_people ORDER BY person_no")
        if keyword:
            kw = keyword.strip().casefold()
            rows = [r for r in rows if kw in r["name"].casefold() or kw in r["person_no"].casefold()
                    or kw in (r["org"] or "").casefold()]
        result = []
        for person in rows:
            grades = evidence_store.query_all(
                "SELECT g.*, r.title AS round_title, r.round_label, r.held_at FROM ev_grades g"
                " JOIN ev_rounds r ON r.id=g.round_id WHERE g.person_no=? ORDER BY r.held_at",
                (person["person_no"],),
            )
            result.append({**person, "grades": grades})
        return result

    def list_corrections(self) -> list[dict[str, Any]]:
        rows = evidence_store.query_all("SELECT * FROM ev_corrections ORDER BY notice_at")
        return [dict(row) for row in rows]

    def apply_correction(self, notice_id: str, actor_id: str | None) -> dict[str, Any]:
        account = self.get_account(actor_id)
        self.require_perm(account, "grade:correct")
        notice = evidence_store.query_one("SELECT * FROM ev_corrections WHERE id=?", (notice_id,))
        if notice is None:
            raise EvidenceError(f"补签更正通知 {notice_id} 不存在", status=404, code="CORRECTION_NOT_FOUND")
        if notice["status"] == "已更正登记":
            raise EvidenceError(f"通知 {notice_id} 已完成更正登记，不能重复应用", status=409,
                                code="CORRECTION_APPLIED")
        return self._apply_score_correction(
            grade_id=notice["grade_id"], score=notice["requested_score"],
            note=f"补登更正（迟到通知 {notice_id}）：{notice['reason']}",
            account=account, notice_id=notice_id,
        )

    def correct_grade(self, grade_id: str, actor_id: str | None, score: Any, note: str | None) -> dict[str, Any]:
        account = self.get_account(actor_id)
        self.require_perm(account, "grade:correct")
        try:
            score_value = float(score)
        except (TypeError, ValueError):
            raise EvidenceError("补登成绩必须是 0-100 的数字", status=422, code="BAD_SCORE")
        if not (0 <= score_value <= 100):
            raise EvidenceError("补登成绩必须在 0 到 100 之间", status=422, code="BAD_SCORE")
        grade = evidence_store.query_one("SELECT * FROM ev_grades WHERE id=?", (grade_id,))
        if grade is None:
            raise EvidenceError(f"成绩记录 {grade_id} 不存在", status=404, code="GRADE_NOT_FOUND")
        return self._apply_score_correction(
            grade_id=grade_id, score=score_value,
            note=(note or "培训席课程更正补登").strip(), account=account,
        )

    def _apply_score_correction(self, *, grade_id: str, score: float, note: str,
                                account: dict[str, Any], notice_id: str | None = None) -> dict[str, Any]:
        with evidence_store._lock, closing(evidence_store.connect()) as db, db:
            grade = db.execute("SELECT * FROM ev_grades WHERE id=?", (grade_id,)).fetchone()
            if grade is None:
                raise EvidenceError(f"成绩记录 {grade_id} 不存在", status=404, code="GRADE_NOT_FOUND")
            last_version = db.execute(
                "SELECT COALESCE(MAX(version),0) AS v FROM ev_grade_versions WHERE grade_id=?",
                (grade_id,),
            ).fetchone()["v"]
            at = now_str()
            db.execute(
                "INSERT INTO ev_grade_versions(grade_id,version,score,kind,note,actor_id,actor_name,recorded_at)"
                " VALUES(?,?,?,?,?,?,?,?)",
                (grade_id, last_version + 1, score, "补登更正", note, account["id"], account["name"], at),
            )
            db.execute("UPDATE ev_grades SET current_score=?, status='考核通过·补登已更正' WHERE id=?",
                       (score, grade_id))
            if notice_id:
                db.execute(
                    "UPDATE ev_corrections SET status='已更正登记', applied_at=?, applied_by=? WHERE id=?",
                    (at, account["id"], notice_id),
                )
            person = db.execute("SELECT name FROM ev_people WHERE person_no=?", (grade["person_no"],)).fetchone()
            self._insert_event_db(
                db, at=at, actor=account, packet_id="", claim_no="",
                kind="培训成绩补登更正",
                detail=f"{person['name']}（{grade['person_no']}）{grade['round_id']} 成绩补登为 {score:g} 分；"
                       f"已封包快照与已获批换证快照不受影响。{note}",
            )
        return {"ok": True, "message": f"培训席已完成更正：{grade_id} 补登成绩 {score:g} 分",
                "grade_id": grade_id, "new_score": score, "recorded_at": at}

    # ── 封包 ─────────────────────────────────────────────────────────────
    def list_packets(self, round_id: str | None = None) -> list[dict[str, Any]]:
        if round_id:
            rows = evidence_store.query_all(
                "SELECT id FROM ev_packets WHERE round_id=? ORDER BY issued_at", (round_id,))
        else:
            rows = evidence_store.query_all("SELECT id FROM ev_packets ORDER BY issued_at")
        return [self.get_packet(row["id"]) for row in rows]

    def get_packet(self, packet_id: str) -> dict[str, Any]:
        row = evidence_store.query_one("SELECT * FROM ev_packets WHERE id=?", (packet_id,))
        if row is None:
            raise EvidenceError(f"成绩封包 {packet_id} 不存在", status=404, code="PACKET_NOT_FOUND")
        return self._serialize_packet(row)

    def get_packet_by_claim(self, claim_no: str) -> dict[str, Any]:
        row = evidence_store.query_one("SELECT * FROM ev_packets WHERE claim_no=?", (claim_no.strip(),))
        if row is None:
            raise EvidenceError(f"领取号 {claim_no} 不存在或封包已撤回", status=404, code="CLAIM_NOT_FOUND")
        return self._serialize_packet(row)

    def _serialize_packet(self, row: dict[str, Any]) -> dict[str, Any]:
        snapshot = json.loads(row["snapshot"] or "{}")
        events = evidence_store.query_all(
            "SELECT * FROM ev_events WHERE packet_id=? ORDER BY id", (row["id"],))
        confirmation = evidence_store.query_one(
            "SELECT * FROM ev_confirmations WHERE packet_id=?", (row["id"],))
        grants = evidence_store.query_all(
            "SELECT actor_id, can_view, can_confirm FROM ev_grants WHERE claim_no=?", (row["claim_no"],))
        # 附带封包范围内成绩的培训台账最新值与更正轨迹，便于核对“快照 vs 台账”。
        ledger = []
        for item in snapshot.get("scope", []):
            grade = evidence_store.query_one("SELECT * FROM ev_grades WHERE id=?", (item.get("grade_id"),))
            versions = evidence_store.query_all(
                "SELECT version,score,kind,actor_name,recorded_at FROM ev_grade_versions"
                " WHERE grade_id=? ORDER BY version", (item.get("grade_id"),)) if grade else []
            ledger.append({
                "person_no": item["person_no"], "name": item["name"],
                "sealed_score": item["score"],
                "ledger_current_score": grade["current_score"] if grade else item["score"],
                "corrected_after_seal": bool(grade and float(grade["current_score"]) != float(item["score"])),
                "versions": versions,
            })
        return {
            "id": row["id"],
            "claim_no": row["claim_no"],
            "round_id": row["round_id"],
            "target_key": row["target_key"],
            "title": row["title"],
            "status": row["status"],
            "manifest_hash": row["manifest_hash"],
            "snapshot": snapshot,
            "session": snapshot.get("session"),
            "scope": snapshot.get("scope", []),
            "target": snapshot.get("target"),
            "issued_by": row["issued_by"],
            "issued_by_name": row["issued_by_name"],
            "issued_at": row["issued_at"],
            "sent_at": row["sent_at"],
            "downloaded_at": row["downloaded_at"],
            "downloaded_by": row["downloaded_by"],
            "viewed_at": row["viewed_at"],
            "viewed_by": row["viewed_by"],
            "confirmed_at": row["confirmed_at"],
            "confirmed_by": row["confirmed_by"],
            "events": events,
            "confirmation": self._serialize_confirmation(confirmation) if confirmation else None,
            "grants": grants,
            "ledger": ledger,
        }

    @staticmethod
    def _serialize_confirmation(row: dict[str, Any]) -> dict[str, Any]:
        return {
            "id": row["id"], "packet_id": row["packet_id"], "claim_no": row["claim_no"],
            "actor_id": row["actor_id"], "actor_name": row["actor_name"],
            "snapshot_hash": row["snapshot_hash"], "confirmed_at": row["confirmed_at"],
            "remark": row["remark"], "snapshot": json.loads(row["snapshot"] or "{}"),
        }

    def create_packet(self, round_id: str, actor_id: str | None, *,
                      target_module: str, target_entry_id: int,
                      person_nos: list[str] | None = None) -> dict[str, Any]:
        account = self.get_account(actor_id)
        if "packet:create" not in account["perms"] and "packet:export" not in account["perms"]:
            self.require_perm(account, "packet:export")  # 抛出 403
        round_row = evidence_store.query_one("SELECT * FROM ev_rounds WHERE id=?", (round_id,))
        if round_row is None:
            raise EvidenceError(f"课程轮次 {round_id} 不存在", status=404, code="ROUND_NOT_FOUND")
        target_key = f"{target_module}#{int(target_entry_id)}"
        target = scenario_seed.TARGETS.get(target_key)
        if target is None:
            # 允许针对通用模块中其它认证档案生成：用通用记录补一个目标描述。
            from app.services import service_for
            service = service_for(target_module)
            entry = service.get_entry(int(target_entry_id)) if service else None
            if entry is None:
                raise EvidenceError(f"认证目标 {target_key} 不存在", status=404, code="TARGET_NOT_FOUND")
            target = {
                "module": target_module, "entry_id": int(target_entry_id),
                "label": f"{entry.get('实验室名称','')} · {entry.get('认证项目','')}",
                "project": str(entry.get("认证项目", "")), "org": str(entry.get("实验室名称", "")),
            }
        grades = evidence_store.query_all(
            "SELECT * FROM ev_grades WHERE round_id=? AND issue_approved=1 AND approved_cert_key=?",
            (round_id, target_key),
        )
        if person_nos:
            wanted = {str(p).strip() for p in person_nos if str(p).strip()}
            grades = [g for g in grades if g["person_no"] in wanted]
            missing = wanted - {g["person_no"] for g in grades}
            if missing:
                raise EvidenceError(
                    f"人员 {sorted(missing)} 不在该轮次批准发给 {target_key} 的范围内，不能加入封包",
                    status=422, code="SCOPE_PERSON_NOT_APPROVED",
                )
        if not grades:
            raise EvidenceError(
                f"轮次 {round_id} 没有被批准发给认证 {target_key} 的人员成绩，无法生成封包",
                status=422, code="NO_APPROVED_SCOPE",
            )
        scope: list[dict[str, Any]] = []
        for grade in sorted(grades, key=lambda g: g["person_no"]):
            person = evidence_store.query_one("SELECT * FROM ev_people WHERE person_no=?", (grade["person_no"],))
            scope.append({
                "person_no": grade["person_no"],
                "name": person["name"] if person else grade["person_no"],
                "id_masked": person["id_masked"] if person else "",
                "org": person["org"] if person else "",
                "score": grade["current_score"],
                "kind": "正式成绩",
                "grade_id": grade["id"],
                "round_id": round_id,
            })
        seq = self._next_claim_seq(today_compact())
        claim_no = f"LQ-{today_compact()}-{seq:02d}"
        packet_id = f"PK-{today_compact()}-{uuid.uuid4().hex[:6].upper()}"
        at = now_str()
        session = {
            "round_id": round_row["id"], "code": round_row["code"], "title": round_row["title"],
            "course": round_row["course"], "round_label": round_row["round_label"],
            "held_at": round_row["held_at"], "instructor": round_row["instructor"],
            "hours": round_row["hours"],
        }
        snapshot = build_packet_snapshot(
            packet_id=packet_id, claim_no=claim_no,
            title=f"{target['project']}认证成绩封包（{round_row['round_label']}）",
            session=session, target_key=target_key, target=target, scope=scope,
            issued_by_name=account["name"], issued_at=at,
        )
        manifest_hash = hash_snapshot(snapshot)
        with evidence_store._lock, closing(evidence_store.connect()) as db, db:
            db.execute(
                "INSERT INTO ev_packets(id,claim_no,round_id,target_key,title,status,manifest_hash,snapshot,"
                "issued_by,issued_by_name,issued_at,sent_at) VALUES(?,?,?,?,?,?,?,?,?,?,?,?)",
                (packet_id, claim_no, round_id, target_key, snapshot["title"], "已批准", manifest_hash,
                 json.dumps(snapshot, ensure_ascii=False), account["id"], account["name"], at, at),
            )
            # 标准认证窗口经办人默认获得该领取号权限，保证线下送达后可调阅。
            db.execute(
                "INSERT OR IGNORE INTO ev_grants(actor_id,claim_no,can_view,can_confirm,granted_by,granted_at,note)"
                " VALUES('cert-clerk',?,1,1,?,?, '封包生成时按认证窗口职责授予领取权限')",
                (claim_no, account["id"], at),
            )
            self._insert_event_db(db, at=at, actor=account, packet_id=packet_id, claim_no=claim_no,
                                  kind="封包批准生成",
                                  detail=f"导出 {round_row['code']} 轮次资格证据，领取范围 {len(scope)} 人")
            self._insert_event_db(db, at=at, actor=account, packet_id=packet_id, claim_no=claim_no,
                                  kind="领取号发送", detail=f"领取号 {claim_no} 已随下载联送达实验室认证窗口")
        packet = self.get_packet(packet_id)
        return {"ok": True, "message": f"已生成经过批准的认证成绩封包，领取号 {claim_no}",
                "packet": packet, "claim_no": claim_no}

    def _next_claim_seq(self, day: str) -> int:
        prefix = f"LQ-{day}-%"
        rows = evidence_store.query_all("SELECT claim_no FROM ev_packets WHERE claim_no LIKE ?", (prefix,))
        return len(rows) + 1

    def record_download(self, packet_id: str, actor_id: str | None, *, via: str = "packet") -> dict[str, Any]:
        account = self.get_account(actor_id)
        if "packet:export" not in account["perms"] and "packet:create" not in account["perms"]:
            self.require_perm(account, "packet:export")
        packet = self.get_packet(packet_id)
        at = now_str()
        with evidence_store._lock, closing(evidence_store.connect()) as db, db:
            db.execute("UPDATE ev_packets SET downloaded_at=COALESCE(NULLIF(downloaded_at,''),?), downloaded_by=? WHERE id=?",
                       (at, account["id"], packet_id))
            self._insert_event_db(db, at=at, actor=account, packet_id=packet_id,
                                  claim_no=packet["claim_no"], kind="封包下载留存",
                                  detail=f"培训经办从课程页下载{'下载联' if via == 'slip' else '认证成绩封包'}留存")
        return {"ok": True, "message": "封包已下载留存", "packet_id": packet_id, "claim_no": packet["claim_no"]}

    def download_envelope(self, packet_id: str, actor_id: str | None) -> dict[str, Any]:
        """下载的封包文件内容（JSON 信封）；下载动作同时留痕。"""
        result = self.record_download(packet_id, actor_id, via="packet")
        packet = self.get_packet(packet_id)
        return {
            "format": "qualification-grade-packet/v1",
            "downloaded_at": now_str(),
            "download_log": result["message"],
            "packet": packet,
            "sealed_snapshot": packet["snapshot"],
            "integrity": {"algorithm": "sha256", "manifest_hash": packet["manifest_hash"],
                          "matches": hash_snapshot(packet["snapshot"]) == packet["manifest_hash"]},
        }

    # ── 认证窗口：领取号调阅 / 签认 / 补件受理 ─────────────────────────
    def retrieve_claim(self, claim_no: str, actor_id: str | None) -> dict[str, Any]:
        claim = claim_no.strip()
        packet = self.get_packet_by_claim(claim)  # 先确认领取号存在 → 404
        auth = self.require_claim_grant(actor_id, claim, confirm=False)
        account = auth["account"]
        at = now_str()
        with evidence_store._lock, closing(evidence_store.connect()) as db, db:
            db.execute("UPDATE ev_packets SET viewed_at=COALESCE(NULLIF(viewed_at,''),?), viewed_by=? WHERE id=?",
                       (at, account["id"], packet["id"]))
            if packet["status"] == "已批准":
                db.execute("UPDATE ev_packets SET status='已调阅' WHERE id=?", (packet["id"],))
            self._insert_event_db(db, at=at, actor=account, packet_id=packet["id"],
                                  claim_no=packet["claim_no"], kind="认证窗口调阅",
                                  detail=f"凭下载联领取号调阅现存成绩证明；核对课次 {packet['session']['code']}、"
                                         f"领取范围 {len(packet['scope'])} 人")
        packet = self.get_packet(packet["id"])
        return {
            "ok": True,
            "message": f"已凭领取号 {packet['claim_no']} 调阅封包证据（显示封包批准时刻的固化成绩）",
            "actor": {"id": account["id"], "name": account["name"], "role": account["role"]},
            "packet": packet,
            "session": packet["session"],
            "scope": packet["scope"],
            "target": packet["target"],
            "snapshot_hash": packet["manifest_hash"],
            "confirmation": packet["confirmation"],
            "scope_check": self._scope_check(packet),
        }

    @staticmethod
    def _scope_check(packet: dict[str, Any]) -> dict[str, Any]:
        session = packet.get("session") or {}
        scope = packet.get("scope") or []
        return {
            "round_id": session.get("round_id"),
            "round_code": session.get("code"),
            "round_label": session.get("round_label"),
            "held_at": session.get("held_at"),
            "scope_count": len(scope),
            "person_nos": [item["person_no"] for item in scope],
            "names": [item["name"] for item in scope],
            "only_selected_round": all(item.get("round_id") == session.get("round_id") for item in scope),
            "same_name_distinguish": "范围按人员编号 P- 区分同名，不按姓名合并",
        }

    def confirm_claim(self, claim_no: str, actor_id: str | None, remark: str | None = None) -> dict[str, Any]:
        claim = claim_no.strip()
        packet = self.get_packet_by_claim(claim)  # 先确认领取号存在 → 404
        auth = self.require_claim_grant(actor_id, claim, confirm=True)
        account = auth["account"]
        existing = evidence_store.query_one("SELECT * FROM ev_confirmations WHERE packet_id=?", (packet["id"],))
        if existing is not None:
            return {"ok": True, "already_confirmed": True,
                    "message": f"领取号 {claim_no} 的证据已由 {existing['actor_name']} 签认，不重复签认",
                    "confirmation": self._serialize_confirmation(existing), "packet": self.get_packet(packet["id"])}
        at = now_str()
        confirmation_id = f"CF-{packet['id'].removeprefix('PK-')}"
        snapshot = packet["snapshot"]
        snapshot_hash = packet["manifest_hash"]
        with evidence_store._lock, closing(evidence_store.connect()) as db, db:
            db.execute(
                "INSERT INTO ev_confirmations(id,packet_id,claim_no,actor_id,actor_name,snapshot_hash,snapshot,"
                "remark,confirmed_at) VALUES(?,?,?,?,?,?,?,?,?)",
                (confirmation_id, packet["id"], packet["claim_no"], account["id"], account["name"],
                 snapshot_hash, json.dumps(snapshot, ensure_ascii=False),
                 (remark or "核对课次与领取范围无误，签认该课次成绩证据").strip(), at),
            )
            db.execute("UPDATE ev_packets SET status='已签认', confirmed_at=?, confirmed_by=? WHERE id=?",
                       (at, account["id"], packet["id"]))
            self._insert_event_db(db, at=at, actor=account, packet_id=packet["id"],
                                  claim_no=packet["claim_no"], kind="证据签认",
                                  detail=f"认证窗口签认课次证据，快照哈希 {snapshot_hash[:12]}…")
        confirmation = self._serialize_confirmation(
            evidence_store.query_one("SELECT * FROM ev_confirmations WHERE id=?", (confirmation_id,))
        )
        return {"ok": True, "already_confirmed": False,
                "message": f"已在认证页签认领取号 {claim_no} 对应的课次证据",
                "confirmation": confirmation, "packet": self.get_packet(packet["id"])}

    def submit_supplement(self, claim_no: str, actor_id: str | None,
                          renewal_id: str | None = None, detail: str | None = None) -> dict[str, Any]:
        """受理补件：授权窗口核对课次与领取范围后登记一条补件受理记录（不生成换证证据）。"""
        claim = claim_no.strip()
        packet = self.get_packet_by_claim(claim)
        auth = self.require_claim_grant(actor_id, claim, confirm=True)
        account = auth["account"]
        renewal = None
        if renewal_id:
            renewal = self.get_renewal(renewal_id)
            self._validate_packet_for_renewal(packet, renewal)
        at = now_str()
        supplement_id = f"SUP-{uuid.uuid4().hex[:8].upper()}"
        with evidence_store._lock, closing(evidence_store.connect()) as db, db:
            db.execute(
                "INSERT INTO ev_supplements(id,claim_no,packet_id,renewal_id,actor_id,actor_name,"
                "scope_checked,detail,submitted_at) VALUES(?,?,?,?,?,?,?,?,?)",
                (supplement_id, packet["claim_no"], packet["id"], renewal_id or "", account["id"],
                 account["name"], 1, (detail or "受理补件：已核对课次与领取范围").strip(), at),
            )
            self._insert_event_db(db, at=at, actor=account, packet_id=packet["id"],
                                  claim_no=packet["claim_no"], renewal_id=renewal_id or "",
                                  kind="补件受理核对",
                                  detail=f"受理补件并核对课次 {packet['session']['code']}、范围 {len(packet['scope'])} 人"
                                         + (f"；关联换证单 {renewal['case_no']}" if renewal else ""))
        return {"ok": True, "message": "补件已受理，课次与领取范围核对一致",
                "supplement_id": supplement_id, "scope_check": self._scope_check(packet)}

    # ── 换证办理：两个窗口登记课次证据，全局唯一 ────────────────────────
    def list_renewals(self) -> list[dict[str, Any]]:
        rows = evidence_store.query_all("SELECT id FROM ev_renewals ORDER BY received_at")
        return [self.get_renewal(row["id"]) for row in rows]

    def get_renewal(self, renewal_id: str) -> dict[str, Any]:
        row = evidence_store.query_one("SELECT * FROM ev_renewals WHERE id=?", (renewal_id,))
        if row is None:
            raise EvidenceError(f"换证办理单 {renewal_id} 不存在", status=404, code="RENEWAL_NOT_FOUND")
        evidence_row = evidence_store.query_one(
            "SELECT * FROM ev_renewal_evidence WHERE renewal_id=?", (renewal_id,))
        events = evidence_store.query_all(
            "SELECT * FROM ev_events WHERE renewal_id=? ORDER BY id", (renewal_id,))
        supplements = evidence_store.query_all(
            "SELECT * FROM ev_supplements WHERE renewal_id=? ORDER BY submitted_at", (renewal_id,))
        return {
            **row,
            "evidence": self._serialize_renewal_evidence(evidence_row) if evidence_row else None,
            "events": events,
            "supplements": supplements,
        }

    @staticmethod
    def _serialize_renewal_evidence(row: dict[str, Any]) -> dict[str, Any]:
        snapshot = json.loads(row["snapshot"] or "{}")
        return {
            "id": row["id"], "renewal_id": row["renewal_id"], "confirmation_id": row["confirmation_id"],
            "packet_id": row["packet_id"], "claim_no": row["claim_no"], "round_id": row["round_id"],
            "person_no": row["person_no"], "snapshot": snapshot,
            "frozen_session": snapshot.get("session"),
            "frozen_scope": snapshot.get("scope"),
            "registered_by": row["registered_by"], "registered_by_name": row["registered_by_name"],
            "registered_at": row["registered_at"], "status": row["status"],
        }

    def register_renewal_evidence(self, renewal_id: str, actor_id: str | None, *,
                                  claim_no: str | None = None,
                                  confirmation_id: str | None = None) -> dict[str, Any]:
        account = self.get_account(actor_id)
        self.require_perm(account, "renewal:register")
        renewal = self.get_renewal(renewal_id)
        if renewal["status"] == "已获批":
            raise EvidenceError(
                f"换证单 {renewal['case_no']} 已获批，当时接收的课次与成绩已固化，"
                "不能再登记新证据或被后续补登覆盖",
                status=409, code="RENEWAL_ALREADY_APPROVED",
                extra={"existing_evidence": renewal.get("evidence")},
            )
        existing = evidence_store.query_one(
            "SELECT * FROM ev_renewal_evidence WHERE renewal_id=?", (renewal_id,))
        if existing is not None:
            ev = self._serialize_renewal_evidence(existing)
            raise EvidenceError(
                f"换证单 {renewal['case_no']} 已登记一份被确认的课次证据"
                f"（领取号 {existing['claim_no']}，课次 {existing['round_id']}，"
                f"登记窗口 {existing['registered_by_name']}）；同一换证只能有一份有效课次证据",
                status=409, code="DUPLICATE_EVIDENCE",
                extra={"existing_evidence": ev, "actor_id": account["id"]},
            )
        # 解析已签认证据：优先 confirmation_id，其次领取号对应的签认。
        confirmation_row = None
        if confirmation_id:
            confirmation_row = evidence_store.query_one(
                "SELECT * FROM ev_confirmations WHERE id=?", (confirmation_id,))
            if confirmation_row is None:
                raise EvidenceError(f"签认记录 {confirmation_id} 不存在", status=404,
                                    code="CONFIRMATION_NOT_FOUND")
        elif claim_no:
            packet = self.get_packet_by_claim(claim_no)
            confirmation_row = evidence_store.query_one(
                "SELECT * FROM ev_confirmations WHERE packet_id=?", (packet["id"],))
            if confirmation_row is None:
                raise EvidenceError(
                    f"领取号 {claim_no} 的证据尚未经认证窗口签认，不能登记为换证课次证据",
                    status=409, code="EVIDENCE_NOT_CONFIRMED")
        else:
            raise EvidenceError("登记课次证据必须提供 claim_no 或 confirmation_id",
                                status=422, code="MISSING_CLAIM")
        confirmation = self._serialize_confirmation(confirmation_row)
        snapshot = confirmation["snapshot"]
        packet_row = evidence_store.query_one("SELECT * FROM ev_packets WHERE id=?",
                                              (confirmation["packet_id"],))
        packet = self._serialize_packet(packet_row)
        self._validate_packet_for_renewal(packet, renewal)
        at = now_str()
        evidence_id = f"RE-{datetime.now().strftime('%Y%m%d')}-{uuid.uuid4().hex[:8].upper()}"
        frozen_snapshot = {
            **snapshot,
            "registered_in_renewal": renewal["case_no"],
            "registered_at": at,
            "registered_by_name": account["name"],
        }
        try:
            with evidence_store._lock, closing(evidence_store.connect()) as db, db:
                db.execute(
                    "INSERT INTO ev_renewal_evidence(id,renewal_id,confirmation_id,packet_id,claim_no,"
                    "round_id,person_no,snapshot,registered_by,registered_by_name,registered_at,status)"
                    " VALUES(?,?,?,?,?,?,?,?,?,?,?,?)",
                    (evidence_id, renewal_id, confirmation["id"], confirmation["packet_id"],
                     confirmation["claim_no"], packet["round_id"], renewal["person_no"],
                     json.dumps(frozen_snapshot, ensure_ascii=False), account["id"], account["name"],
                     at, "有效"),
                )
                self._insert_event_db(db, at=at, actor=account, packet_id=packet["id"],
                                      claim_no=confirmation["claim_no"], renewal_id=renewal_id,
                                      kind="换证证据登记",
                                      detail=f"{account['role']} 将已确认课次证据 "
                                             f"{packet['session']['code']}（领取号 {confirmation['claim_no']}）"
                                             f"登记进 {renewal['case_no']}")
        except sqlite3.IntegrityError as exc:  # 并发兜底：唯一约束保证只有一份有效证据
            raise EvidenceError("该换证单已存在有效课次证据，登记被唯一约束拒绝",
                                status=409, code="DUPLICATE_EVIDENCE") from exc
        saved = self.get_renewal(renewal_id)
        return {"ok": True,
                "message": f"窗口「{account['name']}」已为 {renewal['case_no']} 登记唯一一份有效课次证据",
                "evidence": saved["evidence"], "renewal": saved}

    @staticmethod
    def _validate_packet_for_renewal(packet: dict[str, Any], renewal: dict[str, Any]) -> None:
        if packet["target_key"] != renewal["target_key"]:
            raise EvidenceError(
                f"封包认证目标 {packet['target_key']} 与换证单目标 {renewal['target_key']} 不一致，"
                "不能用该封包办理此换证", status=422, code="TARGET_MISMATCH")
        person_nos = {item["person_no"] for item in packet.get("scope", [])}
        if renewal["person_no"] not in person_nos:
            raise EvidenceError(
                f"封包领取范围 {sorted(person_nos)} 不含换证申请人 {renewal['person_name']}"
                f"（{renewal['person_no']}）；同名人或其他轮次成绩不能替代",
                status=422, code="PERSON_OUT_OF_SCOPE")
        if not all(item.get("round_id") == packet["round_id"] for item in packet.get("scope", [])):
            raise EvidenceError("封包范围混入了其他课程轮次，拒绝登记",
                                status=422, code="ROUND_SCOPE_MIXED")

    # ── 重置 ───────────────────────────────────────────────────────────
    def reset_scenario(self) -> dict[str, Any]:
        evidence_store.reset()
        return {"ok": True, "message": "资格证据场景已重置为初始种子数据", "bootstrap": self.bootstrap()}

    # ── 事件写入小工具 ──────────────────────────────────────────────────
    @staticmethod
    def _insert_event_db(db, *, at: str, actor: dict[str, Any], packet_id: str, claim_no: str,
                         kind: str, detail: str, renewal_id: str = "") -> None:
        db.execute(
            "INSERT INTO ev_events(at,actor_id,actor_name,packet_id,claim_no,renewal_id,kind,detail)"
            " VALUES(?,?,?,?,?,?,?,?)",
            (at, actor.get("id", ""), actor.get("name", ""), packet_id, claim_no,
             renewal_id, kind, detail),
        )


evidence_service = EvidenceService()
