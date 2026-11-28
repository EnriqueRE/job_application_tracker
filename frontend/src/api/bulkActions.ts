import { useMutation, useQueryClient } from '@tanstack/vue-query'

import { APPLICATIONS_KEY } from './applications'
import { api, type Schemas } from './client'
import { ApiError, unwrap } from './errors'

export type BulkResult = Schemas['BulkResult']

/** `POST /api/applications/bulk/archive`: all of them or none. */
export function bulkArchive(applicationIds: number[]): Promise<BulkResult> {
  return unwrap(
    api.POST('/api/applications/bulk/archive', { body: { application_ids: applicationIds } }),
  )
}

function useBulkAction<Variables, Result>(action: (variables: Variables) => Promise<Result>) {
  const queryClient = useQueryClient()
  return useMutation<Result, ApiError, Variables>({
    mutationFn: action,
    onSuccess: () => queryClient.invalidateQueries({ queryKey: APPLICATIONS_KEY }),
  })
}

export function useBulkArchive() {
  return useBulkAction(bulkArchive)
}

/** `POST /api/applications/bulk/restore`: refused (409) while any of their Organizations is
 * Archived. */
export function bulkRestore(applicationIds: number[]): Promise<BulkResult> {
  return unwrap(
    api.POST('/api/applications/bulk/restore', { body: { application_ids: applicationIds } }),
  )
}

export function useBulkRestore() {
  return useBulkAction(bulkRestore)
}

export type BulkStatusChange = Schemas['BulkStatusChange']
export type BulkStatusResult = Schemas['BulkStatusResult']

/** `POST /api/applications/bulk/status`: adds the same status-bearing Application Event to
 * each; ones with a Status Override keep it and are listed in `kept_override_ids`. */
export function bulkChangeStatus(body: BulkStatusChange): Promise<BulkStatusResult> {
  return unwrap(api.POST('/api/applications/bulk/status', { body }))
}

export function useBulkChangeStatus() {
  return useBulkAction(bulkChangeStatus)
}
