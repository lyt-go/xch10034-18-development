"""封包快照构造与完整性哈希（无领域仓库依赖，供种子与服务共用）。"""
from __future__ import annotations

import hashlib
import json
from typing import Any


def canonical_json(value: Any) -> str:
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def hash_snapshot(snapshot: dict[str, Any]) -> str:
    return hashlib.sha256(canonical_json(snapshot).encode("utf-8")).hexdigest()


def build_packet_snapshot(
    *,
    packet_id: str,
    claim_no: str,
    title: str,
    session: dict[str, Any],
    target_key: str,
    target: dict[str, Any],
    scope: list[dict[str, Any]],
    issued_by_name: str,
    issued_at: str,
) -> dict[str, Any]:
    """构造封包固化快照；之后台账更正不会改写这份快照。"""
    return {
        "packet_id": packet_id,
        "claim_no": claim_no,
        "packet_kind": "approved-certification-grade-packet/v1",
        "title": title,
        "session": session,
        "target_key": target_key,
        "target": target,
        "scope": scope,
        "scope_count": len(scope),
        "issued_by_name": issued_by_name,
        "issued_at": issued_at,
        "sealed_at": issued_at,
    }
