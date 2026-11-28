import { QueryClient, VueQueryPlugin } from '@tanstack/vue-query'
import { flushPromises, mount } from '@vue/test-utils'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { createMemoryHistory } from 'vue-router'

import type { Schemas } from '@/api/client'
import App from '@/App.vue'
import { createAppRouter } from '@/router'
import { makeApplication } from '@/test/applications'
import { requestsMade, stubApi, type RouteHandler } from '@/test/fakeApi'

type Application = Schemas['ApplicationRead']
type ApplicationStatus = Schemas['ApplicationStatus']

const STATUSES: ApplicationStatus[] = [
  'saved',
  'applied',
  'screening',
  'interview',
  'technical_interview',
  'final_interview',
  'offer',
  'rejected',
  'withdrawn',
  'closed',
  'no_response',
]

function counts(nonZero: Partial<Record<ApplicationStatus, number>> = {}) {
  return STATUSES.map((status) => ({ status, count: nonZero[status] ?? 0 }))
}

interface FakeBackend {
  applications?: Application[] | RouteHandler
  /** Extra routes, such as the Bulk Action endpoints. */
  routes?: Record<string, RouteHandler>
  due?: Application[]
  counts?: Schemas['StatusCount'][]
}

async function mountAt(path: string, backend: FakeBackend = {}) {
  const list = backend.applications ?? []
  const fetchMock = stubApi({
    'GET /api/applications': Array.isArray(list) ? () => Response.json(list) : list,
    'GET /api/applications/due': () => Response.json(backend.due ?? []),
    'GET /api/applications/status-counts': () => Response.json(backend.counts ?? counts()),
    ...backend.routes,
  })
  const router = createAppRouter(createMemoryHistory())
  await router.push(path)
  const queryClient = new QueryClient({ defaultOptions: { queries: { retry: false } } })
  const wrapper = mount(App, {
    global: { plugins: [router, [VueQueryPlugin, { queryClient }]] },
  })
  await flushPromises()
  return { wrapper, router, fetchMock }
}

