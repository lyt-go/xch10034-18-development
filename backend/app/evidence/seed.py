"""资格成绩封包场景种子数据。

数据严格对应业务验收脚本中的人员与分数：
- 学员「张伟」(P-1001)：旧轮 TR-2026-R1 = 86 分（已用于 2026-07 获批的换证，结论固化）；
  本次所选轮次 TR-2026-R3 = 正式记录 90 分，培训席随后补登更正为 94 分；
  同年度另有独立轮次 TR-2026-R2 = 88 分，不得混入 R3 封包。
- 同名人「张伟」(P-1009，不同人员编号)：在 TR-2026-R4 取得 93 分，
  其另一课成绩不能替代 P-1001 的课次证据。
- TR-2026-R3 中孙浩(P-1005) 97 分但未被批准发给禽流感认证，必须排除在封包领取范围外。
"""
from __future__ import annotations

SEED_VERSION = "evidence-scenario-v1"

# 经办账号与权限。权限码：
#   packet:create   培训管理员：批准并生成成绩封包、发送领取号
#   packet:export   培训经办：从课程页下载封包/下载联留存
#   grade:correct   培训席：课程更正后补登成绩
#   claim:view      认证窗口：凭领取号调阅封包证据
#   claim:confirm   认证窗口：在认证页核对并签认证据、受理补件
#   renewal:register 换证办理窗口：把已确认的课次证据登记进换证办理单
ACCOUNTS = [
    {
        "id": "train-handler",
        "name": "林培",
        "role": "培训经办",
        "org": "县畜牧兽医局培训股",
        "perms": ["packet:export", "grade:correct"],
        "sort": 10,
        "note": "从课程页下载认证成绩封包与下载联留存；培训席可登记课程更正补登",
    },
    {
        "id": "train-admin",
        "name": "周训",
        "role": "培训管理员",
        "org": "省动物疫病防控中心培训科",
        "perms": ["packet:create", "packet:export", "grade:correct"],
        "sort": 20,
        "note": "批准封包、向认证窗口发送领取号、处理迟到的补签更正",
    },
    {
        "id": "cert-clerk",
        "name": "陈核证",
        "role": "实验室认证窗口经办",
        "org": "省农业农村厅实验室认证窗口",
        "perms": ["claim:view", "claim:confirm"],
        "sort": 30,
        "note": "已被授予 LQ-20260912-03 领取权限，可凭下载联领取号调阅并签认",
    },
    {
        "id": "window-a",
        "name": "王换证",
        "role": "换证办理窗口A（一号窗）",
        "org": "政务服务中心换证窗口",
        "perms": ["renewal:register"],
        "sort": 40,
        "note": "换证办理窗口一，可登记课次证据",
    },
    {
        "id": "window-b",
        "name": "李换证",
        "role": "换证办理窗口B（二号窗）",
        "org": "政务服务中心换证窗口",
        "perms": ["renewal:register"],
        "sort": 50,
        "note": "换证办理窗口二，可登记课次证据；同一换证只能生效一份",
    },
    {
        "id": "no-perm",
        "name": "赵旁观",
        "role": "未授予领取权限的账号",
        "org": "外部协作人员",
        "perms": [],
        "sort": 90,
        "note": "未被授予任何领取号权限，拿到链接也不能调阅/签认/提交补件",
    },
]

# 领取号授权：账号 × 领取号。
GRANTS = [
    {
        "actor_id": "cert-clerk",
        "claim_no": "LQ-20260912-03",
        "can_view": 1,
        "can_confirm": 1,
        "granted_by": "train-admin",
        "granted_at": "2026-12-01 10:25:00",
        "note": "培训管理员周训通过领取号通知单授权认证窗口陈核证调阅签认",
    },
    {
        "actor_id": "cert-clerk",
        "claim_no": "LQ-20260418-R1",
        "can_view": 1,
        "can_confirm": 1,
        "granted_by": "train-admin",
        "granted_at": "2026-07-02 15:00:00",
        "note": "旧轮封包领取权限（已办结换证，留存可查）",
    },
]

