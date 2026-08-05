# Demo Run #002 — Beta 完整用户旅程验证

- 日期：2026-08-05
- 基线：b7a2589（C-083 Modification Loop）
- 方式：重建干净 workspace（用户裁决选项 B），完整重跑 5 段
- 输入：https://github.com/Friend-Xu/CodeNarrator + 纪录片叙事 preset
- 耗时：约 23 分钟（14:38 → 15:01）
- 代码状态：**零修改**（所有发现仅记录，不现场修）

## 验证目标

C-082 核心验收：**第一次打开产品 → 30 分钟内 → 完成一次完整生产循环**
（A Import → B Story → C Scenes → D Modification → E Deliver）

---

## 分步记录

### A 段 · Import（GitHub URL → Workspace）

| Step | 用户动作 | 实际结果 | 状态 | 证据 |
|------|---------|---------|------|------|
| A-1 | 输入 GitHub URL + 纪录片叙事 → 创建并生成 | README 拉取 → workspace 创建 → normalize → plan_axes → compile_storyboard 全链完成 | **PASS** | generation_context: input_source=CodeNarrator_README.md, preset=documentary_story@1；checkpoint 三阶段 done |
| A-2 | 创建反馈 | 对话框 progressbar + "生成中（LLM 约 10~30 秒）…"；实际约 90 秒 | PASS | 即时反馈存在（GUI 不"看起来坏了"） |

### B 段 · Story（Blueprint 是否自然）

| Step | 用户动作 | 实际结果 | 状态 | 证据 |
|------|---------|---------|------|------|
| B-1 | 查看 Story Blueprint | 10 章 41 场景投影（ch_01 定位 → ch_10 测试与小结），钩子/口播/画面齐全 | PASS | 章节叙事结构合理；口播自然（"这有点像批改作业：指出问题，再做一遍"——类比符合 preset"使用类比"参数） |
| B-2 | 生产进度条 | Repository ✓ / Story ✓ / Scenes 0/41 / Production — / Final — | PASS | 进度条随阶段更新（hover 有语义提示） |

### C 段 · Scenes（Scene Card → Proposal → Accept）

| Step | 用户动作 | 实际结果 | 状态 | 证据 |
|------|---------|---------|------|------|
| C-1 | Generate Scene Proposal | 41 个 Proposal 创建（确定性映射，无 LLM）——alert"41 个待确认（0 个已确认）" | PASS | 每个场景卡下出现"待确认 + Accept"条目 |
| C-2 | 逐个 Accept（41 个） | 41/41 确认，scene 资产 v1 创建；进度条 0/41 → 41/41 | PASS | scene_*.json × 41；场景卡更新为"已确认 + Visual/Voice/Status" |
| C-2b | Accept 后列表状态 | **列表项未即时刷新**：已确认条目仍显示"待确认"+Accept 按钮；重复点击 → 400"提案已应用"（进度条/alert 正常） | **P1** | 详见三桶 #3 |

### D 段 · Modification（自然语言修改闭环——C-083 核心）

| Step | 用户动作 | 实际结果 | 状态 | 证据 |
|------|---------|---------|------|------|
| D-1 | "把第三章讲浅一点" | modification_request 识别成功 → Open Modification Proposal → 点击后 **未定位到修改目标** | **P0** | 详见三桶 #1（中文数字解析失败） |
| D-2 | "把第3章讲浅一点" | 解析到 ch_03_s01（scene 层优先）→ Change Proposal 对话框 → 批准并重新生成 | **PASS** | proposal mod_56c3fb0c；target={script, scene, ch_03_s01} |
| D-3 | Proposal 是否像产品对象 | 对话框：Target（Change Intent"把第3章讲浅一点"+ Operation）/ Expected Impact（Scenes ch_03_s01 · Timeline 109.1-124.0 · Voice 重生成 · 失效链）/ 候选修改（n_007 新文本） | PASS | 无工程日志字段（target=n_014 类已隐藏） |
| D-4 | 候选质量 | n_007："咱们从最开始的收集代码说起…把一本书的所有页都摊开摆好"（口语化改写，符合"讲浅"） | PASS | LLM 候选通过有效性校验（非回声） |
| D-5 | 批准落盘 | script v1 → v2（v1 快照保留）→ checkpoint audio_generate 清除 → 全链重跑 → final v2 | PASS | script_version.json:2；script.versions/v1.json 存在（M6 版本完整性） |
| D-6 | "第3章" vs 整章语义 | 解析到单场景 ch_03_s01（候选 1 段），非整章 | **P2** | 详见三桶 #5 |