describe('Applications list', () => {
  it('shows each Application as a row linking to its detail screen', async () => {
    const { wrapper } = await mountAt('/applications', {
      applications: [
        makeApplication({
          id: 7,
          organization: { id: 3, name: 'Globex', organization_type: 'company' },
          role: 'Staff Engineer',
          current_status: 'technical_interview',
          applied_at: '2026-10-02',
          next_action_at: '2026-11-20',
        }),
      ],
    })

    const table = wrapper.get('table')
    expect(table.findAll('thead th').map((th) => th.text())).toEqual([
      '',
      'Organization',
      'Role',
      'Pipeline Status',
      'Applied',
      'Next action',
    ])
    const cells = table
      .findAll('tbody tr')[0]!
      .findAll('td')
      .map((td) => td.text())
    expect(cells).toEqual([
      '',
      'Globex',
      'Staff Engineer',
      'Technical interview',
      '2026-10-02',
      '2026-11-20',
    ])
    expect(table.get('tbody tr a').attributes('href')).toBe('/applications/7')
  })

  describe('filters', () => {
    const listRequests = (fetchMock: Awaited<ReturnType<typeof mountAt>>['fetchMock']) =>
      requestsMade(fetchMock).filter((request) => request.startsWith('GET /api/applications?'))

    it('loads the filters from the URL and asks the API for them', async () => {
      const { wrapper, fetchMock } = await mountAt(
        '/applications?organization=glob&role=eng&status=offer&status=applied&archived=true',
      )

      expect(listRequests(fetchMock).at(-1)).toBe(
        'GET /api/applications?organization=glob&role=eng&status=offer&status=applied&include_archived=true',
      )
      expect(wrapper.get<HTMLInputElement>('input[name="organization"]').element.value).toBe('glob')
      expect(wrapper.get<HTMLInputElement>('input[name="role"]').element.value).toBe('eng')
      expect(wrapper.get<HTMLInputElement>('input[name="archived"]').element.checked).toBe(true)
    })

    it('filters by Channel, keeping it in the URL', async () => {
      const { wrapper, router, fetchMock } = await mountAt('/applications')

      await wrapper.get('select[name="channel"]').setValue('other')
      await flushPromises()

      expect(router.currentRoute.value.query).toMatchObject({ channel: 'other' })
      expect(listRequests(fetchMock).at(-1)).toBe('GET /api/applications?channel=other')

      await wrapper.get('select[name="channel"]').setValue('')
      await flushPromises()
      expect(router.currentRoute.value.query.channel).toBeUndefined()
    })

    it('puts typed text filters in the URL and refetches', async () => {
      const { wrapper, router, fetchMock } = await mountAt('/applications')

      await wrapper.get('input[name="role"]').setValue('staff')
      await flushPromises()

      expect(router.currentRoute.value.query).toMatchObject({ role: 'staff' })
      expect(listRequests(fetchMock).at(-1)).toBe('GET /api/applications?role=staff')
    })

    it('shows archived Applications only when asked, marking them', async () => {
      const archived = makeApplication({ role: 'Old', archived_at: '2026-10-30T09:00:00Z' })
      const { wrapper, router, fetchMock } = await mountAt('/applications', {
        applications: (_request, url) =>
          Response.json(url.searchParams.get('include_archived') === 'true' ? [archived] : []),
      })
      expect(wrapper.get('tbody').text()).toContain('No Applications match')

      await wrapper.get('input[name="archived"]').setValue(true)
      await flushPromises()

      expect(router.currentRoute.value.query).toMatchObject({ archived: 'true' })
      expect(listRequests(fetchMock).at(-1)).toBe('GET /api/applications?include_archived=true')
      expect(wrapper.get('tbody tr').text()).toContain('Archived')
    })
  })

  it('links to the form for a new Application', async () => {
    const { wrapper } = await mountAt('/applications')

    const link = wrapper.findAll('a').find((a) => a.text() === 'New Application')
    expect(link?.attributes('href')).toBe('/applications/new')
  })

  it('says so when no Application matches', async () => {
    const { wrapper } = await mountAt('/applications?role=nothing')

    expect(wrapper.get('tbody').text()).toContain('No Applications match these filters.')
  })

  it('follows back and forward through filter changes', async () => {
    const { wrapper, router } = await mountAt('/applications')

    await wrapper.get('input[name="archived"]').setValue(true)
    await flushPromises()
    router.back()
    await flushPromises()

    expect(router.currentRoute.value.query.archived).toBeUndefined()
    expect(wrapper.get<HTMLInputElement>('input[name="archived"]').element.checked).toBe(false)

    router.forward()
    await flushPromises()

    expect(wrapper.get<HTMLInputElement>('input[name="archived"]').element.checked).toBe(true)
  })

  describe('Due soon', () => {
    afterEach(() => {
      vi.useRealTimers()
    })

    it('lists upcoming and overdue next actions, marking the overdue ones', async () => {
      vi.useFakeTimers({ toFake: ['Date'] })
      vi.setSystemTime(new Date(2026, 10, 12, 9, 0))
      const { wrapper } = await mountAt('/applications', {
        due: [
          makeApplication({
            id: 4,
            organization: { id: 1, name: 'Initech', organization_type: 'company' },
            role: 'Platform Engineer',
            next_action_at: '2026-11-10',
            next_action_description: 'Send the take-home',
          }),
          makeApplication({
            id: 5,
            organization: { id: 2, name: 'Hooli', organization_type: 'company' },
            role: 'SRE',
            next_action_at: '2026-11-12',
          }),
        ],
      })

      const items = wrapper.get('[aria-label="Due soon"]').findAll('li')
      expect(items).toHaveLength(2)
      expect(items[0]!.text()).toContain('Initech')
      expect(items[0]!.text()).toContain('Platform Engineer')
      expect(items[0]!.text()).toContain('Send the take-home')
      expect(items[0]!.text()).toContain('Overdue')
      expect(items[0]!.get('a').attributes('href')).toBe('/applications/4')
      expect(items[1]!.text()).toContain('Hooli')
      expect(items[1]!.text()).toContain('Today')
      expect(items[1]!.text()).not.toContain('Overdue')
    })

    it("asks for what is due relative to the browser's local date", async () => {
      vi.useFakeTimers({ toFake: ['Date'] })
      vi.setSystemTime(new Date(2026, 10, 12, 23, 30))
      const { fetchMock } = await mountAt('/applications')

      expect(requestsMade(fetchMock)).toContain('GET /api/applications/due?today=2026-11-12')
    })

    it('stays out of the way when nothing is due', async () => {
      const { wrapper } = await mountAt('/applications', { due: [] })

      expect(wrapper.find('[aria-label="Due soon"]').exists()).toBe(false)
    })
  })

  describe('Pipeline Status counts', () => {
    const countButtons = (wrapper: Awaited<ReturnType<typeof mountAt>>['wrapper']) =>
      wrapper.get('[aria-label="Pipeline Status counts"]').findAll('button')

    it('shows how many Applications are in each Pipeline Status', async () => {
      const { wrapper } = await mountAt('/applications', {
        counts: counts({ applied: 4, offer: 1 }),
      })

      const texts = countButtons(wrapper).map((button) =>
        button
          .findAll('span')
          .map((span) => span.text())
          .join(' '),
      )
      expect(texts).toHaveLength(11)
      expect(texts[0]).toBe('Saved 0')
      expect(texts[1]).toBe('Applied 4')
      expect(texts[6]).toBe('Offer 1')
    })

    it('filters the table to a Pipeline Status when its count is clicked, and back', async () => {
      const { wrapper, router, fetchMock } = await mountAt('/applications', {
        counts: counts({ offer: 1 }),
      })
      const offer = () => countButtons(wrapper)[6]!

      await offer().trigger('click')
      await flushPromises()

      expect(router.currentRoute.value.query).toMatchObject({ status: 'offer' })
      expect(requestsMade(fetchMock)).toContain('GET /api/applications?status=offer')
      expect(offer().attributes('aria-pressed')).toBe('true')

      await offer().trigger('click')
      await flushPromises()

      expect(router.currentRoute.value.query.status).toBeUndefined()
      expect(offer().attributes('aria-pressed')).toBe('false')
    })

    it('adds and removes Pipeline Statuses from the filter one count at a time', async () => {
      const { wrapper, router, fetchMock } = await mountAt('/applications')
      const applied = () => countButtons(wrapper)[1]!
      const offer = () => countButtons(wrapper)[6]!

      await offer().trigger('click')
      await flushPromises()
      await applied().trigger('click')
      await flushPromises()

      expect(router.currentRoute.value.query.status).toEqual(['applied', 'offer'])
      expect(requestsMade(fetchMock)).toContain('GET /api/applications?status=applied&status=offer')
      expect(applied().attributes('aria-pressed')).toBe('true')
      expect(offer().attributes('aria-pressed')).toBe('true')

      await offer().trigger('click')
      await flushPromises()

      expect(router.currentRoute.value.query.status).toBe('applied')
      expect(offer().attributes('aria-pressed')).toBe('false')
    })
  })

  describe('sorting', () => {
    const applications = [
      makeApplication({ role: 'A', applied_at: '2026-10-01', next_action_at: null }),
      makeApplication({ role: 'B', applied_at: null, next_action_at: '2026-11-15' }),
      makeApplication({ role: 'C', applied_at: '2026-10-20', next_action_at: '2026-11-13' }),
    ]
    const roles = (wrapper: Awaited<ReturnType<typeof mountAt>>['wrapper']) =>
      wrapper.findAll('tbody tr').map((tr) => tr.findAll('td')[2]!.text())
    const headerButton = (wrapper: Awaited<ReturnType<typeof mountAt>>['wrapper'], label: string) =>
      wrapper.findAll('thead button').find((button) => button.text().startsWith(label))!

    it('shows the most recently applied first, undated last', async () => {
      const { wrapper } = await mountAt('/applications', { applications })

      expect(roles(wrapper)).toEqual(['C', 'A', 'B'])
    })

    it('sorts by a column when its header is clicked, keeping the sort in the URL', async () => {
      const { wrapper, router } = await mountAt('/applications', { applications })

      await headerButton(wrapper, 'Next action').trigger('click')
      await flushPromises()

      expect(router.currentRoute.value.query).toMatchObject({
        sort: 'next_action_at',
        order: 'asc',
      })
      expect(roles(wrapper)).toEqual(['C', 'B', 'A'])

      await headerButton(wrapper, 'Next action').trigger('click')
      await flushPromises()

      expect(router.currentRoute.value.query).toMatchObject({ order: 'desc' })
      expect(roles(wrapper)).toEqual(['B', 'C', 'A'])
    })

    it('restores the sort from the URL', async () => {
      const { wrapper } = await mountAt('/applications?sort=role&order=desc', { applications })

      expect(roles(wrapper)).toEqual(['C', 'B', 'A'])
      expect(headerButton(wrapper, 'Role').attributes('aria-label')).toContain('descending')
    })
  })
  describe('Bulk Actions', () => {
    type Wrapper = Awaited<ReturnType<typeof mountAt>>['wrapper']
    const rowCheckbox = (wrapper: Wrapper, role: string) =>
      wrapper.get(`input[type="checkbox"][aria-label="Select ${role}"]`)
    const bulkBar = (wrapper: Wrapper) => wrapper.find('[role="region"][aria-label="Bulk Actions"]')
    const bulkButton = (wrapper: Wrapper, label: string) =>
      bulkBar(wrapper)
        .findAll('button')
        .find((button) => button.text().startsWith(label))
    const bulkRequests = (fetchMock: Awaited<ReturnType<typeof mountAt>>['fetchMock']) =>
      fetchMock.mock.calls
        .map(([input]) => input as Request)
        .filter((request) => new URL(request.url).pathname.startsWith('/api/applications/bulk/'))

    const active = makeApplication({ id: 1, role: 'Alpha' })
    const alsoActive = makeApplication({ id: 2, role: 'Beta' })
    const archived = makeApplication({ id: 3, role: 'Gamma', archived_at: '2026-10-30T09:00:00Z' })

    it('selects every row on screen from the header, and clears the selection on a filter change', async () => {
      const { wrapper } = await mountAt('/applications', { applications: [active, alsoActive] })

      await wrapper.get('input[type="checkbox"][aria-label="Select all shown"]').setValue(true)

      expect(bulkBar(wrapper).text()).toContain('2 selected')
      expect(rowCheckbox(wrapper, 'Beta').element).toHaveProperty('checked', true)

      await wrapper.get('input[name="role"]').setValue('alp')
      await flushPromises()

      expect(bulkBar(wrapper).exists()).toBe(false)
      expect(rowCheckbox(wrapper, 'Alpha').element).toHaveProperty('checked', false)
    })

    it('archives the selected Active Applications in one request', async () => {
      const { wrapper, fetchMock } = await mountAt('/applications?archived=true', {
        applications: [active, alsoActive, archived],
        routes: {
          'POST /api/applications/bulk/archive': () => Response.json({ applications: [] }),
        },
      })
      fetchMock.mockClear()
      expect(bulkBar(wrapper).exists()).toBe(false)

      await rowCheckbox(wrapper, 'Alpha').setValue(true)
      await rowCheckbox(wrapper, 'Gamma').setValue(true)

      const archiveButton = bulkButton(wrapper, 'Archive')!
      expect(archiveButton.text()).toBe('Archive 1')
      await archiveButton.trigger('click')
      await flushPromises()

      const [request] = bulkRequests(fetchMock)
      expect(request?.method).toBe('POST')
      expect(new URL(request!.url).pathname).toBe('/api/applications/bulk/archive')
      expect(await request!.json()).toEqual({ application_ids: [1] })
      expect(requestsMade(fetchMock)).toContain('GET /api/applications?include_archived=true')
      expect(rowCheckbox(wrapper, 'Alpha').element).toHaveProperty('checked', true)
      expect(rowCheckbox(wrapper, 'Gamma').element).toHaveProperty('checked', true)
    })
    it('restores the selected Archived Applications, showing why when it is refused', async () => {
      const { wrapper, fetchMock } = await mountAt('/applications?archived=true', {
        applications: [active, archived],
        routes: {
          'POST /api/applications/bulk/restore': () =>
            Response.json({ detail: 'Acme is archived; restore it first' }, { status: 409 }),
        },
      })
      fetchMock.mockClear()

      await wrapper.get('input[type="checkbox"][aria-label="Select all shown"]').setValue(true)
      const restoreButton = bulkButton(wrapper, 'Restore')!
      expect(restoreButton.text()).toBe('Restore 1')
      await restoreButton.trigger('click')
      await flushPromises()

      const [request] = bulkRequests(fetchMock)
      expect(new URL(request!.url).pathname).toBe('/api/applications/bulk/restore')
      expect(await request!.json()).toEqual({ application_ids: [3] })
      expect(bulkBar(wrapper).get('[role="alert"]').text()).toContain(
        'Acme is archived; restore it first',
      )
    })
    it('changes the status of every selected Application after confirming, reporting kept overrides', async () => {
      const pinned = makeApplication({ id: 2, role: 'Beta', status_overridden: true })
      const { wrapper, fetchMock } = await mountAt('/applications', {
        applications: [active, pinned],
        routes: {
          'POST /api/applications/bulk/status': () =>
            Response.json({
              applications: [{ ...active, current_status: 'no_response' }, pinned],
              kept_override_ids: [2],
            }),
        },
      })
      fetchMock.mockClear()
      await wrapper.get('input[type="checkbox"][aria-label="Select all shown"]').setValue(true)

      await bulkButton(wrapper, 'Change status')!.trigger('click')
      const options = bulkBar(wrapper)
        .findAll('select[name="event_type"] option')
        .map((option) => option.attributes('value'))
      expect(options).not.toContain('note')
      expect(options).not.toContain('follow_up')
      expect(options).not.toContain('contacted')
      await bulkBar(wrapper).get('select[name="event_type"]').setValue('no_response')
      await bulkBar(wrapper).get('input[name="occurred_at"]').setValue('2026-11-20T09:00')
      await bulkBar(wrapper).get('input[name="notes"]').setValue('Gone quiet')
      await bulkBar(wrapper).get('form').trigger('submit')

      expect(bulkRequests(fetchMock)).toEqual([])
      expect(bulkBar(wrapper).text()).toContain('Add No response to 2 Applications?')
      await bulkButton(wrapper, 'Confirm')!.trigger('click')
      await flushPromises()

      const [request] = bulkRequests(fetchMock)
      expect(new URL(request!.url).pathname).toBe('/api/applications/bulk/status')
      expect(await request!.json()).toEqual({
        application_ids: [1, 2],
        event_type: 'no_response',
        occurred_at: new Date('2026-11-20T09:00').toISOString(),
        notes: 'Gone quiet',
      })
      expect(bulkBar(wrapper).get('[role="status"]').text()).toBe(
        '1 changed to No response; 1 kept their Status Override.',
      )
    })
  })
})
