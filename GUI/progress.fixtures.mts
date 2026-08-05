// C-079（Phase 1-B）A6：Progress Summary Fixture Matrix——可执行验证脚本。
// 无测试框架依赖（Frontend Validation Infrastructure 单独契约决策）；
// 运行：node GUI/progress.fixtures.mts
import assert from 'node:assert'
import { deriveProgress, type ProgressInput } from './progress.ts'

function base(): ProgressInput {
  return {
    generation_context: null,
    checkpoint: null,
    scenes: undefined,
    review: [],
    production: {
      timeline: { done: false, version: 0, stale: false },
      render: { done: false, version: 0, stale: false },
      final: { done: false, stale: false },
    },
  }
}

type Summary = ReturnType<typeof deriveProgress>

const cases: [string, ProgressInput, (s: Summary) => void][] = [
  // Case 1 Empty：无输入源/无 checkpoint → 全缺省
  ['Case 1 Empty', base(), (s) => {
    assert.equal(s.repository.ready, false)
    assert.equal(s.story.ready, false)
    assert.deepEqual(s.scenes, { confirmed: 0, total: 0 })
    assert.equal(s.production.version, undefined)
    assert.equal(s.final.ready, false)
  }],

  // Case 2 Understanding Complete：input_source + normalize done → Repository ✓，Story —
  ['Case 2 Understanding', (() => {
    const p = base()
    p.generation_context = { input_source: 'https://github.com/a/b' }
    p.checkpoint = { stages: { normalize: 'done' } }
    return p
  })(), (s) => {
    assert.equal(s.repository.ready, true)
    assert.equal(s.story.ready, false)
  }],

  // Case 3 Story Complete：compile_storyboard done + review 非空 → Story ✓
  ['Case 3 Story', (() => {
    const p = base()
    p.generation_context = { input_source: 'repo' }
    p.checkpoint = { stages: { normalize: 'done', compile_storyboard: 'done' } }
    p.review = [{ chapter_id: 'ch_01' }]
    return p
  })(), (s) => {
    assert.equal(s.repository.ready, true)
    assert.equal(s.story.ready, true)
    assert.deepEqual(s.scenes, { confirmed: 0, total: 0 })
  }],

  // Case 4 Production：scenes 8/8 + render v1（不 stale）→ Scenes 8/8，Production v1（render 优先）
  ['Case 4 Production', (() => {
    const p = base()
    p.generation_context = { input_source: 'repo' }
    p.checkpoint = { stages: { normalize: 'done', compile_storyboard: 'done' } }
    p.review = [{}]
    p.scenes = { confirmed: 8, total: 8 }
    p.production.timeline = { done: true, version: 2, stale: false }
    p.production.render = { done: true, version: 1, stale: false }
    return p
  })(), (s) => {
    assert.equal(s.repository.ready, true)
    assert.equal(s.story.ready, true)
    assert.deepEqual(s.scenes, { confirmed: 8, total: 8 })
    assert.equal(s.production.version, 'v1')
  }],

  // A3 场景：timeline v2 + render v1 stale → Production v2（render stale fallback timeline）
  ['A3 render stale fallback', (() => {
    const p = base()
    p.generation_context = { input_source: 'repo' }
    p.checkpoint = { stages: { normalize: 'done', compile_storyboard: 'done' } }
    p.review = [{}]
    p.scenes = { confirmed: 8, total: 8 }
    p.production.timeline = { done: true, version: 2, stale: false }
    p.production.render = { done: true, version: 1, stale: true }
    return p
  })(), (s) => {
    assert.equal(s.production.version, 'v2')
  }],

  // Case 5 Final stale：final.done + stale → 不显示 Ready（需更新）
  ['Case 5 Final stale', (() => {
    const p = base()
    p.production.timeline = { done: true, version: 2, stale: false }
    p.production.render = { done: true, version: 2, stale: false }
    p.production.final = { done: true, stale: true }
    return p
  })(), (s) => {
    assert.equal(s.final.ready, false)
    assert.equal(s.production.version, 'v2')
  }],

  // Final ready：final.done + 不 stale → Ready
  ['Final ready', (() => {
    const p = base()
    p.production.timeline = { done: true, version: 2, stale: false }
    p.production.render = { done: true, version: 2, stale: false }
    p.production.final = { done: true, stale: false }
    return p
  })(), (s) => {
    assert.equal(s.final.ready, true)
  }],
]

let passed = 0
for (const [name, input, check] of cases) {
  check(deriveProgress(input))
  passed += 1
  console.log(`PASS ${name}`)
}
console.log(`\n${passed}/${cases.length} fixture cases passed`)