### E 段 · Deliver（v1/v2 并存 + 差异可解释）

| Step | 用户动作 | 实际结果 | 状态 | 证据 |
|------|---------|---------|------|------|
| E-1 | v1/v2 并存 | script v1+v2；final_artifact_v1+v2；timeline_v1+v2；audio_manifest_v1~v3 全保留 | PASS | versions/ 快照 |
| E-2 | 差异可解释 | n_007 v1"流水线从源代码收集开始…相当于把书页全部摊开" → v2"咱们从最开始的收集代码说起…摊开摆好，方便后面的环节慢慢看"——口语化差异明确 | PASS | 口播 → 音频 v3 → timeline v2 → final v2 链路一致 |
| E-3 | render 一致性 | **render_execution 未重跑（仅 v1）**；final v2 generated_from = timeline v2 + render v1；GUI"章节渲染·需重做"与"出片·已完成 v2"并存 | **P1** | 详见三桶 #2 |

---

## 三桶问题

### Beta Blocker（P0）—— 阻断 Beta 验收

**#1 修改目标解析：中文数字"第X章"失败**
- 现象：`把第三章讲浅一点` → "未定位到修改目标"；`把第3章讲浅一点`（阿拉伯数字）才成功
- 根因：`src/modules/modification/resolver.py:34` 正则 `第\s*(\d+)\s*章` 只匹配阿拉伯数字，中文数字（三/十…）不匹配 → tokens 为空 → unresolved
- 加重：错误提示"请指定章节/场景（如包含关键词或'第X章'）"本身使用中文数字——用户照提示输入必失败（提示与行为矛盾）
- 用户旅程影响：修改闭环第一入口断裂。中文用户最自然的表达（"第三章"/"第十章"）必然失败。Run #001 的"把 Agent Boundary 部分讲浅一点"（英文关键词）成功掩盖了此缺陷
- 修复建议（供裁决）：`_tokens` 增加中文数字 → 阿拉伯数字映射（一二三四五六七八九十/十X/X十/二十等）；提示语改用示例"第 3 章"避免误导

### Product Polish（P1）—— Beta 通过但需打磨

**#2 audio 部分失败静默（ch_05 boundaries）**
- 现象：10 个 mp3 全部合成，但 ch_05 的 boundaries（字幕时间戳）缺失 → manifest 仅 9/10 章 → timeline 无法生成；GUI 显示"配音 · 已完成 v1"（不准确）且**无任何失败提示**；用户只能靠"时间线未完成"猜测，需再次点击 Produce Video 才触发 failed 重试（重试成功，全链 15 秒完成）
- 影响：7.5 分钟停滞无反馈；静默部分失败违背"GUI 必须即时反馈"
- 修复建议：audio 章节级失败 → GUI 显示失败章节 + 重试入口；manifest 完整性校验提示

**#3 Scene Accept 后列表项状态未即时刷新**
- 现象：Accept 后条目仍显示"待确认"+按钮；重复点击 400"提案已应用"（进度条/alert 正常更新）
- 影响：用户不确定点击是否成功 → 重复点击报错
- 修复建议：accept 响应后局部更新该条目状态（或轮询刷新列表）

**#4 render stale 未随修改重跑**
- 现象：修改后 timeline v2 / audio v3，render_execution 仍 v1；final v2 引用 render v1（旧渲染）；GUI"章节渲染 · 需重做"与"出片 · 已完成 v2"并存
- 影响：v2 视频的渲染画面与新口播一致性存疑；用户无法判断"需重做"意味着什么
- 修复建议：确认 render 与 final 的依赖语义（final 是否应阻塞于 render stale）；或 final v2 生成前强制重跑 render

### Post-Beta Backlog（P2）

**#5 "第X章"解析到单场景而非整章**
- 现象：`第3章` → ch_03_s01（scene 层优先设计）；候选仅 1 段；用户说"章"实际只改 1 个场景
- 影响：用户意图"整章变浅"部分满足；Impact 已展示"Scenes: ch_03_s01"（可看出范围），但措辞与效果有差距
- 候选：resolver 增加"第X章 → 该章全部 scene"的扩展选项（Proposal 内可选范围）；或 UI 在 candidates 中优先展示 chapter 级

