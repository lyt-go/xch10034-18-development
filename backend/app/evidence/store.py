"""资格成绩封包的持久化仓库。

与通用模块仓库共用同一个 SQLite 数据库文件（WORKBENCH_DB / runtime/workbench.sqlite3），
但使用独立的 ev_* 表，避免影响 18 个通用模块的 modules 表与概览统计。
所有写事务使用 BEGIN IMMEDIATE；换证证据上的唯一约束保证两个办理窗口并发登记时只有一份生效。
"""
from __future__ import annotations

import json
import sqlite3
import threading
from contextlib import closing
from pathlib import Path
from typing import Any

from app.store import store as workbench_store

from app.evidence import seed as scenario_seed
from app.evidence.snapshot import build_packet_snapshot, hash_snapshot


class EvidenceStore:
    def __init__(self, db_path: Path | str | None = None):
        self.path = Path(db_path) if db_path else workbench_store.path
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self._lock = threading.RLock()
        self._init_tables()
        self.seed_if_empty()

    # ── 连接与建表 ──────────────────────────────────────────────────────
    def connect(self) -> sqlite3.Connection:
        db = sqlite3.connect(self.path, timeout=15)
        db.row_factory = sqlite3.Row
        db.execute("PRAGMA busy_timeout=15000")
        db.execute("PRAGMA foreign_keys=ON")
        return db

    def _init_tables(self) -> None:
        with closing(self.connect()) as db:
            db.executescript(
                """
                CREATE TABLE IF NOT EXISTS ev_meta (
                    key TEXT PRIMARY KEY,
                    value TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS ev_accounts (
                    id TEXT PRIMARY KEY,
                    name TEXT NOT NULL,
                    role TEXT NOT NULL,
                    org TEXT DEFAULT '',
                    perms TEXT NOT NULL DEFAULT '[]',
                    sort INTEGER DEFAULT 100,
                    note TEXT DEFAULT ''
                );
                CREATE TABLE IF NOT EXISTS ev_grants (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    actor_id TEXT NOT NULL,
                    claim_no TEXT NOT NULL,
                    can_view INTEGER NOT NULL DEFAULT 1,
                    can_confirm INTEGER NOT NULL DEFAULT 0,
                    granted_by TEXT DEFAULT '',
                    granted_at TEXT DEFAULT '',
                    note TEXT DEFAULT '',
                    UNIQUE(actor_id, claim_no)
                );
                CREATE TABLE IF NOT EXISTS ev_people (
                    person_no TEXT PRIMARY KEY,
                    name TEXT NOT NULL,
                    id_masked TEXT DEFAULT '',
                    org TEXT DEFAULT '',
                    post TEXT DEFAULT '',
                    note TEXT DEFAULT ''
                );
                CREATE TABLE IF NOT EXISTS ev_rounds (
                    id TEXT PRIMARY KEY,
                    code TEXT NOT NULL,
                    title TEXT NOT NULL,
                    course TEXT DEFAULT '',
                    round_label TEXT DEFAULT '',
                    held_at TEXT DEFAULT '',
                    year INTEGER DEFAULT 0,
                    instructor TEXT DEFAULT '',
                    hours TEXT DEFAULT '',
                    status TEXT DEFAULT '',
                    note TEXT DEFAULT ''
                );
                CREATE TABLE IF NOT EXISTS ev_grades (
                    id TEXT PRIMARY KEY,
                    round_id TEXT NOT NULL,
                    person_no TEXT NOT NULL,
                    current_score REAL NOT NULL,
                    approved_cert_key TEXT DEFAULT '',
                    issue_approved INTEGER NOT NULL DEFAULT 0,
                    status TEXT DEFAULT '',
                    UNIQUE(round_id, person_no)
                );
                CREATE TABLE IF NOT EXISTS ev_grade_versions (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    grade_id TEXT NOT NULL,
                    version INTEGER NOT NULL,
                    score REAL NOT NULL,
                    kind TEXT DEFAULT '正式成绩',
                    note TEXT DEFAULT '',
                    actor_id TEXT DEFAULT '',
                    actor_name TEXT DEFAULT '',
                    recorded_at TEXT DEFAULT '',
                    UNIQUE(grade_id, version)
                );
                CREATE TABLE IF NOT EXISTS ev_corrections (
                    id TEXT PRIMARY KEY,
                    grade_id TEXT NOT NULL,
                    round_id TEXT NOT NULL,
                    person_no TEXT NOT NULL,
                    requested_score REAL NOT NULL,
                    original_score REAL NOT NULL,
                    reason TEXT DEFAULT '',
                    notice_at TEXT DEFAULT '',
                    status TEXT NOT NULL,
                    applied_at TEXT DEFAULT '',
                    applied_by TEXT DEFAULT ''
                );
                CREATE TABLE IF NOT EXISTS ev_packets (
                    id TEXT PRIMARY KEY,
                    claim_no TEXT NOT NULL UNIQUE,
                    round_id TEXT NOT NULL,
                    target_key TEXT NOT NULL,
                    title TEXT DEFAULT '',
                    status TEXT NOT NULL,
                    manifest_hash TEXT DEFAULT '',
                    snapshot TEXT NOT NULL DEFAULT '{}',
                    issued_by TEXT DEFAULT '',
                    issued_by_name TEXT DEFAULT '',
                    issued_at TEXT DEFAULT '',
                    sent_at TEXT DEFAULT '',
                    downloaded_at TEXT DEFAULT '',
                    downloaded_by TEXT DEFAULT '',
                    viewed_at TEXT DEFAULT '',
                    viewed_by TEXT DEFAULT '',
                    confirmed_at TEXT DEFAULT '',
                    confirmed_by TEXT DEFAULT ''
                );
                CREATE TABLE IF NOT EXISTS ev_events (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    at TEXT NOT NULL,
                    actor_id TEXT DEFAULT '',
                    actor_name TEXT DEFAULT '',
                    packet_id TEXT DEFAULT '',
                    claim_no TEXT DEFAULT '',
                    renewal_id TEXT DEFAULT '',
                    kind TEXT NOT NULL,
                    detail TEXT DEFAULT ''
                );
                CREATE TABLE IF NOT EXISTS ev_confirmations (
                    id TEXT PRIMARY KEY,
                    packet_id TEXT NOT NULL UNIQUE,
                    claim_no TEXT NOT NULL,
                    actor_id TEXT NOT NULL,
                    actor_name TEXT DEFAULT '',
                    snapshot_hash TEXT DEFAULT '',
                    snapshot TEXT NOT NULL DEFAULT '{}',
                    remark TEXT DEFAULT '',
                    confirmed_at TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS ev_renewals (
                    id TEXT PRIMARY KEY,
                    case_no TEXT NOT NULL UNIQUE,
                    person_no TEXT NOT NULL,
                    person_name TEXT NOT NULL,
                    target_key TEXT NOT NULL,
                    title TEXT DEFAULT '',
                    status TEXT NOT NULL,
                    received_at TEXT DEFAULT '',
                    approved_at TEXT DEFAULT '',
                    approver TEXT DEFAULT '',
                    note TEXT DEFAULT ''
                );
                CREATE TABLE IF NOT EXISTS ev_renewal_evidence (
                    id TEXT PRIMARY KEY,
                    renewal_id TEXT NOT NULL UNIQUE,
                    confirmation_id TEXT DEFAULT '',
                    packet_id TEXT DEFAULT '',
                    claim_no TEXT DEFAULT '',
                    round_id TEXT DEFAULT '',
                    person_no TEXT DEFAULT '',
                    snapshot TEXT NOT NULL DEFAULT '{}',
                    registered_by TEXT DEFAULT '',
                    registered_by_name TEXT DEFAULT '',
                    registered_at TEXT NOT NULL,
                    status TEXT NOT NULL DEFAULT '有效'
                );
                CREATE TABLE IF NOT EXISTS ev_supplements (
                    id TEXT PRIMARY KEY,
                    claim_no TEXT NOT NULL,
                    packet_id TEXT DEFAULT '',
                    renewal_id TEXT DEFAULT '',
                    actor_id TEXT NOT NULL,
                    actor_name TEXT DEFAULT '',
                    scope_checked INTEGER NOT NULL DEFAULT 1,
                    detail TEXT DEFAULT '',
                    submitted_at TEXT NOT NULL
                );
                """
            )
            db.commit()

    # ── 种子与重置 ──────────────────────────────────────────────────────
    def seed_if_empty(self) -> None:
        with self._lock, closing(self.connect()) as db:
            row = db.execute("SELECT value FROM ev_meta WHERE key='seed_version'").fetchone()
            if row and row["value"] == scenario_seed.SEED_VERSION:
                return
            self._seed(db)
            db.execute(
                "INSERT INTO ev_meta(key, value) VALUES('seed_version', ?) "
                "ON CONFLICT(key) DO UPDATE SET value=excluded.value",
                (scenario_seed.SEED_VERSION,),
            )
            db.commit()

    def reset(self) -> None:
        """清空资格证据子系统并重新写入标准场景（不影响通用模块数据）。"""
        with self._lock, closing(self.connect()) as db:
            tables = [
                "ev_supplements", "ev_renewal_evidence", "ev_confirmations",
                "ev_events", "ev_packets", "ev_corrections", "ev_grade_versions",
                "ev_grades", "ev_rounds", "ev_people", "ev_grants", "ev_accounts",
                "ev_renewals", "ev_meta",
            ]
            for table in tables:
                db.execute(f"DELETE FROM {table}")
            self._seed(db)
            db.execute(
                "INSERT INTO ev_meta(key, value) VALUES('seed_version', ?)",
                (scenario_seed.SEED_VERSION,),
            )
            db.commit()

    def _seed(self, db: sqlite3.Connection) -> None:
        for account in scenario_seed.ACCOUNTS:
            db.execute(
                "INSERT INTO ev_accounts(id,name,role,org,perms,sort,note) VALUES(?,?,?,?,?,?,?)",
                (account["id"], account["name"], account["role"], account.get("org", ""),
                 json.dumps(account["perms"], ensure_ascii=False), account["sort"], account["note"]),
            )
        for grant in scenario_seed.GRANTS:
            db.execute(
                "INSERT INTO ev_grants(actor_id,claim_no,can_view,can_confirm,granted_by,granted_at,note)"
                " VALUES(?,?,?,?,?,?,?)",
                (grant["actor_id"], grant["claim_no"], grant["can_view"], grant["can_confirm"],
                 grant["granted_by"], grant["granted_at"], grant["note"]),
            )
        for person in scenario_seed.PEOPLE:
            db.execute(
                "INSERT INTO ev_people(person_no,name,id_masked,org,post,note) VALUES(?,?,?,?,?,?)",
                (person["person_no"], person["name"], person.get("id_masked", ""),
                 person["org"], person["post"], person["note"]),
            )
        for round_row in scenario_seed.ROUNDS:
            db.execute(
                "INSERT INTO ev_rounds(id,code,title,course,round_label,held_at,year,instructor,hours,status,note)"
                " VALUES(?,?,?,?,?,?,?,?,?,?,?)",
                (round_row["id"], round_row["code"], round_row["title"], round_row["course"],
                 round_row["round_label"], round_row["held_at"], round_row["year"],
                 round_row["instructor"], round_row["hours"], round_row["status"], round_row["note"]),
            )
        for grade in scenario_seed.GRADES:
            db.execute(
                "INSERT INTO ev_grades(id,round_id,person_no,current_score,approved_cert_key,issue_approved,status)"
                " VALUES(?,?,?,?,?,?,?)",
                (grade["id"], grade["round_id"], grade["person_no"], grade["score"],
                 grade.get("approved_cert_key", ""), grade["issue_approved"], grade["status"]),
            )
            for version in grade["versions"]:
                db.execute(
                    "INSERT INTO ev_grade_versions(grade_id,version,score,kind,note,actor_id,actor_name,recorded_at)"
                    " VALUES(?,?,?,?,?,?,?,?)",
                    (grade["id"], version["version"], version["score"], version["kind"],
                     version["note"], version["actor_id"], version["actor_name"], version["recorded_at"]),
                )
        for notice in scenario_seed.CORRECTIONS:
            db.execute(
                "INSERT INTO ev_corrections(id,grade_id,round_id,person_no,requested_score,original_score,"
                "reason,notice_at,status,applied_at,applied_by) VALUES(?,?,?,?,?,?,?,?,?,?,?)",
                (notice["id"], notice["grade_id"], notice["round_id"], notice["person_no"],
                 notice["requested_score"], notice["original_score"], notice["reason"],
                 notice["notice_at"], notice["status"], "", ""),
            )

        # 历史封包及其固化快照（86 分）。
        self._seed_packet(db, scenario_seed.HISTORICAL_PACKET, frozen=True)
        hist = scenario_seed.HISTORICAL_RENEWAL
        db.execute(
            "INSERT INTO ev_renewals(id,case_no,person_no,person_name,target_key,title,status,"
            "received_at,approved_at,approver,note) VALUES(?,?,?,?,?,?,?,?,?,?,?)",
            (hist["id"], hist["case_no"], hist["person_no"], hist["person_name"], hist["target_key"],
             hist["title"], hist["status"], hist["received_at"], hist["approved_at"],
             hist["approver"], hist["note"]),
        )
        frozen_snapshot = {
            "packet_id": hist["packet_id"],
            "claim_no": hist["claim_no"],
            "target": scenario_seed.TARGETS[hist["target_key"]],
            "session": hist["frozen_round"],
            "scope": hist["frozen_items"],
            "sealed_at": hist["registered_at"],
            "seal": "seed-frozen-historical",
        }
        db.execute(
            "INSERT INTO ev_confirmations(id,packet_id,claim_no,actor_id,actor_name,snapshot_hash,snapshot,"
            "remark,confirmed_at) VALUES(?,?,?,?,?,?,?,?,?)",
            (hist["confirmation_id"], hist["packet_id"], hist["claim_no"], "cert-clerk", "陈核证",
             "seed-historical-hash", json.dumps(frozen_snapshot, ensure_ascii=False),
             "旧轮证据签认（已随换证获批固化）", hist["registered_at"]),
        )
        db.execute(
            "INSERT INTO ev_renewal_evidence(id,renewal_id,confirmation_id,packet_id,claim_no,round_id,"
            "person_no,snapshot,registered_by,registered_by_name,registered_at,status)"
            " VALUES(?,?,?,?,?,?,?,?,?,?,?,?)",
            (hist["evidence_id"], hist["id"], hist["confirmation_id"], hist["packet_id"], hist["claim_no"],
             hist["frozen_round"]["round_id"], hist["person_no"],
             json.dumps(frozen_snapshot, ensure_ascii=False), hist["registered_by"],
             hist["registered_by_name"], hist["registered_at"], "有效"),
        )
        for event in scenario_seed.HISTORICAL_PACKET["events"]:
            self._insert_event(db, event, packet_id=hist["packet_id"], claim_no=hist["claim_no"],
                               renewal_id=hist["id"])

        # 本次主封包（R3 / lab_accredit#1，快照 90/88/92）。
        self._seed_packet(db, scenario_seed.LIVE_PACKET, frozen=False)
        live = scenario_seed.LIVE_RENEWAL
        db.execute(
            "INSERT INTO ev_renewals(id,case_no,person_no,person_name,target_key,title,status,"
            "received_at,approved_at,approver,note) VALUES(?,?,?,?,?,?,?,?,?,?,?)",
            (live["id"], live["case_no"], live["person_no"], live["person_name"], live["target_key"],
             live["title"], live["status"], live["received_at"], live["approved_at"],
             live["approver"], live["note"]),
        )
        for event in scenario_seed.LIVE_PACKET["events"]:
            self._insert_event(db, event, packet_id=scenario_seed.LIVE_PACKET["id"],
                               claim_no=scenario_seed.LIVE_PACKET["claim_no"])

    def _seed_packet(self, db: sqlite3.Connection, packet_seed: dict[str, Any], *, frozen: bool) -> None:
        round_row = db.execute(
            "SELECT * FROM ev_rounds WHERE id=?", (packet_seed["round_id"],)
        ).fetchone()
        items: list[dict[str, Any]] = []
        for grade_id, score in packet_seed["seed_item_scores"].items():
            grade = db.execute("SELECT * FROM ev_grades WHERE id=?", (grade_id,)).fetchone()
            person = db.execute(
                "SELECT * FROM ev_people WHERE person_no=?", (grade["person_no"],)
            ).fetchone()
            items.append({
                "person_no": person["person_no"],
                "name": person["name"],
                "id_masked": person["id_masked"],
                "org": person["org"],
                "score": score,
                "kind": "正式成绩",
                "grade_id": grade["id"],
                "round_id": grade["round_id"],
            })
        target = scenario_seed.TARGETS[packet_seed["target_key"]]
        session = {
            "round_id": round_row["id"],
            "code": round_row["code"],
            "title": round_row["title"],
            "course": round_row["course"],
            "round_label": round_row["round_label"],
            "held_at": round_row["held_at"],
            "instructor": round_row["instructor"],
            "hours": round_row["hours"],
        }
        snapshot = build_packet_snapshot(
            packet_id=packet_seed["id"],
            claim_no=packet_seed["claim_no"],
            title=packet_seed["title"],
            session=session,
            target_key=packet_seed["target_key"],
            target=target,
            scope=items,
            issued_by_name=packet_seed["issued_by_name"],
            issued_at=packet_seed["issued_at"],
        )
        manifest_hash = hash_snapshot(snapshot)
        db.execute(
            "INSERT INTO ev_packets(id,claim_no,round_id,target_key,title,status,manifest_hash,snapshot,"
            "issued_by,issued_by_name,issued_at,sent_at,downloaded_at,downloaded_by,viewed_at,viewed_by,"
            "confirmed_at,confirmed_by) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
            (packet_seed["id"], packet_seed["claim_no"], packet_seed["round_id"],
             packet_seed["target_key"], packet_seed["title"], packet_seed["status"], manifest_hash,
             json.dumps(snapshot, ensure_ascii=False), packet_seed["issued_by"],
             packet_seed["issued_by_name"], packet_seed["issued_at"], packet_seed["sent_at"],
             packet_seed.get("downloaded_at", ""), packet_seed.get("downloaded_by", ""),
             packet_seed.get("viewed_at", ""), packet_seed.get("viewed_by", ""),
             packet_seed.get("confirmed_at", ""), packet_seed.get("confirmed_by", "")),
        )

    @staticmethod
    def _insert_event(db: sqlite3.Connection, event: dict[str, Any], *, packet_id: str = "",
                       claim_no: str = "", renewal_id: str = "") -> None:
        db.execute(
            "INSERT INTO ev_events(at,actor_id,actor_name,packet_id,claim_no,renewal_id,kind,detail)"
            " VALUES(?,?,?,?,?,?,?,?)",
            (event["at"], event.get("actor_id", ""), event.get("actor_name", ""),
             packet_id, claim_no, renewal_id, event["kind"], event.get("detail", "")),
        )

    # ── 通用读取辅助 ────────────────────────────────────────────────────
    @staticmethod
    def row_to_dict(row: sqlite3.Row | None) -> dict[str, Any] | None:
        return dict(row) if row is not None else None

    def query_one(self, sql: str, params: tuple[Any, ...] = ()) -> dict[str, Any] | None:
        with closing(self.connect()) as db:
            return self.row_to_dict(db.execute(sql, params).fetchone())

    def query_all(self, sql: str, params: tuple[Any, ...] = ()) -> list[dict[str, Any]]:
        with closing(self.connect()) as db:
            return [dict(row) for row in db.execute(sql, params).fetchall()]

    def transaction(self):
        """返回一个开启 IMMEDIATE 事务的连接上下文（调用方负责 commit/rollback）。"""
        db = self.connect()
        db.execute("BEGIN IMMEDIATE")
        return db


evidence_store = EvidenceStore()
