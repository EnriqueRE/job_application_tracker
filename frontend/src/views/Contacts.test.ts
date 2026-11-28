import { QueryClient, VueQueryPlugin } from '@tanstack/vue-query'
import { flushPromises, mount, type VueWrapper } from '@vue/test-utils'
import { describe, expect, it } from 'vitest'
import { createMemoryHistory } from 'vue-router'

import type { Schemas } from '@/api/client'
import App from '@/App.vue'
import { createAppRouter } from '@/router'
import { makeApplicationDetail } from '@/test/applications'
import { requestsMade, stubApi, type RouteHandler } from '@/test/fakeApi'

type ContactDetail = Schemas['ContactDetail']
type Involvement = Schemas['InvolvementRead']

const HAYS = { id: 7, name: 'Hays', organization_type: 'recruiting_firm' as const }

function makeContact(fields: Partial<ContactDetail> = {}): ContactDetail {
  return {
    id: 1,
    name: 'Jane Doe',
    title: 'Senior Recruiter',
    organization: HAYS,
    email: 'jane@hays.example',
    phone: null,
    linkedin_url: null,
    notes: null,
    created_at: '2026-11-01T10:00:00Z',
    updated_at: '2026-11-01T10:00:00Z',
    involvements: [],
    ...fields,
  }
}

function makeInvolvement(id: number, kind: Involvement['kind'], contact = makeContact()) {
  const read: Schemas['ContactRead'] = { ...contact }
  delete (read as Partial<ContactDetail>).involvements
  return { id, kind, contact: read }
}

async function mountAt(path: string, routes: Record<string, RouteHandler> = {}) {
  const fetchMock = stubApi(routes)
  const router = createAppRouter(createMemoryHistory())
  await router.push(path)
  const queryClient = new QueryClient({ defaultOptions: { queries: { retry: false } } })
  const wrapper = mount(App, { global: { plugins: [router, [VueQueryPlugin, { queryClient }]] } })
  await flushPromises()
  return { wrapper, router, fetchMock }
}

function button(scope: VueWrapper | ReturnType<VueWrapper['get']>, label: string) {
  const match = scope.findAll('button').find((b) => b.text() === label)
  if (!match) throw new Error(`No "${label}" button`)
  return match
}

function section(wrapper: VueWrapper, title: string) {
  const match = wrapper.findAll('section').find((s) => s.find('h2').text() === title)
  if (!match) throw new Error(`No "${title}" section`)
  return match
}

