import { describe, expect, it } from 'vitest'
import { authFormErrors } from '../form-errors'

describe('authFormErrors', () => {
  const fallback = 'Could not submit the form.'
  const validationFallback = 'Check the information you entered and try again.'

  it('reports a connection failure when there is no HTTP status', () => {
    expect(authFormErrors(new TypeError('Failed to fetch'), undefined, fallback)).toEqual([
      'Could not connect to the server. Please try again.',
    ])
  })

  it.each([
    [401, 'Invalid email or password.'],
    [409, 'This email is already registered.'],
  ])('reports the message for HTTP %i', (status, message) => {
    expect(authFormErrors(undefined, status, fallback)).toEqual([message])
  })

  it('labels each HTTP 422 message for a known field', () => {
    const error = {
      detail: {
        json: {
          email: ['Invalid address.'],
          password: ['Too short.', 'Too common.'],
          role: ['Invalid choice.'],
        },
      },
    }

    expect(authFormErrors(error, 422, fallback)).toEqual([
      'Email: Invalid address.',
      'Password: Too short.',
      'Password: Too common.',
      'Role: Invalid choice.',
    ])
  })

  it.each([
    { error: undefined },
    { error: {} },
    { error: { detail: { query: { email: ['Invalid address.'] } } } },
    { error: { detail: { json: 'Invalid payload' } } },
    { error: { detail: { json: { email: 'Invalid address.' } } } },
    { error: { detail: { json: { email: [], password: [null, 123], username: ['Invalid.'] } } } },
  ])('uses the validation fallback for $error', ({ error }) => {
    expect(authFormErrors(error, 422, fallback)).toEqual([validationFallback])
  })

  it('ignores unknown fields and non-string messages alongside usable messages', () => {
    const error = {
      detail: {
        json: {
          username: ['Invalid.'],
          email: [null, 'Invalid address.', 123, { message: 'Invalid.' }],
        },
      },
    }

    expect(authFormErrors(error, 422, fallback)).toEqual(['Email: Invalid address.'])
  })

  it.each([400, 403, 500])('uses the supplied fallback for HTTP %i', (status) => {
    expect(authFormErrors({ message: 'Server error.' }, status, fallback)).toEqual([fallback])
  })
})
