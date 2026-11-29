import { QueryClient, VueQueryPlugin } from '@tanstack/vue-query'
import { flushPromises, mount } from '@vue/test-utils'
import { describe, expect, it, vi } from 'vitest'
import { createMemoryHistory } from 'vue-router'

import App from './App.vue'
import { createAppRouter } from './router'

/** Answers each API path with a body of the shape that endpoint returns: the health
 * check an object, the list endpoints an (empty) array. A fresh Response per call, since a
 * body can be read only once. */
function fakeApi(input: RequestInfo | URL): Promise<Response> {
  const url = new URL(input instanceof Request ? input.url : String(input), 'http://test')
  const body = url.pathname === '/api/health' ? { status: 'ok', database: 'ok' } : []
  return Promise.resolve(Response.json(body))
}

async function mountAt(path: string) {
  vi.stubGlobal('fetch', vi.fn<typeof fetch>(fakeApi))
  const router = createAppRouter(createMemoryHistory())
  await router.push(path)
  const queryClient = new QueryClient({ defaultOptions: { queries: { retry: false } } })
  const wrapper = mount(App, {
    global: { plugins: [router, [VueQueryPlugin, { queryClient }]] },
  })
  await flushPromises()
  return { wrapper, router }
}

describe('App layout', () => {
  it('opens on the Applications page', async () => {
    const { wrapper, router } = await mountAt('/')

    expect(router.currentRoute.value.path).toBe('/applications')
    expect(wrapper.find('h1').text()).toBe('Applications')
  })

  it('navigates between Applications and Organizations', async () => {
    const { wrapper, router } = await mountAt('/applications')

    const nav = wrapper.get('nav')
    expect(nav.findAll('a').map((a) => a.text())).toEqual([
      'Applications',
      'Organizations',
      'Contacts',
      'Analytics',
    ])

    await nav.findAll('a')[1]!.trigger('click')
    await flushPromises()

    expect(router.currentRoute.value.path).toBe('/organizations')
    expect(wrapper.find('h1').text()).toBe('Organizations')
  })

  it('shows a not-found page for unknown paths', async () => {
    const { wrapper } = await mountAt('/nope')

    expect(wrapper.find('h1').text()).toBe('Page not found')
  })
})
