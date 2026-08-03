# M2 Implementation Freeze Note

> 2026-08-03 | 写给未来两周后的自己：M2 不是能力扩张，只完成 Runtime Foundation + 第一个媒体输出闭环。

## Goal

M2 is not a capability expansion.
M2 only completes Runtime Foundation + first media output loop.

**User-visible success（M2 的成功标准——围绕一个完整用户瞬间）：**

> "我输入一个教程，我得到一段有声音、有字幕、有结构的视频。"

用户必须能：
1. 重新打开项目而不丢失决策（Proposal / MaterialRequest / Artifact 版本）
2. 生成声音 + 字幕
3. 理解质量检查结果
4. 安全地 finalize 导出

---

## Keep

### P0 — Audio Runtime（第一个开发项，M2 的 Demo Moment）

实现：
- audio artifact 持久化（audio/audio_n_001.mp3 + 元数据外壳）
- subtitle artifact 持久化（subtitles/subtitle_n_001.srt）
- TTS 生成（Edge TTS，v1 保留模块；**mock TTS 供单测**）
- SentenceBoundary 提取（字幕 timing 真实边界）
- actual_duration 反馈（投影展示 expected vs actual）

**最小用户路径**（第一次生成时看到什么）：

```
Create Project → Generate Script → Approve → Generate Voice
    ↓
显示:
文本:  "Hello Claude Code"
声音:  audio_n001.mp3
字幕:  Hello Claude Code 00:00-00:03
时长:  Expected 5s / Actual 6.2s
```

不做：❌ 波形编辑 ❌ 音频剪辑 ❌ 音量调整 ❌ 多角色声音 ❌ 声音市场

### P0 — Recovery（只验收，不开发）

只覆盖（M1 已实现）：
- artifact pointer recovery（版本指针重启即恢复）
- pending proposal recovery（session/snapshot.json）
- material request recovery（session/material_requests.json）

不包含：
- execution resume / task checkpoint / agent state recovery

**M2-A = Recovery Audit Checklist（契约验证，不是 feature）**：
- R-001：关闭服务（pending proposal = P001）→ 重启 → 仍为 P001
- R-002：删除 session 文件 → 系统干净启动，artifact 仍在
- R-003：确认 `_candidates.json` / `agent_context.json` / `llm_history.json` **不存在**（Level 3 不落盘）

### P1 — Quality（最小闭环）

实现：
- validator result persistence（复用 revision.py validator 的 constraint_check）
- QualitySnapshot archive（quality/current.json + archive/）
- UI projection（徽章/警告——**持久化 + 消费端缺一不可**）

不做：score / ranking / automatic blocking（Human Approval 是唯一裁决，C-020）

### P1 — Export

实现：
- propose_finalize / apply_finalize（两段式硬化，非纯 demo）

不做：render scheduler / production pipeline

---

## Deferred（M2+）

| 项 | 理由 |
|----|------|
| Workflow Resume | 无证据用户需要执行续接（恢复的是决策上下文，不是执行） |
| Task Checkpoint | 解决工程便利，不是用户痛点 |
| Agent Recovery | 恢复推理状态无确定性语义 |
| Quality Score | 制造虚假权威（C-020：observation 非 authority） |
| Timeline Sync | 属 Compiler/Media 层（C-023/C-026），M4 |

---

## Rejected（M2 明确不建——防膨胀清单）

```
M2 Explicitly Not Building:
- Workflow Resume Engine
- Task Checkpoint
- Agent Execution Recovery
- Quality Scoring System
- Timeline Synchronization
```

以及：
- Timeline IR / Track / Clip / Sync Graph（C-023）
- Timeline Editor / 时间轴 UI（C-025）
- 波形编辑 / 音频剪辑 / 音量调整 / 多角色声音 / 声音市场

---

## 实现顺序（产品优先级，非架构优先级）

```
Commit 1  docs: M2 Implementation Freeze Note（本文档）
Commit 2  test: M2 Runtime Contract Tests（Recovery 验收 R-001~003 + Quality contract）
Commit 3  feat: Audio Artifact Runtime（audio + subtitle artifact + mock TTS）
Commit 4  feat: QualitySnapshot projection（validator → quality/current.json → UI badge）
Commit 5  feat: Export Hardening
```

Audio 先行理由：Recovery 是防灾（用户无感），Audio 是唯一 M2 Demo Moment（用户看到"文字→声音→字幕"才认为这是视频创作工具）。

---

## 变更通道

- 触及 M1 冻结契约 → **F-xxx Freeze Exception**（用户批准）
- M2 文档级修订 → C-xxx 登记
- 本 Note 的 Keep/Deferred/Rejected 清单调整 → 用户裁决
