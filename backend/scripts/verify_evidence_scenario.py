#!/usr/bin/env python3
"""资格成绩封包场景端到端验收（纯标准库）。

用法: python3 verify_evidence_scenario.py [base_url]   # 默认 http://127.0.0.1:8000
会对目标服务执行完整业务剧本并断言所有不变量；失败时退出码非 0。
"""
from __future__ import annotations

import json
import sys
import threading
import urllib.error
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor

BASE = sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:8000"

PASS = 0
FAIL = 0


def check(name: str, cond: bool, detail: str = "") -> None:
    global PASS, FAIL
    if cond:
        PASS += 1
        print(f"  ✅ {name}")
    else:
        FAIL += 1
        print(f"  ❌ {name} {detail}")


def call(method: str, path: str, body=None, actor: str | None = None,
         headers: dict | None = None, raw: bool = False):
    url = BASE + path
    data = None
    hdrs = {"Accept": "application/json"}
    if body is not None:
        data = json.dumps(body, ensure_ascii=False).encode("utf-8")
        hdrs["Content-Type"] = "application/json"
    if actor is not None:
        hdrs["X-Actor-Id"] = actor
    if headers:
        hdrs.update(headers)
    req = urllib.request.Request(url, data=data, headers=hdrs, method=method)
    try:
        with urllib.request.urlopen(req, timeout=20) as resp:
            raw_bytes = resp.read()
            status = resp.status
            ctype = resp.headers.get("Content-Type", "")
    except urllib.error.HTTPError as exc:
        raw_bytes = exc.read()
        status = exc.code
        ctype = exc.headers.get("Content-Type", "") if exc.headers else ""
    if raw:
        return status, raw_bytes, ctype
    text = raw_bytes.decode("utf-8", errors="replace")
    try:
        return status, json.loads(text), ctype
    except json.JSONDecodeError:
        return status, text, ctype


def jcall(method, path, body=None, **kw):
    status, payload, _ = call(method, path, body=body, **kw)
    return status, payload


print(f"== 目标 {BASE} ==")

# 0. 重置为标准场景
st, res = jcall("POST", "/api/training-evidence/reset")
check("reset 场景成功", st == 200 and res.get("ok") is True, f"{st} {res}")

st, boot = jcall("GET", "/api/training-evidence/bootstrap")
kn = boot["key_numbers"]
check("bootstrap 关键编号齐全",
      kn["live_claim_no"] == "LQ-20260912-03" and kn["old_renewal_id"] == "RN-2026-0720-02"
      and kn["live_renewal_id"] == "RN-2026-1207-01", str(kn))

LIVE_CLAIM = kn["live_claim_no"]
LIVE_PKT = kn["live_packet_id"]
LIVE_RN = kn["live_renewal_id"]
OLD_RN = kn["old_renewal_id"]

print("\n-- 1. 未授权账号 / 无身份 的拦截 --")
st, res = jcall("GET", f"/api/certification-evidence/claims/{LIVE_CLAIM}", actor="no-perm")
check("未授权账号调阅领取号 → 403 CLAIM_NOT_GRANTED",
      st == 403 and res.get("code") == "CLAIM_NOT_GRANTED", f"{st} {res}")
st, res = jcall("GET", f"/api/certification-evidence/claims/{LIVE_CLAIM}")
check("不带身份调阅 → 403 ACTOR_REQUIRED", st == 403 and res.get("code") == "ACTOR_REQUIRED", f"{st} {res}")
st, res = jcall("POST", f"/api/certification-evidence/claims/{LIVE_CLAIM}/confirm",
                {"actor_id": "no-perm"})
check("未授权账号签认 → 403", st == 403 and res.get("ok") is False, f"{st} {res}")
st, res = jcall("POST", f"/api/renewal-evidence/renewals/{LIVE_RN}/register",
                {"actor_id": "no-perm", "claim_no": LIVE_CLAIM})
check("无换证权限账号登记证据 → 403 PERMISSION_DENIED",
      st == 403 and res.get("code") == "PERMISSION_DENIED", f"{st} {res}")
st, res = jcall("GET", "/api/certification-evidence/claims/LQ-NO-SUCH-999", actor="cert-clerk")
check("不存在的领取号 → 404 CLAIM_NOT_FOUND", st == 404 and res.get("code") == "CLAIM_NOT_FOUND", f"{st} {res}")

