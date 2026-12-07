# 重大动物疫病防控系统

防疫员、检疫员和兽医主管共同管理养殖场免疫接种和疫情排查，记录抗体检测结果和扑杀处置，核验免疫密度后按防控方案启动应急响应。

界面使用 Vue 3 + Vite + TypeScript，服务使用 FastAPI（Python）。
两边各自独立启动，前端 dev server 已关掉自动打开页面，启动后按终端打印的地址手工打开。

## 目录结构

```text
.
├── frontend/                 Vue 3 + Vite + TypeScript 前端
│   ├── src/views/WorkbenchView.vue|tsx  全部模块共享工作台
│   ├── src/data/modules.ts              18个业务模块配置
│   ├── src/api/              统一请求封装
│   └── vite.config.ts        dev server 配置（open: false）
├── backend/                  FastAPI（Python） 后端
│   ├── app/routers/resource.py  通用查询/导出/登记/动作接口
│   ├── app/services/<key>.py    每个模块独立领域逻辑
│   ├── app/services/base.py     共享服务骨架
│   └── app/store.py          内存数据仓库与示例数据
├── .gitignore
└── docker-compose.yml
```

## 启动

### 后端

```bash
cd backend
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
./run.sh
```

健康检查：`curl http://127.0.0.1:8000/api/health`

### 前端

```bash
cd frontend
npm ci
npm run dev
```

前端默认监听 `http://127.0.0.1:5173/`，dev server 不会自动打开浏览器，
需要自己访问。`/api` 由 vite 代理到后端 `http://127.0.0.1:8000`。

## 业务模块

| 模块 | 目录 | 业务对象 | 主要字段 |
| --- | --- | --- | --- |
| 养殖场登记 | `farm_register` | 场户档案 | 场户编号、场户名称、所在区域 |
| 疫苗管理 | `vaccine_manage` | 疫苗档案 | 疫苗名称、疫苗类型、生产厂家 |
| 免疫记录 | `immunity_record` | 免疫档案 | 关联场户、畜种、疫苗名称 |
| 抗体检测 | `antibody_test` | 检测报告 | 关联场户、样品编号、检测病种 |
| 疫情报告 | `outbreak_report` | 疫情档案 | 报告来源、疑似病种、发生场户 |
| 扑杀处置 | `cull_disposal` | 处置档案 | 关联疫情、扑杀畜种、扑杀数量 |
| 疫区划定 | `epidemic_zone` | 疫区档案 | 关联疫情、疫点范围、疫区范围 |
| 检疫监督 | `quarantine_check` | 检疫档案 | 检疫对象、检疫畜种、检疫数量 |
| 消毒灭源 | `disinfect_work` | 消毒记录 | 消毒对象、消毒范围、消毒药剂 |
| 流行病学调查 | `monitor_survey` | 流调档案 | 调查病种、调查区域、调查户数 |
| 应急物资 | `emergency_supply` | 物资档案 | 物资名称、物资类型、数量 |
| 人员培训 | `personnel_train` | 培训记录 | 培训主题、培训对象、培训讲师 |
| 实验室认证 | `lab_accredit` | 认证档案 | 实验室名称、认证项目、认证机构 |
| 信息报送 | `data_reporting` | 报送档案 | 报送单位、报送内容、报送时间 |
| 跨境联防 | `cross_border` | 联防档案 | 联防区域、参与单位、联防措施 |
| 扑杀补偿 | `compensation_fund` | 补偿档案 | 关联疫情、补偿对象、扑杀数量 |
| 风险评估 | `risk_assessment` | 评估报告 | 评估对象、评估病种、风险因素 |
| 年度总结 | `annual_summary` | 总结报告 | 总结年份、免疫密度、疫情次数 |

## 资格成绩封包（培训成绩 → 换证经办证据）

人员培训模块新增「从课程成绩导出认证资格证据」的跨模块闭环，数据与验收剧本内置在
`app/evidence/`（独立 `ev_*` 表，与 18 个通用模块共用同一 SQLite 库但互不影响）：

```text
培训课程轮次成绩 ──批准封包──▶ 认证成绩封包（固化快照 + 领取号 + 下载联）
                                      │ 培训管理员把领取号发给实验室认证窗口
                                      ▼
                         认证窗口凭领取号调阅现存成绩证明（核对课次/领取范围）
                                      │ 授权账号签认证据
                                      ▼
                    换证办理窗口登记「唯一一份被确认的课次证据」
                                      │
                                      ▼
                    已获批换证持有冻结快照，后续补登不覆盖原结论
```

页面入口（左侧导航）：

- 「培训成绩封包」`/training-evidence`：课程轮次与成绩版本、迟到补签更正（90→94）、
  按轮次+认证目标生成/下载封包 JSON 与可打印下载联、封包台账与快照明细。
- 「认证领取调阅」`/certification-evidence`：输入领取号调阅、签认、受理补件、
  一号/二号换证窗口登记、未授权账号越权拦截演示、已获批旧证（86 分）冻结证据查阅、账号权限清单。
- 通用工作台的「人员培训」「实验室认证」页头部也有对应入口按钮。

