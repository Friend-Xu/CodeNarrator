# M2 Entity Registry & Persistence Review

> M2 Implementation 第一阶段（无代码，契约核对）| 2026-08-03 | 状态：草案待审
> 目标：把 audio/subtitle artifact + QualitySnapshot + Session snapshot 四类对象在 Runtime Contract 中的注册状态核对清楚，形成 M2 落回清单。

---

## 1. Runtime Entity 总览（核对现状）

| 类别 | 对象 | 注册位置 | 现状 |
|------|------|---------|------|
| **Artifact** | material/knowledge/outline/script/scene/preview/final | Runtime-State 2.1 表 | ✅ 已注册 |
| **Artifact（M2 新增正式化）** | audio_<step_id> / subtitle_<step_id> | 2.1 附注（"派生产物"行） | ⚠️ 需提升为正式资产类型行 |
| **Runtime Entity** | Proposal / MaterialRequest / ApprovalTransaction / SessionSnapshot / QualitySnapshot | 5.1-5.5 | ✅ 已注册 |
| **Derived** | stale_view / approved_steps / AssetRequirement / MaterialRequest 视图 | 3.x | ✅ 已注册 |

## 2. 核对发现（三处需落回）

### F-01：2.1 audio/subtitle 提升为正式资产类型行

现状：附注一行（"派生产物（audio/subtitle）：audio_<step_id>.mp3 / subtitle_<step_id>.srt，依赖 script 对应步"）。
M2 后 audio/subtitle 是核心媒体资产（版本化 + 失效传播 + 投影），应进正式表格：

| 类型 | 文件 | 内容 | 生命周期位置 | generated_from |
|------|------|------|------------|----------------|
| audio | `audio/audio_<step_id>.mp3` | voice/path/durations/boundaries | 外壳 | script 对应步 |
| subtitle | `subtitles/subtitle_<step_id>.srt` | text + timing | 外壳 | **audio 对应步**（C-026） |

### F-02：2.3 固定类型依赖图修正（C-026）

现状：`material→knowledge→outline→script→scene→{audio,subtitle}→render`（audio/subtitle 平行且排在 scene 后）
修正：

```
material → knowledge → outline → script
                                ├──→ scene
                                └──→ audio ──→ subtitle
                                            （链式，非平行）
```

- script → {scene, audio} 并行（audio/scene 互不依赖）
- audio → subtitle（字幕 timing 来自 TTS 边界）
- 影响分析（FIELD_IMPACT）展示仍为 narration → scene/audio/subtitle 完整列表（面向用户，不改）

### F-03：§6.1 目录结构补 audio/subtitle 存储位置

现状：§6.1 有 scenes/ previews/ assets/ versions/ session/ quality/，**无 audio/ subtitle/ 目录**——audio_<step_id>.mp3 无处安放。

补：

```
workspace/<project>/
├── audio/        # audio_<step_id>.mp3（媒体文件）
├── subtitles/    # subtitle_<step_id>.srt
├── scenes/       # scene_<step_id>.json
├── previews/     # preview_<step_id>.html
├── assets/       # 素材文件
├── versions/     # 不可变历史
├── session/      # snapshot.json + material_requests.json
├── quality/      # current.json + archive/
├── stale_index.json
└── design_token.json
```

## 3. Persistence Review（四类对象存储确认）

| 对象 | 存储 | 版本化 | 恢复 |
|------|------|--------|------|
| audio_<step_id> | audio/ 媒体文件 + versions/ 元数据 | ✅（重生成 v+1） | 版本恢复（指针读） |
| subtitle_<step_id> | subtitles/ | ✅（generated_from audio） | 同 |
| QualitySnapshot | quality/current.json + archive/（§6.1 已有） | 快照不可变仅追加（5.5） | 当前视图投影 |
| Session snapshot | session/snapshot.json（5.4） | 非版本化（会话覆盖） | 决策上下文恢复（M2-Recovery-Spec） |

## 4. 落回清单（Runtime-State v2.3 更新）

1. 2.1 表：加 audio/subtitle 行（F-01）
2. 2.3 依赖图：链式修正（F-02）
3. 6.1 目录：补 audio/ subtitles/（F-03）

## 5. 验收

- Registry 核对完成：无未注册的 M2 对象
- 依赖图与 M2-Audio-Runtime-Boundary 4.3 一致
- 目录契约可支撑四类对象存储
