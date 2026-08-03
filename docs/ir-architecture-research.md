# IR 贯通架构 — 技术调研报告

> 调研日期: 2026-06-01 | 覆盖: 编译器、文档工具、Schema 工具、设计系统、游戏引擎 | 10+ 系统

---

## 一、核心模式：Hub-and-Spoke（辐轴式）

### Pandoc AST — 最干净的范例

```
Markdown ──┐                    ┌── HTML
reST ──────┤                    ├── LaTeX
LaTeX ─────┼──→ AST ──→ AST ──→┼── ePub
docx ──────┤   (读入)  (写出)   ├── PowerPoint
HTML ──────┘                    └── ... 40+ 格式
```

**根本原则**: 不写 N x (N-1) 个直接转换器。定义一个"最低公分母"IR — `Pandoc = Meta + [Block]`。Reader 产出 AST，Writer 消费 AST。复杂度从 O(N^2) 降到 O(N)。

**AST 结构** (from `pandoc-types`, Haskell):

```
Pandoc → Meta + [Block]
  Block → Header | Para | CodeBlock | Table | BulletList | BlockQuote | Div | ...
  Inline → Str | Emph | Strong | Link | Image | Code | Math | Cite | Span | ...
```

**关键设计**: IR 故意比任何单一输入格式的表达能力更弱。LaTeX 精确边距、Word 复杂表格 → 进入 AST 后丢失。代价是 round-trip 有损，收益是所有 Writer 面对同一个简化结构。

**对 CodeNarrator 的启示**: `project_ir.json` = 唯一 AST。上游产出 IR，下游只读 IR。不做阶段间直接数据传递。

---

## 二、三种 IR 设计哲学

### 模型 A: Lossy IR（Pandoc / Sphinx 式）

IR 的表达能力低于输入格式。只保留"结构"，不保留"排版"。

适用: 目标输出格式远少于输入格式，不需要完美复现原文排版。

### 模型 B: Lossless / Multi-Dialect IR（MLIR / LLVM 式）

IR 的表达能力高于任何单一阶段的需求。MLIR 的 Dialects 可以在同一个 IR 中同时存在不同抽象级别的操作:

```
TensorFlow Graph → TF Dialect → HLO Dialect → Linalg Dialect
    → Affine Dialect → SCF Dialect → Standard Dialect → LLVM Dialect → LLVM IR
```

每一步只转换一种 Dialect，其余通过 `unrealized_conversion_cast` 原样保留。

```cpp
pm.addPass(createConvertVectorToSCFPass());       // 只转换 Vector → SCF
pm.addPass(createConvertLinalgToLoopsPass());     // 只转换 Linalg → Loop
pm.addPass(createConvertVectorToLLVMPass());      // 只转换 Vector → LLVM
pm.addPass(createReconcileUnrealizedCastsPass()); // 清理
```

适用: Pipeline 长，中间阶段需要不同粒度的信息。

### 模型 C: Schema-as-IR（Protobuf / Style Dictionary 式）

IR 本身是一个有类型定义的结构化文档。Protobuf 的 `FileDescriptorProto` 自身是一个 proto message。

适用: 下游消费者多样化，每个只读自己关心的字段。

### 对 CodeNarrator 的选择

**选模型 C 为主，模型 B 为辅**:
- Schema-as-IR: `NarrativeNode` 是强类型的 Pydantic BaseModel，所有字段可选
- Multi-Dialect: 7 条轴 = 7 个"方言"，每个 stage 只理解自己关心的轴

---

## 三、Progressive Enrichment: 多阶段富化

所有系统共享一个模式: 第一遍产出不完整的 IR，后续遍补全。

### Sphinx — 四阶段模型

```
Phase 1: Reading
  reST 文本 → 每文件独立解析为 doctree
  关键: pending_xref 节点 — 故意不解析的交叉引用

Phase 2: Consistency Checks
  全文档元数据验证，不修改结构

Phase 3: Resolving  ← 核心
  所有文件的交叉引用清单已知后:
  - pending_xref → 真实链接（或回退到字面文本）
  - toctree 插入
  - 域名对象（Python/JS/C++）解析
  → "后绑定解析"：不需要前向声明

Phase 4: Writing
  Visitor 模式 → HTML / LaTeX / Texinfo
```

### Style Dictionary — 六阶段管线