内置验收数据（`GET /api/training-evidence/bootstrap` 可一次取全）：

| 角色 | 账号 ID | 权限 |
| --- | --- | --- |
| 培训经办 林培 | `train-handler` | 下载封包/下载联、成绩更正 |
| 培训管理员 周训 | `train-admin` | 批准封包、发送领取号、更正补登 |
| 实验室认证窗口经办 陈核证 | `cert-clerk` | 领取号 `LQ-20260912-03` 调阅+签认 |
| 换证一号窗口 王换证 | `window-a` | 换证证据登记 |
| 换证二号窗口 李换证 | `window-b` | 换证证据登记 |
| 未授权账号 赵旁观 | `no-perm` | 无任何领取/办理权限（操作返回 403） |

关键编号与分数：

- 主封包 `PK-2026-R3-01`，领取号 **`LQ-20260912-03`**，所选轮次 `TR-2026-R3`（2026 秋季·禽流感核酸检测）。
- 封包领取范围仅 3 名批准人员：张伟 `P-1001`=**90**、刘敏 `P-1002`=88、赵磊 `P-1003`=92；
  外单位孙浩 `P-1005`（97，未批准发给该认证）被排除。
- 培训席对迟到通知 `CN-2026-R3-01` 并发更正后，张伟台账补登 **94**（版本链 90 正式→94 补登），
  但已封包/已签认快照仍为 90，哈希不变。
- 同名人张伟 `P-1009` 在另一轮 `TR-2026-R4` 得 93；主学员 `P-1001` 同年度另有独立轮次
  `TR-2026-R2`=88，均不进入 R3 封包，不能替代。
- 已获批换证 `RN-2026-0720-02`（单号 `HZ-2026-0720-02`）冻结旧轮 `TR-2026-R1` 张伟 **86** 分证据，
  94 分补登不覆盖该结论；在该单上追加登记返回 `RENEWAL_ALREADY_APPROVED`。
- 本次补件换证单 `RN-2026-1207-01`（`HZ-2026-1207-01`）：`window-a` 登记成功后，
  `window-b` 再登记返回 409 `DUPLICATE_EVIDENCE`，全单仅一份有效课次证据（数据库唯一约束兜底并发）。

身份传递：请求头 `X-Actor-Id: <账号ID>`（也兼容 `X-Operator`/`X-User-Id`、`?actor_id=` 或请求体 `actor_id`）。

主要接口：

```text
GET  /api/training-evidence/bootstrap              场景总览（账号/轮次/封包/换证单/关键编号）
POST /api/training-evidence/reset                  重置为初始场景
GET  /api/training-evidence/rounds                课程轮次
GET  /api/training-evidence/rounds/{id}            轮次成绩、版本链、待更正通知
GET  /api/training-evidence/people?keyword=张伟     人员（同名按人员编号区分）
POST /api/training-evidence/corrections/{id}/apply 应用迟到补签更正（94）
POST /api/training-evidence/grades/{id}/correct    直接登记更正成绩
POST /api/training-evidence/rounds/{round_id}/packets        生成批准封包（别名 /api/personnel_train/rounds/{id}/packets）
GET  /api/training-evidence/packets/{id}/download?format=json|slip  下载封包 JSON / 下载联 HTML
GET  /api/certification-evidence/claims/{claim_no}           授权调阅（别名 /api/lab_accredit/claims/{claim_no}）
POST /api/certification-evidence/claims/{claim_no}/confirm    签认（别名 /api/lab_accredit/claims/{claim_no}/confirm）
POST /api/certification-evidence/supplements                  受理补件核对
GET  /api/renewal-evidence/renewals                           换证办理单列表
GET  /api/renewal-evidence/renewals/{id}                      换证单与冻结证据
POST /api/renewal-evidence/renewals/{id}/register             窗口登记课次证据
                                                              （别名 /api/lab_accredit/renewals/{id}/evidence）
```

业务错误统一返回 `{ ok: false, code, message }`：权限 `403 ACTOR_REQUIRED/ACTOR_UNKNOWN/
PERMISSION_DENIED/CLAIM_NOT_GRANTED/CLAIM_CONFIRM_FORBIDDEN`，资源不存在 `404`，
重复登记 `409 DUPLICATE_EVIDENCE`，已获批单追加 `409 RENEWAL_ALREADY_APPROVED`，
范围越界 `422 SCOPE_PERSON_NOT_APPROVED/PERSON_OUT_OF_SCOPE/TARGET_MISMATCH`。

独立验收脚本（纯标准库，会自行 reset 并跑完整个剧本，含并发双窗口）：

```bash
cd backend
WORKBENCH_DB=/tmp/verify.sqlite3 .venv/bin/uvicorn app.main:app --port 8000 &
python3 scripts/verify_evidence_scenario.py http://127.0.0.1:8000
```

## 约定

- 全部模块共享`frontend/src/views/WorkbenchView.vue|tsx`和一套资源路由。
- 各模块的校验和状态流转位于对应的服务文件中。
- 列表接口统一返回 `{ items, total, page, size }`，动作接口统一返回 `{ ok, message }`。
- 状态流转只允许在 `app/services` 里改，路由层不做业务判断。