print("\n-- 2. 培训经办从课程页下载封包与下载联 --")
st, env, ctype = call("GET", f"/api/training-evidence/packets/{LIVE_PKT}/download?actor_id=train-handler",
                      raw=True)
check("下载封包 JSON → 200", st == 200 and "application/json" in ctype, f"{st} {ctype}")
envj = json.loads(env.decode("utf-8"))
check("封包完整性哈希自洽", envj["integrity"]["matches"] is True, str(envj["integrity"]))
scope = envj["sealed_snapshot"]["scope"]
check("封包范围恰为 3 名批准人员且分数 90/88/92",
      [(i["person_no"], i["score"]) for i in scope] == [("P-1001", 90), ("P-1002", 88), ("P-1003", 92)],
      str([(i["person_no"], i["score"]) for i in scope]))
st, slip, ctype = call("GET", f"/api/training-evidence/packets/{LIVE_PKT}/download?format=slip&actor_id=train-handler",
                      raw=True)
slip_text = slip.decode("utf-8")
check("下载联 HTML 含领取号/课次/90分/范围",
      st == 200 and LIVE_CLAIM in slip_text and "TR-2026-R3" in slip_text and ">90<" in slip_text
      and "P-1009" not in slip_text and "P-1005" not in slip_text, f"{st}")
st, pkt = jcall("GET", f"/api/training-evidence/packets/{LIVE_PKT}")
check("下载动作留痕（downloaded_by=train-handler）",
      pkt["packet"]["downloaded_by"] == "train-handler" and bool(pkt["packet"]["downloaded_at"]),
      str(pkt["packet"].get("downloaded_by")))

print("\n-- 3. 认证窗口凭领取号在认证页调阅（含模块别名路由与请求头身份） --")
st, rec = jcall("GET", f"/api/lab_accredit/claims/{LIVE_CLAIM}",
                headers={"X-Actor-Id": "cert-clerk"})
check("别名路由 /api/lab_accredit/claims 调阅 → 200", st == 200 and rec.get("ok") is True, f"{st} {rec}")
check("调阅课次为 TR-2026-R3（本次轮次）", rec["session"]["round_id"] == "TR-2026-R3", str(rec["session"]))
check("领取范围核对：仅所选轮次、3 人、不含同名人/未批准者",
      rec["scope_check"]["only_selected_round"] is True
      and set(rec["scope_check"]["person_nos"]) == {"P-1001", "P-1002", "P-1003"}
      and "P-1009" not in rec["scope_check"]["person_nos"]
      and "P-1005" not in rec["scope_check"]["person_nos"], str(rec["scope_check"]))
check("调阅返回快照分数 张伟=90（封包时刻）",
      next(i["score"] for i in rec["scope"] if i["person_no"] == "P-1001") == 90)
st, rec2 = jcall("POST", "/api/certification-evidence/claims/retrieve",
                 {"claim_no": LIVE_CLAIM, "actor_id": "cert-clerk"})
check("POST retrieve 等价接口可用", st == 200 and rec2["packet"]["claim_no"] == LIVE_CLAIM, f"{st}")

print("\n-- 4. 培训席并发更正（迟到的 94 分补登）与调阅竞争 --")
barrier = threading.Barrier(2)
results = {}


def do_correct():
    barrier.wait()
    results["correct"] = jcall("POST", "/api/training-evidence/corrections/CN-2026-R3-01/apply",
                                {"actor_id": "train-admin"})


def do_read():
    barrier.wait()
    results["read_during"] = jcall("GET", f"/api/certification-evidence/claims/{LIVE_CLAIM}",
                                   actor="cert-clerk")


with ThreadPoolExecutor(max_workers=2) as pool:
    f1 = pool.submit(do_correct)
    f2 = pool.submit(do_read)
    f1.result(timeout=30)
    f2.result(timeout=30)

cst, cres = results["correct"]
check("并发更正应用成功 → 补登 94", cst == 200 and cres.get("new_score") == 94, f"{cst} {cres}")
rst, rres = results["read_during"]
check("并发期间调阅仍返回固化快照 90（不被更正改写）",
      rst == 200 and next(i["score"] for i in rres["scope"] if i["person_no"] == "P-1001") == 90,
      f"{rst}")
