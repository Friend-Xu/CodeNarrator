# C-081 Phase 1-C Implementation Contract（Scene Card / Subtitle / Audio Preview）

> 用户裁决 2026-08-05。上游：C-080（Capability Migration Review——8 项裁决）。
> C-080 完成关键切割：**迁移用户能力，而不是迁移旧系统模块**。
> Phase 1-C = 把"仍有价值的用户能力"重新安置到 Production Workspace，
> 只做 GUI + Projection；禁止触碰 Runtime / Artifact / Pipeline / Agent。

---

## 一、范围总览（用户裁决冻结）

| 编号 | 项 | 类别 | 来源 |
|---|---|---|---|
| C1 | Scene Card Productization（Visual / Voice / Status 真实内容） | A 类 UI + B 类只读投影 | C-080 裁决 2/3 |
| C2 | Subtitle Preview（Subtitle Track View + Timeline Jump） | A 类 UI | C-080 裁决 4 |
| C3 | Audio Preview Boundary（manifest 投影 + 试听） | B 类只读投影 + 文件服务 | C-080 裁决 5 |
| — | 素材管理 / 知识事实审阅 | **删除**（不做 Legacy Museum） | C-080 裁决 6/7 |
| — | Step Approval | **禁止迁移**（C 类，驱动旧 Runtime） | C-080 裁决 1 |
| — | 决策记录 | **无 UI / 无迁移 / 无 API**（延后 Beta 后） | C-080 裁决 8 |

## 二、C1 Scene Card Scope

**位置**：Scenes 区（Story 栏内）。场景卡从占位（"Visual / Voice / Status"文案）
补全为真实投影内容。

**卡片语言**（用户裁决：Scene Design，不是工具调用 / 不是模型选择器）：

```
Scene 01 · 章节标题

Narration Style:   Professional Technical Explanation   ← preset.voice_direction.style（中文标签）
Voice Character:   Calm / Clear                          ← preset.voice_direction.speed / emotion
Visual:            Architecture Diagram                  ← scene 资产 SceneIR type + preset.visual_direction.illustration_style
Status:            Confirmed · Inherited from Preset     ← scene 资产存在（confirmed）或 待确认
```

**禁止**（不退化）：

- ❌ Voice 选择器（ChatTTS/CosyVoice 列表）——"选择声音"= 换 preset（已有 change_preset）
- ❌ Visual 生成器（选模型→生成图片）
- ❌ 场景卡上的生成/确认按钮（Scene Proposal/Accept 已是现有独立流，保持不变）

**数据映射冻结**（2026-08-05 甄别，与 projection 对齐）：

| 卡片字段 | 来源 | 类别 |
|---|---|---|
| Narration Style | `preset.voice_direction.style`（已投影全量 preset） | A 类 |
| Voice Character | `preset.voice_direction.speed/emotion` | A 类 |
| Visual | scene 资产 SceneIR `type`（statement/flow…）+ `preset.visual_direction.illustration_style` | B 类（scene 摘要投影，见 API Impact） |
| Status | scene 资产存在（confirmed）/ 缺失（待确认） | B 类（同上） |
| 卡片标题/类型 | `scene_plan.steps[].title/type`（已投影） | A 类 |

> 核查事实：scene 资产**不存视觉字段**（SceneIR extra="forbid"，渲染方向由 preset
> 单一来源解析——scene_handoff.py:37）；故 Visual 字段 = SceneIR type + preset 参数投影。

## 三、C2 Subtitle Preview Scope

**位置**：Production 区。

**允许**：

- ✅ Subtitle Track View：timeline 资产 subtitle track 的 items（`text` / `start` / `end`——TimelineItem 模型已含 text，boundaries projection 非 LLM）
- ✅ Timeline Jump：点击字幕条目定位到对应时间点（高亮/滚动——view 内定位，无执行动作）

**禁止**（不打开 Timeline Mutation 边界）：

- ❌ 字幕编辑 / 修改 / 新增
- ❌ Apply Patch（Correction Flow 属既有 M5 契约，不在此范围）
- ❌ 生成入口

**数据映射**：`_timeline_projection.tracks[].items`（已投影完整透传）——A 类纯 UI。

## 四、C3 Audio Preview Boundary