describe('Contacts screens', () => {
  it('lists Contacts with their title and Organization, searching by name', async () => {
    const { wrapper, fetchMock } = await mountAt('/contacts', {
      'GET /api/contacts': () => Response.json([makeContact()]),
    })

    expect(wrapper.get('h1').text()).toBe('Contacts')
    const row = wrapper.get('tbody tr')
    expect(row.text()).toContain('Jane Doe')
    expect(row.text()).toContain('Senior Recruiter')
    expect(row.text()).toContain('Hays')
    expect(row.get('a').attributes('href')).toBe('/contacts/1')

    await wrapper.get('input[type="search"]').setValue('jan')
    await flushPromises()
    expect(requestsMade(fetchMock)).toContain('GET /api/contacts?q=jan')
  })

  it('creates a Contact and opens their page', async () => {
    let posted: unknown
    const { wrapper, router } = await mountAt('/contacts/new', {
      'GET /api/organizations': () => Response.json([]),
      'POST /api/contacts': async (request) => {
        posted = await request.json()
        return Response.json(makeContact({ id: 9, name: 'Sam Lee', organization: null }), {
          status: 201,
        })
      },
      'GET /api/contacts/:id': () => Response.json(makeContact({ id: 9, name: 'Sam Lee' })),
    })

    await wrapper.get('input[name="name"]').setValue('  Sam Lee ')
    await wrapper.get('input[name="email"]').setValue('sam@example.com')
    await wrapper.get('form[data-testid="contact-form"]').trigger('submit')
    await flushPromises()

    expect(posted).toEqual({
      name: 'Sam Lee',
      title: null,
      organization_id: null,
      email: 'sam@example.com',
      phone: null,
      linkedin_url: null,
      notes: null,
    })
    expect(router.currentRoute.value.path).toBe('/contacts/9')
  })

  it('asks for a name before saving', async () => {
    const { wrapper, fetchMock } = await mountAt('/contacts/new', {
      'GET /api/organizations': () => Response.json([]),
    })

    await wrapper.get('form[data-testid="contact-form"]').trigger('submit')
    await flushPromises()

    expect(wrapper.text()).toContain('Name is required.')
    expect(requestsMade(fetchMock).filter((r) => r.startsWith('POST'))).toEqual([])
  })

  it("shows a Contact's Involvements grouped by Application", async () => {
    const application = {
      id: 3,
      role: 'Backend Engineer',
      organization: { id: 1, name: 'Acme', organization_type: 'company' as const },
      current_status: 'interview' as const,
      archived_at: null,
    }
    const { wrapper } = await mountAt('/contacts/1', {
      'GET /api/contacts/:id': () =>
        Response.json(
          makeContact({
            involvements: [
              { id: 1, kind: 'referral', application },
              { id: 2, kind: 'interviewer', application },
            ],
          }),
        ),
    })

    const item = wrapper.get('[data-testid="contact-involvements"] li')
    expect(item.text()).toContain('Backend Engineer at Acme')
    expect(item.text()).toContain('Referral, Interviewer')
    expect(item.get('a').attributes('href')).toBe('/applications/3')
  })

  it('deletes a Contact after confirming', async () => {
    const { wrapper, router, fetchMock } = await mountAt('/contacts/1', {
      'GET /api/contacts/:id': () => Response.json(makeContact()),
      'DELETE /api/contacts/:id': () => new Response(null, { status: 204 }),
      'GET /api/contacts': () => Response.json([]),
    })

    await button(wrapper, 'Delete').trigger('click')
    expect(wrapper.text()).toContain('Their Involvements go too; the Applications stay.')
    await button(wrapper, 'Delete Contact').trigger('click')
    await flushPromises()

    expect(requestsMade(fetchMock)).toContain('DELETE /api/contacts/1')
    expect(router.currentRoute.value.path).toBe('/contacts')
  })

  it("lists an Organization's Contacts on its page", async () => {
    const { wrapper, fetchMock } = await mountAt('/organizations/7', {
      'GET /api/organizations/:id': () =>
        Response.json({
          ...HAYS,
          industry: null,
          location: null,
          priority: 3,
          website_url: null,
          career_url: null,
          contact_url: null,
          notes: null,
          archived_at: null,
          created_at: '2026-11-01T10:00:00Z',
          updated_at: '2026-11-01T10:00:00Z',
        }),
      'GET /api/contacts': () => Response.json([makeContact()]),
    })

    expect(requestsMade(fetchMock)).toContain('GET /api/contacts?organization_id=7')
    expect(wrapper.get('[data-testid="organization-contacts"]').text()).toContain(
      'Jane Doe · Senior Recruiter',
    )
  })
})