st, r3 = jcall("GET", "/api/training-evidence/rounds/TR-2026-R3")
g1001 = next(g for g in r3["round"]["grades"] if g["person_no"] == "P-1001")
check("培训台账 P-1001 当前分=94，版本链 90→94(补登更正)",
      g1001["current_score"] == 94 and [(v["version"], v["score"], v["kind"]) for v in g1001["versions"]]
      == [(1, 90, "正式成绩"), (2, 94, "补登更正")], str(g1001["versions"]))
check("迟到通知状态=已更正登记", g1001["pending_correction"] is None)
st, pkt_after = jcall("GET", f"/api/training-evidence/packets/{LIVE_PKT}")
item = next(l for l in pkt_after["packet"]["ledger"] if l["person_no"] == "P-1001")
check("封包台账对照显示 sealed=90 / ledger=94 / corrected_after_seal=True",
      item["sealed_score"] == 90 and item["ledger_current_score"] == 94
      and item["corrected_after_seal"] is True, str(item))
check("封包哈希字段存在且快照含 3 条范围",
      bool(pkt_after["packet"]["manifest_hash"]) and len(pkt_after["packet"]["snapshot"]["scope"]) == 3,
      pkt_after["packet"].get("manifest_hash", ""))
st, env2, _ = call("GET", f"/api/training-evidence/packets/{LIVE_PKT}/download?actor_id=train-handler", raw=True)
env2j = json.loads(env2.decode("utf-8"))
check("更正后再次下载封包，快照内张伟仍为 90 且完整性匹配",
      next(i["score"] for i in env2j["sealed_snapshot"]["scope"] if i["person_no"] == "P-1001") == 90
      and env2j["integrity"]["matches"] is True)
st, res = jcall("POST", "/api/training-evidence/corrections/CN-2026-R3-01/apply",
                {"actor_id": "train-admin"})
check("重复应用同一通知 → 409 CORRECTION_APPLIED", st == 409 and res.get("code") == "CORRECTION_APPLIED", f"{st}")

print("\n-- 5. 认证窗口签认证据 --")
st, conf = jcall("POST", f"/api/certification-evidence/claims/{LIVE_CLAIM}/confirm",
                {"actor_id": "cert-clerk", "remark": "课次与领取范围核对无误"})
check("cert-clerk 签认 → 200 且生成确认记录", st == 200 and conf.get("ok") is True
      and conf["confirmation"]["id"] == "CF-2026-R3-01", f"{st} {conf}")
check("签认绑定快照哈希", conf["confirmation"]["snapshot_hash"] == conf["packet"]["manifest_hash"])
st, conf2 = jcall("POST", f"/api/certification-evidence/claims/{LIVE_CLAIM}/confirm",
                  {"actor_id": "cert-clerk"})
check("重复签认幂等返回 already_confirmed", st == 200 and conf2.get("already_confirmed") is True, f"{st}")
st, res = jcall("POST", "/api/certification-evidence/supplements",
                {"claim_no": LIVE_CLAIM, "actor_id": "cert-clerk", "renewal_id": LIVE_RN,
                 "detail": "受理补件核对"})
check("受理补件（核对课次/范围）→ 200", st == 200 and res.get("ok") is True, f"{st} {res}")
st, res = jcall("POST", "/api/certification-evidence/supplements",
                {"claim_no": LIVE_CLAIM, "actor_id": "no-perm", "renewal_id": LIVE_RN})
check("未授权账号提交补件 → 403", st == 403 and res.get("code") == "CLAIM_NOT_GRANTED", f"{st}")

print("\n-- 6. 两个办理窗口分别登记同一换证单：只有一份有效课次证据 --")
st, reg_a = jcall("POST", f"/api/renewal-evidence/renewals/{LIVE_RN}/register",
                  {"actor_id": "window-a", "claim_no": LIVE_CLAIM})
check("一号窗口 window-a 登记成功", st == 200 and reg_a.get("ok") is True
      and reg_a["evidence"]["status"] == "有效", f"{st} {reg_a}")
evidence_id_a = reg_a["evidence"]["id"]
st, reg_b = jcall("POST", f"/api/renewal-evidence/renewals/{LIVE_RN}/register",
                  {"actor_id": "window-b", "claim_no": LIVE_CLAIM})
check("二号窗口 window-b 重复登记 → 409 DUPLICATE_EVIDENCE",
      st == 409 and reg_b.get("code") == "DUPLICATE_EVIDENCE", f"{st} {reg_b}")
