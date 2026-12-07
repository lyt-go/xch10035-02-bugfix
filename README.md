# 古树名木保护管理系统

古树保护工程师、巡护技师和养护专员共同管理古树名木保护信息，记录生长监测数据，制定养护方案后按规程编制保护档案。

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

## 首测评估回执闭环（生长监测 × 古树登记）

古树登记「确认建档」后，跨模块编排会为该树生成一条 `GROW-AUTO-{档案id}` 自动首测记录，
其 `新梢长度=待首次监测`、`监测日期=待排期`，只是待办任务，不是实测数据。
首测评估不再允许一点「提交评估」就直接变成「已评估」，而是走一份持久化的**首测评估回执**
（存储于 `first_assess_applications` 表，服务在 `backend/app/services/first_assessment.py`）：

```text
GROW-AUTO 自动记录（待排期/待首次监测）
   │  巡护员点「提交评估」（幂等，重试返回同一回执）
   ▼
回执 FA{日期}-{序号}：等待实测
   │  同岗补测人员交回同树当天数据（新梢长度 或 胸径CM）
   │  · 数值必须能从「17cm / 17 厘米 / 186.5」解析为正数
   │  · 「待首次监测/待排期」等占位文本拒绝
   │  · 必须是本树已登记记录，邻树记录与自动锚点自身一律拒绝
   ▼
已受理（回执绑定唯一一份真实观测，生长监测行状态镜像为「已受理」）
   │  原发起巡护员 / 接班巡护员确认（再次点「提交评估」或 confirm 接口，幂等）
   ▼
已生效 / 已评估：结论与唯一观测锁定；古树登记侧判定「已办结」
   生效后迟到的测量只进入 late_receipts 留档，绝不替换结论所用测量
```

交班人从古树登记页进入时，每行带 `first_check.verdict`：

- `已办结`：回执已生效并绑定实测，只需查看结论与依据；
- `待接班继续`：回执仍在等待实测/已受理，接班人通过「接班延续」记录到同一回执，
  直接交数/确认，**不会发起第二次评估**。

主要接口（均在通用资源路由之前注册）：

| 方法 | 路径 | 说明 |
| --- | --- | --- |
| POST | `/api/growth_monitor/{id}/actions` `{"action":"提交评估"}` | 首测自动记录上的状态化入口：发起/受理后确认/生效后幂等回放 |
| GET | `/api/first-assess/applications?tree_code=&state=` | 回执列表 |
| GET | `/api/first-assess/applications/{receipt_no}` | 回执详情（含实测依据、结论、流转记录、后到数据） |
| POST | `/api/first-assess/initiate` | 按 `growth_id` 或 `tree_code` 发起（幂等） |
| POST | `/api/first-assess/applications/{no}/evidence` | 交回实测：`value` 直接登记新观测，或 `entry_id` 引用已登记测量 |
| POST | `/api/first-assess/applications/{no}/confirm` | 确认结论生效（缺实测时返回 `ok:false`；重复确认不产生新结论） |
| POST | `/api/first-assess/applications/{no}/handover` | 接班人登记延续同一回执 |
| GET | `/api/first-assess/tree/{tree_code}` | 古树接续视图（登记档案 + 全部回执 + 办结判定） |

此外，普通 `POST /api/growth_monitor`、`POST /api/trunk_measure` 登记真实数值时，
会自动关联本树唯一未办结回执（补录人走常规登记入口也能对上两个入口）。
前端在「生长监测」与「古树登记」页内置 `FirstAssessPanel` 回执工作台、
实测交回表单与回执详情弹窗，关键元素带 `data-testid`（如 `first-assess-panel`、
`action-{id}-提交评估`、`first-evidence-value`、`first-receipt-modal`、
`tree-first-check-{id}`）。回归测试见 `backend/tests/test_first_assessment.py`。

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
| 古树登记 | `tree_register` | 古树档案 | 古树编号、树种名称、树龄估算 |
| 生长监测 | `growth_monitor` | 监测记录 | 监测编号、古树编号、新梢长度 |
| 土壤检测 | `soil_test` | 检测记录 | 检测编号、古树编号、有机质含量 |
| 养护方案 | `conserve_plan` | 养护方案 | 方案编号、古树编号、养护类型 |
| 病虫害防治 | `pest_control` | 防治记录 | 防治编号、古树编号、害虫种类 |
| 空洞探测 | `cavity_detect` | 探测记录 | 探测编号、古树编号、探测方法 |
| 修剪记录 | `pruning_record` | 修剪记录 | 修剪编号、古树编号、修剪部位 |
| 支撑加固 | `support_install` | 加固记录 | 加固编号、古树编号、支撑类型 |
| 根系保护 | `root_protect` | 保护记录 | 记录编号、古树编号、根系裸露 |
| 树干测量 | `trunk_measure` | 测量记录 | 测量编号、古树编号、胸径CM |
| 叶片分析 | `leaf_analysis` | 分析记录 | 分析编号、古树编号、叶片含氮 |
| 灌溉记录 | `irrigation_log` | 灌溉记录 | 灌溉编号、古树编号、灌溉方式 |
| 铭牌管理 | `heritage_sign` | 铭牌档案 | 铭牌编号、古树编号、铭牌材质 |
| 光照条件 | `light_condition` | 光照记录 | 记录编号、古树编号、光照强度 |
| 风险评估 | `risk_assess` | 评估记录 | 评估编号、古树编号、倒伏风险 |
| 施肥方案 | `fertilizer_plan` | 施肥记录 | 施肥编号、古树编号、肥料类型 |
| 周边环境 | `surround_env` | 环境记录 | 记录编号、古树编号、硬化面积 |
| 繁殖培育 | `propagation` | 繁殖记录 | 繁殖编号、母树编号、繁殖方式 |
| 应急救护 | `emergency_rescue` | 救护记录 | 救护编号、古树编号、受灾类型 |
| 保护档案 | `archive_report` | 档案记录 | 档案编号、古树编号、档案类型 |

## 约定

- 全部模块共享`frontend/src/views/WorkbenchView.vue|tsx`和一套资源路由。
- 各模块的校验和状态流转位于对应的服务文件中。
- 列表接口统一返回 `{ items, total, page, size }`，动作接口统一返回 `{ ok, message }`。
- 状态流转只允许在 `app/services` 里改，路由层不做业务判断。