```
tokens.json → 1. Parse → 2. Preprocess → 3. Expand
                                            │
             6. Format ← 5. Resolve ← 4. Transform
                │
        ┌───────┼───────┬──────────┐
        ▼       ▼       ▼          ▼
      CSS    Swift    Kotlin    Android XML
```

Token alias: `"{color.brand.primary}"` 引用另一个 token，改一处全局生效。

### Protobuf — 四阶段管线

1. Parse `.proto` → `FileDescriptorProto`
2. Link → 解析所有类型引用，构建 `DescriptorPool`
3. Interpret options
4. Generate: plugins 从 stdin 读 `CodeGeneratorRequest`，往 stdout 写 `CodeGeneratorResponse`

`insertion_point` 机制允许多个 generator 写入同一个输出文件。

### 对 CodeNarrator 的对应

| Sphinx Phase | CodeNarrator |
|-------------|-------------|
| Phase 1: Reading | Axis Planner: LLM 产出初版 IR（hook 可能未回答） |
| Phase 2: Checks | 硬验证: 伏笔未配对 → 标记 |
| Phase 3: Resolving | 人工/LLM 补充: 补齐 payoff、修正 shot_plan |
| Phase 4: Writing | Storyboard Compiler + Chapter Renderer |

**后绑定**: hook 的 payoff 允许延迟 — 标记 `hook_resolved_at: null`，验证阶段检查是否在章节内闭环。

---

## 四、Bevy ECS: 组件即 Schema，系统即消费者

Bevy 把 ECS World 当作内存数据库: Entity = 行，Component = 列（纯数据 struct，无行为），System = 对匹配 archetype 的并行查询。

```rust
// Component = schema 定义（纯数据，无逻辑）
struct Position { x: f32, y: f32 }
struct Velocity { vx: f32, vy: f32 }
struct Renderable { sprite: Handle<Image> }
struct AudioSource { clip: Handle<AudioClip> }

// Systems = 独立消费者；每个只查询自己关心的 component
fn physics(pos: Query<&mut Position, With<Velocity>>) {}   // 忽略 Renderable
fn render(pos: Query<&Position, With<Renderable>>) {}       // 忽略 Velocity
fn audio(_src: Query<&AudioSource>) {}                      // 忽略两者
```

**核心洞察**: Component 是 opt-in 的。不加 `Renderable` = render system 永远看不到这个 entity。没有 "null" — 缺席本身就是机制。System 可以独立演化，只要 component schema 稳定。

**对 CodeNarrator 的启示**: `NarrativeNode` 的 7 轴字段 = Bevy Components。加"支线"字段 = 加一个 `Foreshadow` component。支线 system 读取它，其他 system 忽略它。

### Entity Command Buffers (ECBs) — 延迟变更

System 不直接创建/销毁 entity，而是往 ECB 队列写入变更。变更在指定同步点批量执行。等同于编译器的 fixup pass — 当前 pass 完成后再做结构修改。

**对 CodeNarrator 的启示**: Stage 之间用 PreservedAnalyses 声明"我改了哪些字段"，避免无效重编译。

---

## 五、验证架构: 结构 + 语义双层

### LLVM 模式

```
层面 1: 结构验证（强制，pass 间自动运行）
  - SSA 支配关系
  - CFG 良构性
  - 类型一致性

层面 2: Op 特定验证（每个操作定义自己的 verify()）
  - 二元操作有两个操作数
  - 属性要求
```

### MLIR 的硬验证

验证失败 = **致命不变量违反** — 编译中止。因此每个 pass 默认输入已验证的 IR。

**对 CodeNarrator**:
- 结构验证: ID 唯一、depends_on 不成环、beat_type 合法
- 语义验证: hook 必须有 payoff、foreshadow 必须有 resolve_at、分镜覆盖率 >= 60%

---

## 六、叙事引擎: 创作时数据 vs 运行时状态

Naninovel / YarnSpinner / Sabi 的共同模式:

| 创作时 (IR) | 运行时 State |
|------------|-------------|
| 对话树 (JSON/YAML/Ink) | 当前节点指针 |
| 角色定义、表情 | 活跃说话者 |
| 条件表达式 (`player.level >= 5`) | VariableStorage (evaluation results) |
| 场景舞台指令 | 摄像机/sprite 变换 |

IR 是不可变的 — 加载一次，永不修改。Runtime engine 维护独立的 state object。