check("冲突回执带回已存在证据（一号窗口登记）",
      reg_b.get("existing_evidence", {}).get("id") == evidence_id_a,
      str(reg_b)[:300])
st, rn = jcall("GET", f"/api/renewal-evidence/renewals/{LIVE_RN}")
evs = [rn["renewal"]["evidence"]] if rn["renewal"]["evidence"] else []
check("换证单上有效课次证据恰好 1 份且来自 window-a",
      len(evs) == 1 and evs[0]["registered_by"] == "window-a"
      and evs[0]["claim_no"] == LIVE_CLAIM and evs[0]["round_id"] == "TR-2026-R3",
      str(rn["renewal"].get("evidence")))
check("登记快照保留签认时 90 分（94 补登未进入）",
      next(i["score"] for i in rn["renewal"]["evidence"]["frozen_scope"] if i["person_no"] == "P-1001") == 90)
st, res = jcall("POST", f"/api/renewal-evidence/renewals/{LIVE_RN}/register",
                {"actor_id": "window-b", "confirmation_id": "CF-2026-R3-01"})
check("用 confirmation_id 再试登记同样被拒", st == 409 and res.get("code") == "DUPLICATE_EVIDENCE", f"{st}")

print("\n-- 7. 已获批旧换证：86 分冻结证据仍可查，补登不覆盖 --")
st, old = jcall("GET", f"/api/renewal-evidence/renewals/{OLD_RN}")
check("旧换证状态=已获批", st == 200 and old["renewal"]["status"] == "已获批", f"{st}")
old_ev = old["renewal"]["evidence"]
check("旧证冻结课次=TR-2026-R1、张伟=86",
      old_ev["frozen_session"]["round_id"] == "TR-2026-R1"
      and [(i["person_no"], i["score"]) for i in old_ev["frozen_scope"]] == [("P-1001", 86)],
      str(old_ev.get("frozen_scope")))
st, old2 = jcall("GET", f"/api/renewal-evidence/renewals/{OLD_RN}", actor="no-perm")
check("未授权账号也可查询已办结旧证（结论公示可查）", st == 200
      and old2["renewal"]["evidence"]["frozen_scope"][0]["score"] == 86, f"{st}")
st, res = jcall("POST", f"/api/renewal-evidence/renewals/{OLD_RN}/register",
                {"actor_id": "window-a", "claim_no": "LQ-20260912-03"})
check("对已获批换证追加登记 → 409 RENEWAL_ALREADY_APPROVED",
      st == 409 and res.get("code") == "RENEWAL_ALREADY_APPROVED", f"{st} {res}")
st, old3 = jcall("GET", f"/api/renewal-evidence/renewals/{OLD_RN}")
check("94 补登后旧证仍是 86（原结论未被覆盖）",
      old3["renewal"]["evidence"]["frozen_scope"][0]["score"] == 86)

print("\n-- 8. 同名人与跨轮次隔离 --")
st, people = jcall("GET", "/api/training-evidence/people?keyword=" + urllib.parse.quote("张伟"))
zw = people["people"]
check("按姓名检索到两个「张伟」且人员编号不同",
      {p["person_no"] for p in zw} == {"P-1001", "P-1009"}, str([(p["person_no"], p["name"], p["org"]) for p in zw]))
p1009 = next(p for p in zw if p["person_no"] == "P-1009")
check("同名人 P-1009 的另一课 R4=93 分",
      any(g["round_id"] == "TR-2026-R4" and g["current_score"] == 93 for g in p1009["grades"]), str(p1009["grades"]))
p1001 = next(p for p in zw if p["person_no"] == "P-1001")
check("主学员 P-1001 名下 R1=86 / R2=88 / R3 当前=94 三轮独立",
      {(g["round_id"], g["current_score"]) for g in p1001["grades"]} >=
      {("TR-2026-R1", 86), ("TR-2026-R2", 88), ("TR-2026-R3", 94)}, str(p1001["grades"]))
st, res = jcall("POST", "/api/training-evidence/rounds/TR-2026-R3/packets",
                {"actor_id": "train-admin", "target_module": "lab_accredit", "target_entry_id": 1,
                 "person_nos": ["P-1009"]})
check("试图把同名人 P-1009 塞进 R3 封包 → 422 SCOPE_PERSON_NOT_APPROVED",
      st == 422 and res.get("code") == "SCOPE_PERSON_NOT_APPROVED", f"{st} {res}")