describe('Contacts on an Application', () => {
  function mountApplication(routes: Record<string, RouteHandler>) {
    const application = makeApplicationDetail({ id: 3 })
    return mountAt('/applications/3', {
      'GET /api/applications/:id': () => Response.json(application),
      ...routes,
    })
  }

  it('lists who is involved and how', async () => {
    const { wrapper } = await mountApplication({
      'GET /api/applications/:id/involvements': () =>
        Response.json([makeInvolvement(1, 'recruiter'), makeInvolvement(2, 'interviewer')]),
    })

    const row = wrapper.get('[data-testid="application-contacts"] > li')
    expect(row.text()).toContain('Jane Doe')
    expect(row.text()).toContain('Senior Recruiter · Hays')
    expect(row.text()).toContain('Recruiter')
    expect(row.text()).toContain('Interviewer')
  })

  it('adds an existing Contact with the kinds chosen, leaving taken kinds disabled', async () => {
    let posted: unknown
    const { wrapper } = await mountApplication({
      'GET /api/applications/:id/involvements': () =>
        Response.json([makeInvolvement(1, 'referral')]),
      'GET /api/contacts': () => Response.json([makeContact()]),
      'POST /api/applications/:id/involvements': async (request) => {
        posted = await request.json()
        return Response.json([makeInvolvement(2, 'interviewer')], { status: 201 })
      },
    })
    const contacts = section(wrapper, 'Contacts')

    await button(contacts, 'Add Contact').trigger('click')
    await flushPromises()
    await contacts.get('[role="option"]').trigger('click')
    const referral = contacts.get('input[value="referral"]').element as HTMLInputElement
    expect(referral.disabled).toBe(true)
    await contacts.get('input[value="interviewer"]').setValue(true)
    await button(contacts, 'Add Involvement').trigger('click')
    await flushPromises()

    expect(posted).toEqual({ contact_id: 1, kinds: ['interviewer'] })
  })

  it('asks how they are involved before adding', async () => {
    const { wrapper, fetchMock } = await mountApplication({
      'GET /api/applications/:id/involvements': () => Response.json([]),
      'GET /api/contacts': () => Response.json([makeContact()]),
    })
    const contacts = section(wrapper, 'Contacts')

    await button(contacts, 'Add Contact').trigger('click')
    await flushPromises()
    await contacts.get('[role="option"]').trigger('click')
    await button(contacts, 'Add Involvement').trigger('click')
    await flushPromises()

    expect(contacts.text()).toContain('Choose how they are involved.')
    expect(requestsMade(fetchMock).filter((r) => r.startsWith('POST'))).toEqual([])
  })

  it('creates a new Contact inline when they are not there yet', async () => {
    const posted: unknown[] = []
    const { wrapper } = await mountApplication({
      'GET /api/applications/:id/involvements': () => Response.json([]),
      'GET /api/contacts': () => Response.json([]),
      'GET /api/organizations': () => Response.json([]),
      'POST /api/contacts': async (request) => {
        posted.push(await request.json())
        return Response.json(makeContact({ id: 5, name: 'Priya Shah', organization: null }), {
          status: 201,
        })
      },
      'POST /api/applications/:id/involvements': async (request) => {
        posted.push(await request.json())
        return Response.json([], { status: 201 })
      },
    })
    const contacts = section(wrapper, 'Contacts')

    await button(contacts, 'Add Contact').trigger('click')
    await contacts.get('input[name="contact_search"]').setValue('Priya Shah')
    await flushPromises()
    await button(contacts, 'Create new Contact “Priya Shah”').trigger('click')
    expect((contacts.get('input[name="name"]').element as HTMLInputElement).value).toBe(
      'Priya Shah',
    )
    await contacts.get('form[data-testid="contact-form"]').trigger('submit')
    await flushPromises()
    expect(contacts.get('[data-testid="selected-contact"]').text()).toBe('Priya Shah')

    await contacts.get('input[value="outreach"]').setValue(true)
    await button(contacts, 'Add Involvement').trigger('click')
    await flushPromises()

    expect(posted.at(-1)).toEqual({ contact_id: 5, kinds: ['outreach'] })
  })

  it('removes one Involvement', async () => {
    const { wrapper, fetchMock } = await mountApplication({
      'GET /api/applications/:id/involvements': () =>
        Response.json([makeInvolvement(1, 'recruiter'), makeInvolvement(2, 'interviewer')]),
      'DELETE /api/applications/:id/involvements/:involvementId': () =>
        new Response(null, { status: 204 }),
    })

    await wrapper
      .get('button[aria-label="Remove Interviewer Involvement of Jane Doe"]')
      .trigger('click')
    await flushPromises()

    expect(requestsMade(fetchMock)).toContain('DELETE /api/applications/3/involvements/2')
  })
})
