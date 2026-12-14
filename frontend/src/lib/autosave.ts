/**
 * Autosave state machine, independent of Vue and of the editor so it can be unit-tested.
 *
 * - `change(patch)` merges pending edits and (re)starts the debounce timer.
 * - Only one save is in flight; edits made meanwhile are saved right after it returns.
 * - A revision conflict stops autosaving until the user resolves it (`resolve`).
 * - Network failures retry with backoff and the state says `offline`; nothing is dropped.
 */
export type SaveState = 'saved' | 'dirty' | 'saving' | 'offline' | 'conflict' | 'error'

export interface Patch { [k: string]: unknown }
export type SaveFn = (base: number, patch: Patch, keepMine: boolean) => Promise<{ ok: true; revision: number } | { ok: false; conflict: number }>

export interface AutosaverOptions {
  delay?: number
  retryDelays?: number[]
  onState?: (s: SaveState, info: { revision: number; conflictRevision?: number; error?: unknown }) => void
  timers?: { set: (fn: () => void, ms: number) => unknown; clear: (h: unknown) => void }
}

export class Autosaver {
  revision: number
  state: SaveState = 'saved'
  private pending: Patch | null = null
  private inFlight: Promise<void> | null = null
  private timer: unknown = null
  private attempt = 0
  private conflictRevision = 0
  private readonly delay: number
  private readonly retryDelays: number[]
  private readonly timers: NonNullable<AutosaverOptions['timers']>

  private readonly save: SaveFn
  private readonly opts: AutosaverOptions

  constructor(revision: number, save: SaveFn, opts: AutosaverOptions = {}) {
    this.revision = revision
    this.save = save
    this.opts = opts
    this.delay = opts.delay ?? 1200
    this.retryDelays = opts.retryDelays ?? [2000, 5000, 10000, 30000]
    this.timers = opts.timers ?? { set: (fn, ms) => setTimeout(fn, ms), clear: (h) => clearTimeout(h as ReturnType<typeof setTimeout>) }
  }

  get hasPending() { return this.pending !== null || this.inFlight !== null }

  change(patch: Patch) {
    this.pending = { ...(this.pending ?? {}), ...patch }
    if (this.state === 'conflict') return // keep collecting edits, never overwrite silently
    this.set(this.state === 'offline' ? 'offline' : 'dirty')
    this.schedule(this.delay)
  }

  /** Save now (e.g. on blur, route leave or Ctrl+S). Resolves when nothing is pending or a conflict stops it. */
  async flush(): Promise<void> {
    this.clearTimer()
    while (this.state !== 'conflict' && this.state !== 'error' && (this.pending || this.inFlight)) {
      if (this.inFlight) await this.inFlight
      else await this.run(false)
      if (this.state === 'offline') return
    }
  }

  /** After a conflict: `keepMine` re-sends pending edits over the server version; otherwise they are discarded. */
  async resolve(keepMine: boolean, serverRevision?: number) {
    this.revision = serverRevision ?? this.conflictRevision
    if (!keepMine) {
      this.pending = null
      this.set('saved')
      return
    }
    this.set('dirty')
    await this.run(true)
    await this.flush()
  }

  dispose() { this.clearTimer() }

  private schedule(ms: number) {
    this.clearTimer()
    this.timer = this.timers.set(() => { this.timer = null; void this.run(false) }, ms)
  }

  private clearTimer() {
    if (this.timer !== null) this.timers.clear(this.timer)
    this.timer = null
  }

  private async run(keepMine: boolean) {
    if (this.inFlight) { await this.inFlight; return }
    if (!this.pending) return
    const patch = this.pending
    this.pending = null
    this.set('saving')
    this.inFlight = (async () => {
      try {
        const r = await this.save(this.revision, patch, keepMine)
        this.attempt = 0
        if (r.ok) {
          this.revision = r.revision
          if (this.pending) { this.set('dirty'); this.schedule(this.delay) } else this.set('saved')
        } else {
          this.pending = { ...patch, ...(this.pending ?? {}) }
          this.conflictRevision = r.conflict
          this.set('conflict')
        }
      } catch (e) {
        this.pending = { ...patch, ...(this.pending ?? {}) }
        if (isNetwork(e)) {
          const wait = this.retryDelays[Math.min(this.attempt, this.retryDelays.length - 1)]!
          this.attempt++
          this.set('offline', e)
          this.schedule(wait)
        } else {
          this.set('error', e)
        }
      } finally {
        this.inFlight = null
      }
    })()
    await this.inFlight
  }

  /** After an `error` (e.g. a validation failure the user fixed), try again. */
  retry() {
    if (this.state !== 'error') return
    this.set('dirty')
    this.schedule(0)
  }

  private set(s: SaveState, error?: unknown) {
    this.state = s
    this.opts.onState?.(s, { revision: this.revision, conflictRevision: this.conflictRevision, error })
  }
}

function isNetwork(e: unknown): boolean {
  if (e instanceof TypeError) return true // fetch rejected: offline / connection refused
  const status = (e as { status?: number })?.status
  return status === 0 || (status !== undefined && (status >= 500 || status === 429))
}
