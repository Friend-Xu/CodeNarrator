# M2 Runtime Foundation Freeze Review

> 2026-08-03 | 定位：**M2 交付审查记录，不是新的 Spec**——架构基线锚点
> 前序：docs/M2-Scope-Freeze.md（范围冻结）、docs/M2-Implementation-Freeze-Note.md（实现边界冻结）

---

## 1. Decision

```
STATUS: FROZEN
Decision: GO（用户裁决）
Commit Range: ee368b4（Commit 1）→ a06a415（Commit 6）
```

M2 冻结条件满足的判断依据：不是"功能做完"，而是**架构目标完成**——在 Storyboard 创作模型下建立可信 Runtime 基础，并打通第一个媒体输出闭环。

## 2. Goal Verification

Demo Moment（Freeze Note 验收目标）：

```
Tutorial Input → Structure → Voice → Subtitle → Quality Observation → Export Registration
```

验证证据（双模式 + 浏览器 + 全量测试）：

| 证据 | 结果 |
|------|------|
| verify 模板模式（scripts/e2e_m1.py 8 段） | 全通（含 Revision Cost / Media 链 / Quality / Export） |
| verify --live（DeepSeek 真实 LLM） | 通过 |
| 浏览器验收 | P1 素材三动作 / P2 项目壳 / P3 Proposal 恢复 / Audio（Expected 8s / Actual 5.1s）/ Subtitle（字幕已生成 00:00–00:04 + View SRT）/ Quality badge（⚠ N warnings） |
| 测试 | 305 tests 全过 |

## 3. Delivered Commits

| Commit | 内容 | 提交 |
|--------|------|------|
| C1 | M2-Implementation-Freeze-Note（Keep/Deferred/Rejected + 五不建） | `ee368b4` |
| C2 | Runtime Contract Tests（R-001~003 Recovery + Quality non-authority 红线） | `0afd066` |
| C3 | Audio Artifact Runtime（script → audio 派生链，TTS + 版本化 + /api/media） | `57748ba` |
| C4 | Subtitle Artifact Runtime（audio → subtitle，SentenceBoundary 纯格式转换） | `75d3c61` |
| C5 | QualitySnapshot Projection（observation 非 authority，Q-001~004） | `6ae6522` |
| C6 | Export Hardening（final 两阶段事务 + 版本注册，E-001~005） | `a06a415` |

## 4. Boundary Verification

### Single Source of Truth — PASS

- AudioSegment / SubtitleSegment **未实体化**（只读投影，无独立 Store/Entity）
- QualitySnapshot 是 Runtime Entity（quality/archive/ 不可变追加），**未进入 Artifact content**
- 资产外壳字段冻结：version / content / generated_from / status / updated_at（C-010）

证据：`test_services_audio.py::test_audio_segments_projection`、`test_quality_snapshot.py::test_q002_artifact_not_polluted`、`test_services_subtitle.py::test_s004_no_timeline_semantics_files`

### Human Authority — PASS

- Quality 不参与生成门禁（Q-003 红线：warning/fail 不阻断 apply）
- Export 走 Proposal → Human Approval → Final Artifact（E-001/E-002，不绕开 C-020）
- apply 后自动 QualitySnapshot 包 try/except：**观察失败不阻断 apply**（机制级保证）

证据：`test_quality_non_authority.py`、`test_finalize.py::test_e005_failure_no_pollution`

### Media Boundary — PASS

- subtitle generated_from audio（非 script）——TTS 边界是时间源
- duration feedback 只观察（Expected 8s / Actual 5.1s），**不自动修改 Storyboard**
- 单跳 stale：script 变更 → audio 重生成 → final stale（无 `invalidate_everything`）

证据：`test_services_subtitle.py::test_s002_*`、`test_finalize.py::test_e004_script_change_stales_final`

## 5. Explicit Non-Goals（M2 未做，候选 M3/M4）

- Timeline / Track / Sync（M4）
- Agent Execution Recovery / Workflow Resume / Task Checkpoint（五不建）
- Quality Score / Level / Gate（C-020：human_approval 才是裁决）
- Render Scheduler / Export Queue / Export History UI / 多格式导出
- Voice / Visual Proposal（→ M3 Review-03）

## 6. Transition to M3

M3 Architecture Review 议题（按执行顺序）：

1. **Creation Intelligence Decision Map**：哪些生成点必须走 Proposal 层（Review-01）
2. **Scene Generation Ownership**：Proposal 粒度 Level 0/1/2（Review-02）
3. **Proposal Dependency Direction**：Proposal 不依赖 Proposal，输入来自 confirmed artifact（Review-03，C-027 候选）
4. **Capability Matrix**：AI/Human 能力边界——按能力不按工具（Review-04）

---

*本文档是冻结锚点，不包含新设计；M3 决策落地时经 Spec-ChangeLog 登记。*
