// C-079（Phase 1-B）：用户视角生产状态摘要——纯投影派生，非 Runtime 状态。
// 独立模块以便 fixture 测试（GUI/progress.test.ts）；App.tsx 只消费结果。
export type ProgressInput = {
  generation_context: { input_source?: string } | null
  checkpoint: { stages: Record<string, string> } | null
  scenes?: { confirmed: number; total: number }
  review: unknown[]
  production: {
    timeline: { done: boolean; version: number; stale: boolean }
    render: { done: boolean; version: number; stale: boolean }
    final: { done: boolean; stale: boolean }
  }
}

export type ProductionProgressSummary = {
  repository: { ready: boolean }
  story: { ready: boolean }
  scenes: { confirmed: number; total: number }
  production: { version?: string }
  final: { ready: boolean }
}

export function deriveProgress(p: ProgressInput): ProductionProgressSummary {
  const render = p.production.render
  const timeline = p.production.timeline
  return {
    repository: { ready: !!p.generation_context?.input_source && p.checkpoint?.stages.normalize === 'done' },
    story: { ready: p.checkpoint?.stages.compile_storyboard === 'done' && (p.review ?? []).length > 0 },
    scenes: { confirmed: p.scenes?.confirmed ?? 0, total: p.scenes?.total ?? 0 },
    production: {
      // render 优先（不 stale）；render stale（落后于 timeline）或未渲染 → timeline 版本（A3）
      version: render.done && !render.stale
        ? `v${render.version}`
        : timeline.done ? `v${timeline.version}`
        : undefined,
    },
    final: { ready: p.production.final.done && !p.production.final.stale },
  }
}