**位置**：Production 区（音频状态卡内试听）。

**允许**：

- ✅ Audio Manifest Projection：audio stage 投影补 `chapters`（`audio_artifact` / `duration` / `voice_identity`——manifest 已有，只读透传）
- ✅ Preview Capability：media 端点扩展服务 `script_ws/audio/`（文件服务扩展，非 Runtime 修改）+ `<audio>` 播放器

**禁止**：

- ❌ Voice Generation Runtime（Scene Card → Generate Voice → Modify Audio Artifact）
- ❌ 任何 generation 入口（**Run Production Chain 是唯一生成入口**）

**数据映射**：

- `audio_manifest.chapters[].audio_artifact`（如 `audio/chapter_ch_01.wav`，相对路径已有——B 类投影）
- media 端点：`audio/` 前缀新增 script_ws 根解析（现仅服务旧工作区，server.py:294）

## 五、API Impact Matrix

| 类别 | 变更 | 文件 | 说明 |
|---|---|---|---|
| B 类 | `scene_plan` 投影 steps 加 `scene: {confirmed, type, purpose} \| null` | src/ui/script_api.py `_projection` | 只读派生（读 `scene_<step_id>` 资产摘要），不写版本 |
| B 类 | audio stage 投影加 `chapters`（audio_artifact/duration） | src/ui/script_api.py `_production_chain` | manifest 只读透传 |
| B 类 | media 端点服务 `script_ws/audio/` | src/ui/server.py | 文件服务扩展（read-only） |
| A 类 | Scene Card UI（Visual/Voice/Status） | GUI/App.tsx | 纯投影展示 |
| A 类 | Subtitle Track View + Timeline Jump | GUI/App.tsx | timeline tracks 展示 + 定位 |
| A 类 | Audio 播放器 | GUI/App.tsx | media URL + audio 标签 |

## 六、Acceptance Criteria

| 验收 | 标准 | 验证方式 |
|---|---|---|
| **A1 Scene Card Data** | 每个 scene 卡显示 Visual / Voice / Status 且与投影事实一致（未确认 scene 显示"待确认"，不虚构） | fixture/浏览器 smoke |
| **A2 Subtitle Preview** | subtitle track 显示 text/时间；无编辑/无 Apply Patch 入口 | grep（无 mutation 调用）+ 浏览器 |
| **A3 Audio Preview** | 音频可试听（media 端点 + manifest path）；无生成入口（Run Production Chain 唯一） | 浏览器 Network + UI 检查 |
| **A4 No Legacy** | 无 `/api/state` / `/api/tools/*` / `/api/material/*` 调用 | 浏览器 Network 检查 + grep |
| **A5 No Runtime Change** | 全链测试通过；投影只读（artifact 版本不变） | pytest 全量 + 现有 A1 模式测试 |
| **A6 Build/Test** | `npm run build` / pytest / fixture | 全量 |
| **A7 Product Language Boundary**（2026-08-05 审查补入） | Scene Card / Subtitle / Audio 卡不出现 Runtime 动作入口文案：Generate / Select Model / Apply / Execute / Regenerate | UI 文案检查（grep + 浏览器）——即使代码边界正确，UI 文案错误会让用户以为 Scene Card 是控制台 |

## 七、Migration Boundary（冻结）

**Allowed：**

- ✅ GUI（Scene Card / Subtitle View / Audio Player）
- ✅ Projection Extension（B 类 2 处，只读）
- ✅ Read API（media 文件服务扩展）

**Forbidden：**

- ❌ Artifact Schema / Runtime / Pipeline / Agent / Approval Flow 修改
- ❌ Subtitle Mutation / Voice Generation Runtime
- ❌ 新增第七区
- ❌ 新测试框架（Frontend Validation Infrastructure 另立契约）
- ❌ 恢复 Step Approval 类 Pipeline 确认流

## 八、提交规范

```
feat: Phase 1-C Scene Card Productization + Subtitle + Audio Preview
```

类型: 边界冻结（Phase 1-C Implementation Contract） | 涉及: GUI/App.tsx / src/ui/script_api.py（只读）/ src/ui/server.py（文件服务）| 状态: ✅ 已冻结（用户裁决 2026-08-05；实施需按契约单独授权）
