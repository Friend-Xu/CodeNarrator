# C-085 Production Status Truthfulness

- 冻结日期：2026-08-05
- 类型：规则修订（Production 状态投影真实性）
- 来源：Beta Candidate Freeze Review（P1 分级裁决）
- 优先级：P0.5 / Beta Blocker Candidate
- 状态：已冻结，待实施授权

## 定位

Run #002 发现 P1-#2：audio 章节级部分失败（ch_05 boundaries 缺失）时，GUI 显示
"配音 · 已完成 v1"——manifest 实际缺 1/10 章，无失败提示，时间线无法生成且无解释。

> 状态真实性破坏：系统告诉用户"配音完成"，实际上缺章节——比功能缺失更严重。

Beta 判断标准已从"功能完整"切换为"用户信任"。C-085 只解决一个问题：

> **UI 显示的 Production 状态必须来自真实 artifact completeness，而不是 checkpoint 粗粒度状态。**

**不要扩展成 Runtime Monitor。**

## Scope Allowed

### Backend：只读投影

`_production_chain`（src/ui/script_api.py）audio 分支增加完整性投影：

```json
{
  "audio": {
    "done": true,
    "version": 1,
    "status": "partial",
    "expected_chapters": 10,
    "completed_chapters": 9,
    "failed_chapters": ["ch_05"]
  }
}
```

数据来源（只读派生，不写任何文件）：
- `expected_chapters`：scene_plan 章节数（与 C-079 scenes total 同一派生源）
- `completed_chapters`：audio_manifest content.chapters 数
- `failed_chapters`：checkpoint stages.audio_generate 中 failed 的章节
- `status` 派生：`completed == expected` → done；有 failed → partial；无 manifest → missing

原则：
- 不改 audio runtime
- 不改生成流程
- 不改 retry 机制
- 不改 artifact schema
- checkpoint 只读（读取失败事实，不写入）

### Frontend：Production Workspace

当前：

```
配音 · 已完成 v1
```

改为（部分失败时）：

```
配音 · 部分完成 ⚠
9/10 章节已完成
ch_05 失败
[重试]
```

禁止：

```
Audio Generation Monitor
Task Queue
Execution Log
```

（这些会重新引入旧 Runtime UI。）

Retry 透明化：点击重试后显示 `正在重试 ch_05…`，不是泛化的 `Generating...`。

## 实施细节（审查补充 2026-08-05）

### audio.status 枚举冻结（不自由扩展）

```
missing
partial
done
```

| status | 条件 |
|--------|------|
| missing | expected > 0 且 completed = 0 |
| partial | 0 < completed < expected |
| done | completed = expected 且 failed = 0 |

禁止增加：processing / retrying / failed / queued（属于 Runtime，不是投影）。

### Retry 按钮边界

允许：

```
用户点击 Retry → 调用已有 retry endpoint → UI 显示 transient feedback
```

不允许：

```
前端维护 retry 状态机 → 跟踪任务生命周期 → 显示执行阶段
```

定义：**Retrying = UI action feedback**（用户知道自己的点击已被接受），
不是 artifact status、不是 runtime status。避免滑向 Task Queue。

### A2 更名

原 "A2 Retry Transparency" → **"A2 Retry Feedback Transparency"**（避免
理解为完整执行透明化；实际只是"用户知道自己的点击已经被接受"，不是
"用户看到后台执行过程"）。

## Acceptance

### A1 Status Truth

模拟：10 chapters expected / 9 audio artifacts / 1 missing boundary

必须：`Audio: Partial`（不能是 `Audio: Done`）

### A2 Retry Feedback Transparency

点击 Retry 后显示 `Retrying ch_05`，不是 `Generating...`——用户知道自己的点击
已被接受（UI action feedback，非执行过程展示）。

### A3 No Runtime Expansion

确认：
- runtime 文件无修改（checkpoint 只读）
- pipeline 无修改
- agent 无修改

### A4 Regression

保持 `pytest 870+`（全量通过）。

## 明确不进入 C-085

| 项 | 去向 |
|----|------|
| #4 Render stale（final 引用旧 render——生产一致性策略问题，需先定义版本语义） | **ADR-001 Render Version Semantics**（单独冻结，方案 A：final 强制依赖最新 render / 方案 B：允许旧 render 但明确 stale provenance；Beta 阶段倾向方案 A 简化用户模型） |
| #3 Scene Accept refresh（纯 UI 状态同步，低风险） | 延期 Post-Beta，C-086 处理（POST /accept → invalidate scene list query → refresh card） |

## 路线

```
C-085 Production Status Truthfulness
        ↓
Beta Candidate v0.1 Freeze
        ↓
ADR-001 Render Version Semantics
        ↓
Post-Beta Polish (#3/#5/#6/#7)
```
