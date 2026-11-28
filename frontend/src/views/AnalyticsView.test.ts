import { QueryClient, VueQueryPlugin } from '@tanstack/vue-query'
import { flushPromises, mount } from '@vue/test-utils'
import { describe, expect, it } from 'vitest'
import { createMemoryHistory } from 'vue-router'

import type { Schemas } from '@/api/client'
import App from '@/App.vue'
import { createAppRouter } from '@/router'
import { requestsMade, stubApi } from '@/test/fakeApi'

type Funnel = Schemas['FunnelRead']

const STAGES = [
  'applied',
  'screening',
  'interview',
  'technical_interview',
  'final_interview',
  'offer',
] as const

function makeFunnel(applications: number, reached: number[], rates: (number | null)[]): Funnel {
  return {
    applications,
    stages: STAGES.map((stage, index) => ({ stage, reached: reached[index] ?? 0 })),
    response_rate: rates[0] ?? null,
    interview_rate: rates[1] ?? null,
    offer_rate: rates[2] ?? null,
  }
}

const EMPTY = makeFunnel(0, [], [null, null, null])

const ANALYTICS: Schemas['AnalyticsRead'] = {
  funnel: makeFunnel(10, [8, 3, 2, 1, 1, 0], [0.375, 0.25, 0]),
  by_channel: [
    { channel: 'linkedin', funnel: makeFunnel(6, [6, 2, 1], [1 / 3, 1 / 6, 0]) },
    { channel: 'company_website', funnel: makeFunnel(2, [2, 1, 1], [0.5, 0.5, 0]) },
    { channel: 'job_portal', funnel: EMPTY },
    { channel: 'recruiting_firm', funnel: EMPTY },
    { channel: 'other', funnel: makeFunnel(2, [], [null, null, null]) },
  ],
  with_referral: makeFunnel(1, [1, 1, 1], [1, 1, 0]),
  without_referral: makeFunnel(9, [7, 2, 1], [2 / 7, 1 / 7, 0]),
  weekly: [
    { week_start: '2026-11-02', applications: 3 },
    { week_start: '2026-11-09', applications: 0 },
    { week_start: '2026-11-16', applications: 5 },
  ],
  without_applied_date: 2,
  applied_from: null,
  applied_to: null,
}

async function mountAnalytics() {
  const fetchMock = stubApi({ 'GET /api/analytics': () => Response.json(ANALYTICS) })
  const router = createAppRouter(createMemoryHistory())
  await router.push('/analytics')
  const queryClient = new QueryClient({ defaultOptions: { queries: { retry: false } } })
  const wrapper = mount(App, { global: { plugins: [router, [VueQueryPlugin, { queryClient }]] } })
  await flushPromises()
  return { wrapper, fetchMock }
}

describe('Analytics screen', () => {
  it('shows the three rates and how far Applications got', async () => {
    const { wrapper } = await mountAnalytics()

    const rates = wrapper.get('[data-testid="rates"]').text()
    expect(rates).toContain('Response Rate')
    expect(rates).toContain('38%')
    expect(rates).toContain('Interview Rate')
    expect(rates).toContain('25%')
    expect(rates).toContain('Offer Rate')
    expect(rates).toContain('0%')

    const stages = wrapper.get('[data-testid="funnel"]').findAll('li')
    expect(stages.map((stage) => stage.get('span').text())).toEqual([
      'Applied',
      'Screening',
      'Interview',
      'Technical interview',
      'Final interview',
      'Offer',
    ])
    expect(stages[1]!.text()).toContain('3')
    expect(stages[1]!.text()).toContain('38%')
  })

  it('compares Channels and Referrals, with a dash where nothing was applied for', async () => {
    const { wrapper } = await mountAnalytics()

    const channels = wrapper.get('[data-testid="by-channel"]').findAll('tbody tr')
    expect(channels.map((row) => row.get('th').text())).toEqual([
      'LinkedIn',
      'Company website',
      'Job portal',
      'Recruiting firm',
      'Other',
    ])
    expect(channels[0]!.text()).toContain('33%')
    expect(channels[2]!.text()).toContain('–')

    const referral = wrapper.get('[data-testid="by-referral"]').findAll('tbody tr')
    expect(referral[0]!.text()).toContain('With a Referral')
    expect(referral[0]!.text()).toContain('100%')
    expect(referral[1]!.text()).toContain('Without')
  })

  it('charts Applications per week and counts the undated ones', async () => {
    const { wrapper } = await mountAnalytics()

    const weeks = wrapper.get('[data-testid="weekly"]').findAll('[role="listitem"]')
    expect(weeks).toHaveLength(3)
    expect(weeks[2]!.attributes('aria-label')).toContain('5 Applications')

    await weeks[0]!.trigger('mouseenter')
    expect(wrapper.get('[role="tooltip"]').text()).toContain('3')

    expect(wrapper.text()).toContain('2 Applications have no applied date')
  })

  it('notes that history before the import is incomplete', async () => {
    const { wrapper } = await mountAnalytics()

    expect(wrapper.get('[data-testid="history-note"]').text()).toContain('Log the missing')
  })

  it('asks for the applied-date range chosen', async () => {
    const { wrapper, fetchMock } = await mountAnalytics()

    await wrapper.get('input[name="applied_from"]').setValue('2026-11-01')
    await wrapper.get('input[name="applied_to"]').setValue('2026-11-30')
    await flushPromises()

    expect(requestsMade(fetchMock)).toContain(
      'GET /api/analytics?applied_from=2026-11-01&applied_to=2026-11-30',
    )
  })
})