PEOPLE = [
    {
        "person_no": "P-1001",
        "name": "张伟",
        "id_masked": "3201**********2417",
        "org": "华东区动物疫病预防控制中心实验室",
        "post": "禽流感/口蹄疫检测员",
        "note": "主场景学员；与 P-1009 同名但人员编号、单位均不同",
    },
    {
        "person_no": "P-1002",
        "name": "刘敏",
        "id_masked": "3201**********0826",
        "org": "华东区动物疫病预防控制中心实验室",
        "post": "血清学检测员",
        "note": "R3 封包批准范围人员",
    },
    {
        "person_no": "P-1003",
        "name": "赵磊",
        "id_masked": "3201**********3351",
        "org": "华东区动物疫病预防控制中心实验室",
        "post": "样品采样员",
        "note": "R3 封包批准范围人员",
    },
    {
        "person_no": "P-1005",
        "name": "孙浩",
        "id_masked": "3202**********7740",
        "org": "华东区B县畜牧兽医站（外单位）",
        "post": "基层防疫员",
        "note": "参加 R3 培训但未列入禽流感认证批准发给人员，成绩不得进封包",
    },
    {
        "person_no": "P-1009",
        "name": "张伟",
        "id_masked": "1301**********6623",
        "org": "华北区C县畜牧兽医站",
        "post": "基层防疫员",
        "note": "与 P-1001 同名的另一人；其 R4 成绩不能替代 P-1001 的课次",
    },
]

ROUNDS = [
    {
        "id": "TR-2026-R1",
        "code": "TR-2026-R1",
        "title": "2026年实验室检测人员资格培训（春季轮·口蹄疫血清学）",
        "course": "口蹄疫防控与实验室检测资格培训",
        "round_label": "2026年度第1轮·旧轮",
        "held_at": "2026-04-18",
        "year": 2026,
        "instructor": "马高工（市疫控中心）",
        "hours": "16学时",
        "status": "成绩已归档",
        "note": "学员张伟旧轮 86 分，已用于 HZ-2026-0720-02 口蹄疫认证换证并获批固化",
    },
    {
        "id": "TR-2026-R2",
        "code": "TR-2026-R2",
        "title": "2026年实验室生物安全与质量管理培训（夏季轮）",
        "course": "实验室生物安全与质量管理体系",
        "round_label": "2026年度第2轮·独立轮次",
        "held_at": "2026-07-05",
        "year": 2026,
        "instructor": "韩研究员（中国农科院）",
        "hours": "12学时",
        "status": "已完成",
        "note": "同一人员 P-1001 本年度另一独立课程轮次（88分），不进入 R3 所选封包",
    },
    {
        "id": "TR-2026-R3",
        "code": "TR-2026-R3",
        "title": "2026年禽流感病毒核酸检测资格培训（秋季轮）",
        "course": "禽流感病毒核酸检测(CMA+CNAS)资格培训",
        "round_label": "2026年度第3轮·本次轮次",
        "held_at": "2026-09-12",
        "year": 2026,
        "instructor": "钱教授（省疫控中心）",
        "hours": "24学时",
        "status": "成绩已批准·已封包",
        "note": "本次导出资格证据所选课程轮次；正式记录 90 分，另有迟到的 94 分补登更正",
    },
    {
        "id": "TR-2026-R4",
        "code": "TR-2026-R4",
        "title": "2026年基层防疫员采样与流调技能轮训（第四轮）",
        "course": "采样技术与流行病学调查技能",
        "round_label": "2026年度第4轮",
        "held_at": "2026-10-20",
        "year": 2026,
        "instructor": "卫流调（市疫控中心）",
        "hours": "8学时",
        "status": "已完成",
        "note": "同名人 P-1009（张伟）在此轮取得 93 分，属另一课成绩，不能替代",
    },
]