**#6 活动流事件陈旧**
- 现象：新 workspace 创建后活动流仍显示旧事件（"脚本 Step 001 已生成"等 Run #001 时代事件），无本次创建/确认事件
- 影响：观察平面与当前 workspace 不对齐
- 候选：workspace 重置时清空活动流 / 事件绑定 workspace id

**#7 首次 audio 失败重试语义**
- 现象：Produce Video 二次点击 → failed 章节重试 + 已完成章节 skip（门控工作正常）；但 GUI 无"重试中"状态提示
- 候选：Produce Video 按钮在重试时显示进度（哪些章节已完成/失败/重试中）

---

## Beta 判定

**未通过，但收敛**：A/B/C/D/E 五段完整闭环全部走通（v1/v2 并存 + 差异可解释 + M6 版本完整性），C-083 修改闭环主体成立（意图识别 ✅ / 目标解析 ⚠️ / Proposal 产品化 ✅ / 审批落盘 ✅ / 重生成 ✅）。

唯一 P0（#1 中文数字解析失败）是修改闭环**入口**缺陷——用户最自然的表达方式必失败，30 分钟验收路径上会直接卡死。

**下一步建议**：修复 P0 #1（+ 关联提示语）+ P1 #2/#4 中的 1~2 项 → 定点验证（不必全量重跑）→ Beta Candidate。

## 附：时间记录

| 阶段 | 时间 | 耗时 |
|------|------|------|
| A Import 全链 | 14:38 → 14:40:40 | ~90s |
| C Scene Proposals + Accept 41 个 | ~14:42 | ~2min |
| 生产链 v1（含 ch_05 失败停滞） | 14:46 → 14:55 | ~9min |
| 重试全链 v1 | 14:55 | 15s |
| D 修改闭环（两次意图 + 审批） | 14:56 → 14:59:56 | ~4min |
| 重生成链 v2 | 14:59:56 → 15:01:11 | ~75s |
| **总计** | 14:38 → 15:01 | **~23min**（在 30min 验收窗口内，扣除 P0 重试） |

---

# Addendum — C-084 定点验证（2026-08-05 15:20）

用户裁决：批准 C-084（Modification Resolver Compatibility Patch），范围限定为
中文数字章节解析 + 提示修正 + 测试补齐；定点验证不重跑完整 23 分钟。

## 修复内容

| 项 | 变更 |
|----|------|
| resolver.py | `_tokens` 中文数字映射（三→3、十→10、二十三→23，一~九十九；`_cn_numeral_to_int` 纯确定性，无 NLP） |
| GUI/App.tsx | unresolved 提示改为实际支持的形式（"第 3 章 / Scene 12 / 'Agent Boundary'"） |
| tests/test_modification_resolver.py | 新增 12 用例（token 形态 ×7 + 契约表 ×4 + unresolved ×1） |

全量测试：**870 passed**（858 + 12 新增），无回归。

## 定点验证结果

| Step | 输入 | 结果 | 状态 |
|------|------|------|------|
| V-1 | "把第三章讲浅一点" | 不再 unresolved；解析到 ch_03_s01（scene 层优先既有语义） | **PASS** |
| V-2 | Change Proposal | Target："把第三章讲浅一点"+ simplify_narrative；Impact：Scenes ch_03_s01 · Timeline 109.1-129.8 · Voice 重生成 · 失效链；候选 n_007 口语化改写 | PASS |
| V-3 | 批准并重新生成 | script v2→**v3**（v1/v2 快照保留，M6）→ audio v4 → timeline v3 → final v3 | **PASS** |

闭环成立：`第三章`（中文数字）→ ch_03 范围 → Proposal → Approval → 版本 → 重生成。

## Beta 状态更新

```
C-082 Demo Validation            ⚠️ → ✅（P0 收口）
C-083 Modification Loop          ✅（主体 + P0 修复验证）
C-084 Resolver Patch             ✅（已实施 + 定点验证）
Run #002                         ⚠️ → ✅（addendum 收口）
```

**CodeNarrator 进入 Beta Candidate 状态**（P1 #2/#3/#4 为 Polish 项不阻断；
#5/#6/#7 为 Post-Beta Backlog）。

## 遗留（不随 C-084 处理）

- P1 #4 render stale：登记 Product Polish / Dependency Consistency，后续单独 ADR
- P2 #5 "第X章"→scene 语义策略：Post-Beta Backlog