**节点数据模型**:
```json
{
  "id": "node_001",
  "text": "...",
  "speaker": "NPC",
  "condition": "quest.stage >= 2",
  "choices": [{"text": "...", "next": "node_002"}],
  "emote": {"category": "Happy"}
}
```

`id` 和 `text` 之外的所有字段都是 optional。Renderer、audio system、choice UI 各自读自己能理解的子集，静默忽略其余。

**对 CodeNarrator 的启示**: NarrativeNode 的所有轴字段都 optional。本线必需，主线/分镜/支线/BGM/情绪可选。编译器只展开非空字段为 HTML steps。

---

## 七、综合数据模型

```
┌──────────────────┐
│  Authored IR      │  NarrativeNode (Pydantic)
│  (declarative,    │  所有字段 optional by default
│   passive data)   │
└────────┬─────────┘
         │
    ┌────▼──────────────────────┐
    │  Independent Processors   │  每个只查询相关字段
    │  (Systems, Formatters,    │  每个产出不同的 artifact
    │   Backends, Renderers)    │  忽略无关字段 = 默认行为
    └────┬──────────────────────┘
         │
    ┌────▼───────────────────────────────────┐
    │  Output Artifacts                       │
    │  (HTML steps, Audio, Video, Report)     │
    └──────────────────────────────────────────┘
```

**跨行业共识**:

1. IR 是单点真相 — 所有下游只读这一份
2. 字段 optional — 消费者静默忽略不理解/不需要的字段
3. Progressive enrichment — 第一遍不完整，后续遍补全
4. 结构验证 + 语义验证双层 — 致命违反 = 中止
5. 纯函数 compiler — IR → artifacts，无副作用
6. 后绑定解析 — 交叉引用/伏笔允许延迟 closure

---

## 八、三个工作流的最终对比

| 维度 | 现有工作流 | 建议工作流 | 文档工作流 |
|------|-----------|-----------|-----------|
| **参考系统** | 无 | Pandoc AST + Style Dictionary | MLIR + Sphinx + Protobuf |
| **IR 存在?** | 否（3 套散落 JSON） | 是（project_ir.json） | 是（IR + Graph + Cue） |
| **数据模型** | 各自定义 | Pydantic BaseModel | Pydantic + Graph edges |
| **富化策略** | 一次性 LLM | Phase 0→2 富化 | Phase 0→4 富化 |
| **验证** | 仅 validate stage | 结构 + 语义双层 | + foreshadow ledger + edge check |
| **LLM 调用** | 3 次独立 | 1 次三轴 | 2 次（Graph + Cue） |
| **扩展性** | 加字段 = 改 3 处 | 加轴 = 加字段 | 加轴 = 加 Dialect |
| **实现成本** | 已完成 | 2-3 天 | 5-7 天 |

---

## 九、调研来源

### 编译器

1. LLVM — *LLVM: A Compilation Framework for Lifelong Program Analysis & Transformation* (Lattner, 2004)
2. MLIR — *MLIR: A Compiler Infrastructure for the End of Moore's Law* (Lattner et al., 2021)
3. WebAssembly — Core Specification, Binary Format and Text Format

### 文档工具

4. Pandoc — `pandoc-types` (`Text.Pandoc.Definition`), Pandoc Filters Guide
5. Sphinx — Build Phases API (`sphinx.builders.Builder`), docutils node tree
6. DITA — OASIS DITA 1.3 Specification, multi-map conditional processing
7. Hugo — `hugolib/page__state.go`, Goldmark Markdown → pageState pipeline

### Schema 工具

8. Protobuf — `descriptor.proto`, CodeGenerator plugin interface, `insertion_point` mechanism
9. OpenAPI — oagen (TypeScript), oag-core (Rust, 6-phase transform), ploidy-core (arena + cook pipeline)

### 设计系统

10. Style Dictionary (Amazon) — 6-stage pipeline: parse → preprocess → expand → transform → resolve → format
11. Mozilla Firefox Design System — Multi-surface theming, `@base` workaround, media query generation

### 游戏引擎

12. Bevy ECS — Component (pure data) + System (query, transform) + ECB (deferred mutation)
13. Unity DOTS — Blittable component data, System groups (Initialization → Simulation → Presentation), Burst jobs
14. Naninovel / YarnSpinner / Sabi — Author-time IR vs Runtime State separation