st, res = jcall("POST", "/api/training-evidence/rounds/TR-2026-R4/packets",
                {"actor_id": "train-admin", "target_module": "lab_accredit", "target_entry_id": 1})
check("R4 没有批准发给禽流感认证的人员 → 422 NO_APPROVED_SCOPE",
      st == 422 and res.get("code") == "NO_APPROVED_SCOPE", f"{st} {res}")
st, res = jcall("POST", "/api/training-evidence/rounds/TR-2026-R3/packets",
                {"actor_id": "no-perm", "target_module": "lab_accredit", "target_entry_id": 1})
check("无培训权限账号生成封包 → 403", st == 403 and res.get("code") == "PERMISSION_DENIED", f"{st}")

print("\n-- 9. 培训经办导出新封包（操作本身可用，且自动授权认证窗口） --")
st, created = jcall("POST", "/api/training-evidence/rounds/TR-2026-R3/packets",
                    {"actor_id": "train-handler", "target_module": "lab_accredit", "target_entry_id": 1})
check("train-handler 可从课程页导出新封包 → 200", st == 200 and created.get("ok") is True, f"{st} {created}")
new_claim = created["claim_no"]
new_pkt = created["packet"]
check("新封包范围仍是 3 名批准人员（快照取当前台账 94？封包在更正后生成→取当前分）",
      {i["person_no"]: i["score"] for i in new_pkt["scope"]} ==
      {"P-1001": 94, "P-1002": 88, "P-1003": 92}, str(new_pkt["scope"]))
st, rec_new = jcall("GET", f"/api/certification-evidence/claims/{new_claim}", actor="cert-clerk")
check("新领取号对 cert-clerk 自动授予调阅权", st == 200 and rec_new["ok"] is True, f"{st} {rec_new}")
st, conf_new = jcall("POST", f"/api/lab_accredit/claims/{new_claim}/confirm",
                     {"actor_id": "cert-clerk"})
check("模块别名签认新封包 → 200", st == 200 and conf_new.get("ok") is True, f"{st} {conf_new}")

print("\n-- 10. 通用模块与概览未受影响 --")
st, health = jcall("GET", "/api/health")
check("健康检查 ok 且模块数=18", st == 200 and health.get("ok") is True and health.get("modules") == 18, f"{st} {health}")
st, lst = jcall("GET", "/api/personnel_train?size=200")
check("通用人员培训列表仍可用（3 条种子）", st == 200 and lst.get("total") == 3, f"{st} total={lst.get('total')}")
st, ov = jcall("GET", "/api/overview")
check("运营概览正常（18 模块）", st == 200 and len(ov.get("modules", [])) == 18, f"{st}")

print("\n-- 11. 并发双窗口同时登记（重置后真并发） --")
jcall("POST", "/api/training-evidence/reset")
jcall("GET", f"/api/certification-evidence/claims/{LIVE_CLAIM}", actor="cert-clerk")
jcall("POST", f"/api/certification-evidence/claims/{LIVE_CLAIM}/confirm", {"actor_id": "cert-clerk"})
concurrent = {}


def register_window(w):
    concurrent[w] = jcall("POST", f"/api/renewal-evidence/renewals/{LIVE_RN}/register",
                          {"actor_id": w, "claim_no": LIVE_CLAIM})


with ThreadPoolExecutor(max_workers=2) as pool:
    fs = [pool.submit(register_window, "window-a"), pool.submit(register_window, "window-b")]
    for f in fs:
        f.result(timeout=30)
statuses = {w: concurrent[w][0] for w in concurrent}
ok_bodies = {w: concurrent[w][1] for w in concurrent}
check("并发登记恰有一个成功(200)、一个冲突(409)",
      sorted(statuses.values()) == [200, 409], str(statuses))
check("冲突方错误码为 DUPLICATE_EVIDENCE",
      any(b.get("code") == "DUPLICATE_EVIDENCE" for b in ok_bodies.values()), str(ok_bodies))
st, rn_final = jcall("GET", f"/api/renewal-evidence/renewals/{LIVE_RN}")
check("并发后换证单仍只有一份有效证据", rn_final["renewal"]["evidence"] is not None
      and rn_final["renewal"]["evidence"]["status"] == "有效", str(rn_final["renewal"].get("evidence")))

print(f"\n==== 结果：{PASS} 通过，{FAIL} 失败 ====")
sys.exit(1 if FAIL else 0)