# 成绩记录：current_score 为培训席当前台账分数；封包快照另存批准时刻分数。
# approved_cert_key 非空且 issue_approved=1 表示该成绩被批准发给对应实验室认证。
GRADES = [
    {
        "id": "G-R1-P1001",
        "round_id": "TR-2026-R1",
        "person_no": "P-1001",
        "score": 86,
        "approved_cert_key": "lab_accredit#2",
        "issue_approved": 1,
        "status": "考核通过·已归档",
        "versions": [
            {"version": 1, "score": 86, "kind": "正式成绩", "note": "考核评分登记",
             "actor_id": "train-admin", "actor_name": "周训", "recorded_at": "2026-04-20 16:30:00"},
        ],
    },
    {
        "id": "G-R2-P1001",
        "round_id": "TR-2026-R2",
        "person_no": "P-1001",
        "score": 88,
        "approved_cert_key": "",
        "issue_approved": 0,
        "status": "考核通过",
        "versions": [
            {"version": 1, "score": 88, "kind": "正式成绩", "note": "生物安全轮考核",
             "actor_id": "train-admin", "actor_name": "周训", "recorded_at": "2026-07-08 11:00:00"},
        ],
    },
    {
        "id": "G-R3-P1001",
        "round_id": "TR-2026-R3",
        "person_no": "P-1001",
        "score": 90,
        "approved_cert_key": "lab_accredit#1",
        "issue_approved": 1,
        "status": "考核通过·已批准",
        "versions": [
            {"version": 1, "score": 90, "kind": "正式成绩", "note": "秋季轮考核评分，封包时批准分数",
             "actor_id": "train-admin", "actor_name": "周训", "recorded_at": "2026-09-15 15:20:00"},
        ],
    },
    {
        "id": "G-R3-P1002",
        "round_id": "TR-2026-R3",
        "person_no": "P-1002",
        "score": 88,
        "approved_cert_key": "lab_accredit#1",
        "issue_approved": 1,
        "status": "考核通过·已批准",
        "versions": [
            {"version": 1, "score": 88, "kind": "正式成绩", "note": "秋季轮考核评分",
             "actor_id": "train-admin", "actor_name": "周训", "recorded_at": "2026-09-15 15:22:00"},
        ],
    },
    {
        "id": "G-R3-P1003",
        "round_id": "TR-2026-R3",
        "person_no": "P-1003",
        "score": 92,
        "approved_cert_key": "lab_accredit#1",
        "issue_approved": 1,
        "status": "考核通过·已批准",
        "versions": [
            {"version": 1, "score": 92, "kind": "正式成绩", "note": "秋季轮考核评分",
             "actor_id": "train-admin", "actor_name": "周训", "recorded_at": "2026-09-15 15:25:00"},
        ],
    },
    {
        "id": "G-R3-P1005",
        "round_id": "TR-2026-R3",
        "person_no": "P-1005",
        "score": 97,
        "approved_cert_key": "",
        "issue_approved": 0,
        "status": "考核通过·未列入认证批准范围",
        "versions": [
            {"version": 1, "score": 97, "kind": "正式成绩", "note": "外单位参训，成绩优秀但不发给该认证",
             "actor_id": "train-admin", "actor_name": "周训", "recorded_at": "2026-09-15 15:30:00"},
        ],
    },
    {
        "id": "G-R4-P1009",
        "round_id": "TR-2026-R4",
        "person_no": "P-1009",
        "score": 93,
        "approved_cert_key": "",
        "issue_approved": 0,
        "status": "考核通过",
        "versions": [
            {"version": 1, "score": 93, "kind": "正式成绩", "note": "同名人员 P-1009 的第四轮成绩",
             "actor_id": "train-handler", "actor_name": "林培", "recorded_at": "2026-10-22 10:00:00"},
        ],
    },
]

# 迟到的课程更正/补签通知：测试中由培训席并发应用，把 G-R3-P1001 补登为 94。
CORRECTIONS = [
    {
        "id": "CN-2026-R3-01",
        "grade_id": "G-R3-P1001",
        "round_id": "TR-2026-R3",
        "person_no": "P-1001",
        "requested_score": 94,
        "original_score": 90,
        "reason": "课程成绩更正：实操复核加分后补签成绩；更正通知迟到，2026-12-07 上午才送达培训席",
        "notice_at": "2026-12-07 09:30:00",
        "status": "待培训席更正登记",
    },
]

