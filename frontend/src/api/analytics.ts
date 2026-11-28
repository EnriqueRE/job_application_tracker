import { keepPreviousData, useQuery } from '@tanstack/vue-query'
import { computed, toValue, type MaybeRefOrGetter } from 'vue'

import { APPLICATIONS_KEY } from './applications'
import { api, type Schemas } from './client'
import { unwrap } from './errors'

export type Analytics = Schemas['AnalyticsRead']
export type Funnel = Schemas['FunnelRead']

export interface AnalyticsRange {
  /** `YYYY-MM-DD`, inclusive; empty for no lower bound. */
  from?: string
  /** `YYYY-MM-DD`, inclusive; empty for no upper bound. */
  to?: string
}

export function fetchAnalytics(range: AnalyticsRange = {}): Promise<Analytics> {
  const query: { applied_from?: string; applied_to?: string } = {}
  if (range.from) query.applied_from = range.from
  if (range.to) query.applied_to = range.to
  return unwrap(api.GET('/api/analytics', { params: { query } }))
}

/**
 * Analytics for the applied-date `range` (reactive). Keyed under the Application queries so
 * any change to an Application refreshes it.
 */
export function useAnalytics(range: MaybeRefOrGetter<AnalyticsRange> = {}) {
  return useQuery({
    queryKey: computed(() => [...APPLICATIONS_KEY, 'analytics', { ...toValue(range) }] as const),
    queryFn: () => fetchAnalytics(toValue(range)),
    placeholderData: keepPreviousData,
  })
}

/** A rate as a whole percentage ("38%"), or an en dash when there is nothing to divide by. */
export function formatRate(rate: number | null | undefined): string {
  return rate == null ? '–' : `${Math.round(rate * 100)}%`
}
