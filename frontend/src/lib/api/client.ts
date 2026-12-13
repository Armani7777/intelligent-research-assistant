import createClient, { type Middleware } from 'openapi-fetch'
import type { components, paths } from './schema'

export type User = components['schemas']['User']
export type Project = components['schemas']['Project']

export interface ApiErrorBody { error: { code: string; message: string; fields: Record<string, string[]>; request_id: string } }

/** Error carrying the server's envelope; thrown by `unwrap`. */
export class ApiError extends Error {
  readonly status: number
  readonly body: ApiErrorBody['error']
  constructor(status: number, body: ApiErrorBody['error']) {
    super(body.message)
    this.status = status
    this.body = body
  }
}

function cookie(name: string): string | null {
  const m = document.cookie.match(new RegExp(`(?:^|; )${name}=([^;]*)`))
  return m ? decodeURIComponent(m[1]!) : null
}

const csrf: Middleware = {
  async onRequest({ request }) {
    if (!['GET', 'HEAD', 'OPTIONS'].includes(request.method)) {
      const token = cookie('csrftoken')
      if (token) request.headers.set('X-CSRFToken', token)
    }
    return request
  },
}

export const api = createClient<paths>({ baseUrl: '', credentials: 'same-origin' })
api.use(csrf)

/** Make sure the CSRF cookie exists before the first unsafe request. */
export async function ensureCsrf(): Promise<void> {
  if (!cookie('csrftoken')) await api.GET('/api/v1/auth/csrf')
}

export function unwrap<T>(r: { data?: T; error?: unknown; response: Response }): T {
  if (r.error !== undefined || !r.response.ok) {
    const body = (r.error as ApiErrorBody | undefined)?.error ?? { code: 'network_error', message: `Request failed (${r.response.status})`, fields: {}, request_id: r.response.headers.get('X-Request-ID') ?? '' }
    throw new ApiError(r.response.status, body)
  }
  return r.data as T
}