# 认证档案目标（对应通用模块 lab_accredit 的种子记录 id）。
TARGETS = {
    "lab_accredit#1": {
        "module": "lab_accredit",
        "entry_id": 1,
        "label": "华东区动物疫病预防控制中心实验室 · 禽流感病毒核酸检测(CMA+CNAS)",
        "project": "禽流感病毒核酸检测(CMA+CNAS)",
        "org": "华东区动物疫病预防控制中心实验室",
    },
    "lab_accredit#2": {
        "module": "lab_accredit",
        "entry_id": 2,
        "label": "华东区动物疫病预防控制中心实验室 · 口蹄疫血清学检测(CMA+CNAS)",
        "project": "口蹄疫血清学检测(CMA+CNAS)",
        "org": "华东区动物疫病预防控制中心实验室",
    },
}

# 已办结换证：旧轮 86 分证据在获批时固化，后续 90/94 补登永不覆盖。
HISTORICAL_RENEWAL = {
    "id": "RN-2026-0720-02",
    "case_no": "HZ-2026-0720-02",
    "person_no": "P-1001",
    "person_name": "张伟",
    "target_key": "lab_accredit#2",
    "title": "实验室资质换证办理（口蹄疫血清学检测）",
    "status": "已获批",
    "received_at": "2026-07-06 09:00:00",
    "approved_at": "2026-07-20 16:00:00",
    "approver": "省农业农村厅兽医处",
    "note": "原换证结论依据旧轮 TR-2026-R1 的 86 分课次证据获批；证据快照已固化",
    "packet_id": "PK-2026-R1-02",
    "claim_no": "LQ-20260418-R1",
    "confirmation_id": "CF-2026-R1-02",
    "evidence_id": "RE-2026-0720-02",
    "registered_by": "window-a",
    "registered_by_name": "王换证",
    "registered_at": "2026-07-06 10:15:00",
    "frozen_round": {
        "round_id": "TR-2026-R1",
        "code": "TR-2026-R1",
        "title": ROUNDS[0]["title"],
        "round_label": ROUNDS[0]["round_label"],
        "held_at": "2026-04-18",
        "instructor": "马高工（市疫控中心）",
    },
    "frozen_items": [
        {"person_no": "P-1001", "name": "张伟", "score": 86, "kind": "正式成绩",
         "round_id": "TR-2026-R1", "claim_no": "LQ-20260418-R1"},
    ],
}

# 本次受理补件的换证办理单：两个办理窗口将分别尝试登记同一份已确认证据。
LIVE_RENEWAL = {
    "id": "RN-2026-1207-01",
    "case_no": "HZ-2026-1207-01",
    "person_no": "P-1001",
    "person_name": "张伟",
    "target_key": "lab_accredit#1",
    "title": "实验室资质换证补件（禽流感病毒核酸检测）",
    "status": "受理补件中",
    "received_at": "2026-12-01 14:00:00",
    "approved_at": "",
    "approver": "",
    "note": "受理补件：凭领取号核对 R3 课次与领取范围；同一换证只登记一份被确认的课次证据",
}

# 本次主封包：R3 + lab_accredit#1，范围只含 3 名批准人员（张伟 90 / 刘敏 88 / 赵磊 92）。
LIVE_PACKET = {
    "id": "PK-2026-R3-01",
    "claim_no": "LQ-20260912-03",
    "round_id": "TR-2026-R3",
    "target_key": "lab_accredit#1",
    "title": "禽流感核酸检测资格认证成绩封包（2026秋季轮）",
    "status": "已批准",
    "issued_by": "train-admin",
    "issued_by_name": "周训",
    "issued_at": "2026-12-01 10:20:00",
    "sent_at": "2026-12-01 10:25:00",
    "downloaded_at": "",
    "downloaded_by": "",
    "viewed_at": "",
    "viewed_by": "",
    "confirmed_at": "",
    "confirmed_by": "",
    "seed_item_scores": {"G-R3-P1001": 90, "G-R3-P1002": 88, "G-R3-P1003": 92},
    "events": [
        {"at": "2026-12-01 10:20:00", "actor_id": "train-admin", "actor_name": "周训",
         "kind": "封包批准生成", "detail": "按课程轮次 TR-2026-R3 与认证目标 lab_accredit#1 生成经过批准的成绩封包"},
        {"at": "2026-12-01 10:25:00", "actor_id": "train-admin", "actor_name": "周训",
         "kind": "领取号发送", "detail": "培训管理员将下载联领取号 LQ-20260912-03 发给实验室认证窗口陈核证并授予领取权限"},
    ],
}

