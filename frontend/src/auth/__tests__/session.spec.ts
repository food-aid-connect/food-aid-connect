import { beforeEach, describe, expect, it, vi } from 'vitest'
import { getApiMe, postApiLogin, postApiLogout, type UserOutSchema } from '@/api/generated'

vi.mock('@/api/generated', () => ({
  getApiMe: vi.fn(),
  postApiLogin: vi.fn(),
  postApiLogout: vi.fn(),
}))

const user: UserOutSchema = { id: 1, email: 'donor@example.com', role: 'donor' }
const credentials = { email: user.email, password: 'example-password' }
const restored = { data: user, error: undefined, response: new Response() }
const unauthorized = {
  data: undefined,
  error: { message: 'Unauthorized' },
  response: new Response(null, { status: 401 }),
}
const serverFailure = {
  data: undefined,
  error: { message: 'Server error' },
  response: new Response(null, { status: 500 }),
}

let session: (typeof import('../session'))['session']

beforeEach(async () => {
  vi.resetAllMocks()
  vi.resetModules()
  // Reload the singleton so each test gets fresh refs and a fresh restoration promise.
  const module = await import('../session')
  session = module.session
})

describe('session restoration', () => {
  it('restores a signed-in user', async () => {
    vi.mocked(getApiMe).mockResolvedValue(restored)

    await session.initializeSession()

    expect(session.user.value).toEqual(user)
    expect(session.restoreFailed.value).toBe(false)
  })

  it('treats HTTP 401 as signed out', async () => {
    vi.mocked(getApiMe).mockResolvedValue(unauthorized)

    await session.initializeSession()

    expect(session.user.value).toBeNull()
    expect(session.restoreFailed.value).toBe(false)
  })

  it.each([
    { reason: 'HTTP 500', result: serverFailure },
    { reason: 'a network error', result: { data: undefined, error: { message: 'Failed to fetch' } } },
  ])('records restoration failure after $reason', async ({ result }) => {
    vi.mocked(getApiMe).mockResolvedValue(result)

    await session.initializeSession()

    expect(session.user.value).toBeNull()
    expect(session.restoreFailed.value).toBe(true)
  })

  it('reuses the restoration promise during and after initialization', async () => {
    vi.mocked(getApiMe).mockResolvedValue(restored)

    const first = session.initializeSession()
    expect(session.initializeSession()).toBe(first)
    await first
    expect(session.initializeSession()).toBe(first)
    expect(getApiMe).toHaveBeenCalledTimes(1)
  })
})

describe('session login', () => {
  it('signs in the user and clears an earlier restoration failure', async () => {
    vi.mocked(getApiMe).mockResolvedValue(serverFailure)
    vi.mocked(postApiLogin).mockResolvedValue(restored)
    await session.initializeSession()
    expect(session.restoreFailed.value).toBe(true)

    expect(await session.login(credentials)).toBe(restored)

    expect(postApiLogin).toHaveBeenCalledExactlyOnceWith({ body: credentials })
    expect(session.user.value).toEqual(user)
    expect(session.restoreFailed.value).toBe(false)
  })

  it('returns the login failure and leaves the user signed out', async () => {
    vi.mocked(postApiLogin).mockResolvedValue(unauthorized)

    expect(await session.login(credentials)).toBe(unauthorized)

    expect(postApiLogin).toHaveBeenCalledExactlyOnceWith({ body: credentials })
    expect(session.user.value).toBeNull()
  })
})

describe('session logout', () => {
  beforeEach(async () => {
    vi.mocked(getApiMe).mockResolvedValue(restored)
    await session.initializeSession()
  })

  it('clears the user after a successful logout', async () => {
    vi.mocked(postApiLogout).mockResolvedValue({
      data: undefined,
      error: undefined,
      response: new Response(null, { status: 204 }),
    })

    expect(await session.logout()).toBe(true)

    expect(postApiLogout).toHaveBeenCalledTimes(1)
    expect(session.user.value).toBeNull()
  })

  it('clears the user when the server returns HTTP 401', async () => {
    vi.mocked(postApiLogout).mockResolvedValue(unauthorized)

    expect(await session.logout()).toBe(true)
    expect(session.user.value).toBeNull()
  })

  it('preserves the current user when logout fails', async () => {
    vi.mocked(postApiLogout).mockResolvedValue(serverFailure)

    expect(await session.logout()).toBe(false)
    expect(session.user.value).toEqual(user)
  })
})
