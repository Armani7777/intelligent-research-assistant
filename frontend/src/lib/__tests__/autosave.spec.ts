import { describe, expect, it, vi } from 'vitest'
import { Autosaver, type SaveFn, type SaveState } from '@/lib/autosave'

function fakeTimers() {
  const q: { fn: () => void; ms: number; id: number }[] = []
  let n = 0
  return {
    q,
    timers: { set: (fn: () => void, ms: number) => { q.push({ fn, ms, id: ++n }); return n }, clear: (h: unknown) => { const i = q.findIndex((t) => t.id === h); if (i >= 0) q.splice(i, 1) } },
    async fire() { const t = q.shift(); t?.fn(); await new Promise((r) => setTimeout(r, 0)) },
  }
}

describe('Autosaver', () => {
  it('debounces edits into one save and tracks the revision', async () => {
    const t = fakeTimers()
    const save = vi.fn<SaveFn>(async (base) => ({ ok: true, revision: base + 1 }))
    const states: SaveState[] = []
    const a = new Autosaver(1, save, { timers: t.timers, onState: (s) => states.push(s) })
    a.change({ title: 'A' })
    a.change({ content: 1 })
    expect(t.q).toHaveLength(1)
    await t.fire()
    expect(save).toHaveBeenCalledOnce()
    expect(save).toHaveBeenCalledWith(1, { title: 'A', content: 1 }, false)
    expect(a.revision).toBe(2)
    expect(states).toEqual(['dirty', 'dirty', 'saving', 'saved'])
  })

  it('stops on conflict, keeps edits, and keep-mine resends them with the server revision', async () => {
    const t = fakeTimers()
    const save = vi.fn<SaveFn>().mockResolvedValueOnce({ ok: false, conflict: 5 }).mockResolvedValue({ ok: true, revision: 6 })
    const a = new Autosaver(3, save, { timers: t.timers })
    a.change({ content: 'mine' })
    await t.fire()
    expect(a.state).toBe('conflict')
    a.change({ title: 'later edit' })
    expect(t.q).toHaveLength(0) // no autosave while in conflict
    await a.resolve(true)
    expect(save).toHaveBeenLastCalledWith(5, { content: 'mine', title: 'later edit' }, true)
    expect(a.state).toBe('saved')
    expect(a.revision).toBe(6)
  })

  it('discarding on conflict drops local edits and adopts the server revision', async () => {
    const t = fakeTimers()
    const a = new Autosaver(1, async () => ({ ok: false, conflict: 4 }), { timers: t.timers })
    a.change({ content: 'x' })
    await t.fire()
    await a.resolve(false, 4)
    expect(a.state).toBe('saved')
    expect(a.hasPending).toBe(false)
    expect(a.revision).toBe(4)
  })

  it('goes offline on network errors and retries without losing edits', async () => {
    const t = fakeTimers()
    const save = vi.fn<SaveFn>().mockRejectedValueOnce(new TypeError('Failed to fetch')).mockResolvedValue({ ok: true, revision: 2 })
    const a = new Autosaver(1, save, { timers: t.timers, retryDelays: [100] })
    a.change({ content: 'x' })
    await t.fire()
    expect(a.state).toBe('offline')
    expect(t.q[0]?.ms).toBe(100)
    await t.fire()
    expect(save).toHaveBeenLastCalledWith(1, { content: 'x' }, false)
    expect(a.state).toBe('saved')
  })

  it('a validation error stops autosave until retry', async () => {
    const t = fakeTimers()
    const save = vi.fn<SaveFn>().mockRejectedValueOnce(Object.assign(new Error('bad'), { status: 400 })).mockResolvedValue({ ok: true, revision: 2 })
    const a = new Autosaver(1, save, { timers: t.timers })
    a.change({ content: 'x' })
    await t.fire()
    expect(a.state).toBe('error')
    a.retry()
    await t.fire()
    expect(a.state).toBe('saved')
  })

  it('flush saves immediately and sends edits made during a save afterwards', async () => {
    const t = fakeTimers()
    let release!: () => void
    const save = vi.fn<SaveFn>()
      .mockImplementationOnce((b) => new Promise((r) => { release = () => r({ ok: true, revision: b + 1 }) }))
      .mockImplementation(async (b) => ({ ok: true, revision: b + 1 }))
    const a = new Autosaver(1, save, { timers: t.timers })
    a.change({ content: 1 })
    const f = a.flush()
    await Promise.resolve()
    a.change({ content: 2 })
    release()
    await f
    expect(save.mock.calls.map((c) => [c[0], c[1]])).toEqual([[1, { content: 1 }], [2, { content: 2 }]])
    expect(a.revision).toBe(3)
  })
})