HISTORICAL_PACKET = {
    "id": "PK-2026-R1-02",
    "claim_no": "LQ-20260418-R1",
    "round_id": "TR-2026-R1",
    "target_key": "lab_accredit#2",
    "title": "口蹄疫检测资格认证成绩封包（2026春季轮）",
    "status": "已签认·换证已获批",
    "issued_by": "train-admin",
    "issued_by_name": "周训",
    "issued_at": "2026-07-02 15:00:00",
    "sent_at": "2026-07-02 15:05:00",
    "downloaded_at": "2026-07-03 09:10:00",
    "downloaded_by": "train-handler",
    "viewed_at": "2026-07-06 09:05:00",
    "viewed_by": "cert-clerk",
    "confirmed_at": "2026-07-06 09:20:00",
    "confirmed_by": "cert-clerk",
    "seed_item_scores": {"G-R1-P1001": 86},
    "events": [
        {"at": "2026-07-02 15:00:00", "actor_id": "train-admin", "actor_name": "周训",
         "kind": "封包批准生成", "detail": "R1 旧轮 86 分封包"},
        {"at": "2026-07-03 09:10:00", "actor_id": "train-handler", "actor_name": "林培",
         "kind": "封包下载留存", "detail": "培训经办从课程页下载封包与下载联"},
        {"at": "2026-07-06 09:05:00", "actor_id": "cert-clerk", "actor_name": "陈核证",
         "kind": "认证窗口调阅", "detail": "凭领取号 LQ-20260418-R1 调阅成绩证明"},
        {"at": "2026-07-06 09:20:00", "actor_id": "cert-clerk", "actor_name": "陈核证",
         "kind": "证据签认", "detail": "核对课次与领取范围后签认 86 分课次证据"},
        {"at": "2026-07-06 10:15:00", "actor_id": "window-a", "actor_name": "王换证",
         "kind": "换证证据登记", "detail": "一号窗口将已确认课次证据登记进 HZ-2026-0720-02"},
        {"at": "2026-07-20 16:00:00", "actor_id": "", "actor_name": "省农业农村厅兽医处",
         "kind": "换证获批", "detail": "HZ-2026-0720-02 获批，86 分证据快照固化"},
    ],
}

# 供自测/验收脚本参考的标准操作序列（bootstrap 接口会原样返回）。
CANONICAL_FLOW = [
    "1. 培训经办(train-handler)在课程页对 TR-2026-R3 下载封包 PK-2026-R3-01 / 下载联，领取号 LQ-20260912-03。",
    "2. 认证窗口(cert-clerk)在认证详情页输入领取号 LQ-20260912-03 调阅证据：课次=TR-2026-R3，范围=张伟(P-1001,90)/刘敏(88)/赵磊(92)。",
    "3. 培训席(train-admin)对迟到通知 CN-2026-R3-01 并发更正，张伟补登 94 分；封包快照仍为 90，不受覆盖。",
    "4. cert-clerk 签认领取号证据（绑定封包快照哈希）。",
    "5. 一号窗口(window-a)与二号窗口(window-b)分别对 HZ-2026-1207-01 登记同一份证据：仅第一份有效，第二份被重复登记规则拒绝。",
    "6. 未授权账号(no-perm)凭同一领取号调阅/签认/登记均返回 403。",
    "7. 已获批换证 HZ-2026-0720-02 仍可打开固化的 R1 课次与 86 分成绩，94 分补登不覆盖原结论。",
    "8. 按姓名检索「张伟」可见 P-1001 与 P-1009 两人；P-1009 的 R4(93) 与 P-1001 的 R2(88) 均不在 R3 封包范围。",
]
