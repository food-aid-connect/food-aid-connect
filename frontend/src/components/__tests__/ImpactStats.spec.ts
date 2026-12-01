// @vitest-environment jsdom

import { enableAutoUnmount, flushPromises, mount } from '@vue/test-utils'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { getApiMeStats, type PersonalStatsSchema } from '@/api/generated'
import ImpactStats from '../ImpactStats.vue'

vi.mock('@/api/generated', () => ({
  getApiMeStats: vi.fn(),
}))

const donorStats: PersonalStatsSchema = {
  role: 'donor',
  batches_posted: 7,
  batches_reserved_or_collected: 4,
  total_kg: 12.5,
}
const charityStats: PersonalStatsSchema = {
  role: 'charity',
  reservations: 3,
  total_kg: 9,
}

const getStats = vi.mocked(getApiMeStats<true>)

function statsResponse(data: PersonalStatsSchema) {
  return {
    data,
    request: new Request('http://localhost/api/me/stats'),
    response: new Response(),
  }
}

enableAutoUnmount(afterEach)
beforeEach(() => {
  getStats.mockReset()
})

describe('ImpactStats', () => {
  it('shows a loading status while the API request is pending', () => {
    getStats.mockReturnValue(new Promise(() => {}))
    const wrapper = mount(ImpactStats)

    expect(getStats).toHaveBeenCalledExactlyOnceWith({ throwOnError: true })
    expect(wrapper.get('[role="status"]').text()).toBe('Loading your impact…')
    expect(wrapper.find('dl').exists()).toBe(false)
  })

  it('shows donor batch counts and food weight', async () => {
    getStats.mockResolvedValue(statsResponse(donorStats))
    const wrapper = mount(ImpactStats)
    await flushPromises()

    expect(wrapper.find('[role="status"]').exists()).toBe(false)
    expect(wrapper.findAll('dt').map((term) => term.text())).toEqual([
      'Batches posted',
      'Batches reserved or collected',
      'Food reserved or collected',
    ])
    expect(wrapper.findAll('dd').map((value) => value.text())).toEqual(['7', '4', '12.5 kg'])
  })

  it('shows charity reservations and food weight', async () => {
    getStats.mockResolvedValue(statsResponse(charityStats))
    const wrapper = mount(ImpactStats)
    await flushPromises()

    expect(wrapper.findAll('dt').map((term) => term.text())).toEqual([
      'Reservations',
      'Food reserved or collected',
    ])
    expect(wrapper.findAll('dd').map((value) => value.text())).toEqual(['3', '9 kg'])
  })

  it('shows an error and retry button when the API fails', async () => {
    getStats.mockRejectedValue(new Error('Request failed'))
    const wrapper = mount(ImpactStats)
    await flushPromises()

    expect(wrapper.get('[role="alert"]').text()).toBe('Could not load your impact.')
    expect(wrapper.get('button').text()).toBe('Try again')
    expect(wrapper.find('[role="status"]').exists()).toBe(false)
    expect(wrapper.find('dl').exists()).toBe(false)
  })

  it('shows statistics and clears the error after a successful retry', async () => {
    getStats
      .mockRejectedValueOnce(new Error('Request failed'))
      .mockResolvedValueOnce(statsResponse(charityStats))
    const wrapper = mount(ImpactStats)
    await flushPromises()

    await wrapper.get('button').trigger('click')
    await flushPromises()

    expect(getStats).toHaveBeenCalledTimes(2)
    expect(wrapper.find('[role="alert"]').exists()).toBe(false)
    expect(wrapper.find('button').exists()).toBe(false)
    expect(wrapper.findAll('dd').map((value) => value.text())).toEqual(['3', '9 kg'])
  })
})
