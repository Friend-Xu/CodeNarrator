# M2 Audio Runtime Boundary

> M2 Architecture Review 文档 3/4 | 2026-08-03 | 状态：草案待审
> 核心裁决：**音频 ≠ Timeline。M2 做 Audio Segment（segment timing），不引入 Timeline IR / Track / Clip / Sync Graph。**

---

## 1. 现状证据

- **Runtime-State 2.1**：audio 派生资产 = `audio_<step_id>.mp3`，依赖 script 对应步；**step.audio = 派生资产指针（artifact_id，不带版本）**（C-006）
- **ScriptStep.audio 字段已存在**：`{"artifact_id": "audio_n_001"}`（models.py:75）
- **v1 audio_pipeline/synthesizer.py 保留**（方案书第十一章）：EdgeTTSClient（zh-CN-XiaoxiaoNeural，rate +40%，免费无 key），synthesize 返回 **SentenceBoundary（text/offset/duration——字幕数据）**
- **FIELD_IMPACT**：narration → scene/audio/subtitle（修订后音频失效——M2 音频接入后自动生效）

## 2. 实体关系裁决

### AudioSegment = audio_<step_id> 派生资产的投影视图（不新增独立存储权威）

用户提案的 AudioSegment 字段作为 **audio 资产 content 的 schema**：

```json
// audio_<step_id> 资产（版本化，generated_from: [{script, version}]）
{
  "content": {
    "step_id": "n_003",
    "voice_id": "zh-CN-XiaoxiaoNeural",
    "rate": "+40%",
    "audio_path": "audio/audio_n_003_v1.mp3",
    "expected_duration": 10.0,     // Storyboard 预计（script.step.duration_sec 投影）
    "actual_duration": 13.4,       // TTS 实际（duration feedback）
    "word_boundaries": [ { "text": "Claude Code", "offset": 0, "duration": 1.5 } ]
  }
}
```

裁决理由（防"谁是真相"）：
- 音频文件需要版本化（重新生成 → v+1 → scene/subtitle 下游 stale 传播）→ **audio 派生资产**是权威
- AudioSegment 若独立成 Runtime Entity 会与资产形成双源（audio 资产 vs AudioSegment 内容）——与 C-021 避免 Proposal Store 同理
- **AudioSegment 术语保留为投影视图名称**（/api/state 投影返回 audio segments），内容权威在资产

### 关系链

```
Storyboard Unit（n_003）
    │  step.audio 指针（不带版本）
    ↓
audio_n_003 资产（版本化：path/voice/durations/boundaries）
    │  generated_from: script vN（修订 narration → audio 失效 → 重生成）
    ↓
AudioSegment 投影（/api/state：actual_duration 反馈 UI）
```

## 3. Duration Feedback（M2 关键机制）

```
Storyboard: expected 10s（estimated）
    ↓ TTS
actual 13.4s
    ↓
AudioSegment 投影 actual_duration
    ↓
UI 显示差异（10s vs 13.4s）→ 用户决策（修订 narration 缩短？接受时序差？）
```

- **不自动重排时间**（那需要 Timeline——M4）
- 差异是**观察数据**（Quality 层消费），决策归 Human（C-025：UI 只发 Intent）

## 4. 字幕（方案书 M2 承诺）

- Edge TTS SentenceBoundary 即字幕素材（text/offset/duration）
- M2：`subtitle_<step_id>.srt` 派生资产，以 TTS 边界为准（真实时长），非预计时长
- 字幕修复（v1 已知问题）：以 TTS 边界为准（真实时长），非预计时长
- 不引入字幕轨道编辑（Timeline 范畴，M4）

### 4.1 Semantic Source vs Timing Source（字幕双来源，防止误解）

字幕有两个来源，不要写成"subtitle depends on audio"（易误解为字幕必须由音频生成）：

```
Script（narration）
    │  text（语义内容）
    ↓
Subtitle content

Audio（TTS SentenceBoundary）
    │  offset/duration（timing）
    ↓
Subtitle timing
```

| 来源 | 提供 | 归属 |
|------|------|------|
| **Subtitle Semantic Source** | text | Script Narration（语义内容） |
| **Subtitle Timing Source** | offset/duration | Audio Boundary（TTS 真实边界） |

### 4.2 generated_from 语义澄清（生成依赖 ≠ 语义来源）

```json
// subtitle_n_003 资产
{
  "content": {
    "text": "Claude Code 有六种权限模式",
    "timing": [ { "start": 0.0, "end": 1.5 } ]
  },
  "generated_from": [ { "artifact": "audio_n_003", "version": 2 } ]
}
```

- `generated_from` 记录的是**生成依赖**（哪个上游版本的变更会使本资产失效）——不是所有语义来源
- subtitle 的生成依赖 = audio（script 变更 → audio 失效 → 链式传播到 subtitle）
- 语义来源（script 文本）不写进 generated_from——否则 script 每个小改都直失效 subtitle，破坏链式传播

### 4.3 依赖链（C-026）

```
ScriptStep
    │
    ├────→ Scene Artifact
    │
    └────→ Audio Artifact（generated_from: script）
                 │
                 ↓
            Subtitle Artifact（generated_from: audio——非 script）
```

- **影响分析**（FIELD_IMPACT，面向用户）：narration → scene / audio / subtitle（完整下游展示，不改）
- **依赖传播**（regeneration_plan BFS 沿 generated_from 边）：script v+1 → audio stale → subtitle stale（链式）

## 5. Voice Binding

- M2 最小：voice_id 为资产 content 字段（每步一 voice，默认 zh-CN-XiaoxiaoNeural）
- 不做：voice 选择 UI / 多 voice 混合 / voice 偏好学习（M3+）

## 6. 边界声明（M2 不做）

```
❌ Timeline IR / Track / Clip
❌ Sync Graph / 多轨组合
❌ 自动时长重排
❌ voice 管理/偏好
❌ 音频编辑（trim/fade/混音）
```

## 7. 验收

- Case A1：n_003 生成音频 → audio_n_003 资产 v1（path + actual_duration + boundaries）
- Case A2：修订 narration → audio 失效（FIELD_IMPACT）→ 重生成 → v2（Revision Cost 含 audio）
- Case A3：字幕 srt 由 TTS 边界生成（真实时长）
- Case A4：actual vs expected 差异投影到 UI（观察，不自动改）
