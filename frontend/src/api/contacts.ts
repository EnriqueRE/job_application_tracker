import { keepPreviousData, useMutation, useQuery, useQueryClient } from '@tanstack/vue-query'
import { computed, toValue, type MaybeRefOrGetter } from 'vue'

import { api, type Schemas } from './client'
import { ApiError, unwrap, unwrapEmpty } from './errors'

export type Contact = Schemas['ContactRead']
export type ContactDetail = Schemas['ContactDetail']
export type ContactCreate = Schemas['ContactCreate']
export type ContactUpdate = Schemas['ContactUpdate']
export type Involvement = Schemas['InvolvementRead']
export type InvolvementKind = Schemas['InvolvementKind']

/** Display labels for every Involvement kind, in the order forms offer them. */
export const INVOLVEMENT_KIND_LABELS: Record<InvolvementKind, string> = {
  recruiter: 'Recruiter',
  hiring_manager: 'Hiring manager',
  interviewer: 'Interviewer',
  referral: 'Referral',
  outreach: 'Outreach',
  other: 'Other',
}

export const INVOLVEMENT_KINDS = Object.keys(INVOLVEMENT_KIND_LABELS) as InvolvementKind[]

export interface ContactFilters {
  /** Case-insensitive substring of the name. */
  q?: string
  /** Only Contacts who work at this Organization now. */
  organizationId?: number
}

export function fetchContacts(filters: ContactFilters = {}): Promise<Contact[]> {
  const query: { q?: string; organization_id?: number } = {}
  if (filters.q?.trim()) query.q = filters.q.trim()
  if (filters.organizationId !== undefined) query.organization_id = filters.organizationId
  return unwrap(api.GET('/api/contacts', { params: { query } }))
}

export function fetchContact(id: number): Promise<ContactDetail> {
  return unwrap(api.GET('/api/contacts/{contact_id}', { params: { path: { contact_id: id } } }))
}

export function createContact(body: ContactCreate): Promise<ContactDetail> {
  return unwrap(api.POST('/api/contacts', { body }))
}

export function updateContact(id: number, body: ContactUpdate): Promise<ContactDetail> {
  return unwrap(
    api.PATCH('/api/contacts/{contact_id}', { params: { path: { contact_id: id } }, body }),
  )
}

export function deleteContact(id: number): Promise<void> {
  return unwrapEmpty(
    api.DELETE('/api/contacts/{contact_id}', { params: { path: { contact_id: id } } }),
  )
}

export function fetchInvolvements(applicationId: number): Promise<Involvement[]> {
  return unwrap(
    api.GET('/api/applications/{application_id}/involvements', {
      params: { path: { application_id: applicationId } },
    }),
  )
}

export function addInvolvements(
  applicationId: number,
  contactId: number,
  kinds: InvolvementKind[],
): Promise<Involvement[]> {
  return unwrap(
    api.POST('/api/applications/{application_id}/involvements', {
      params: { path: { application_id: applicationId } },
      body: { contact_id: contactId, kinds },
    }),
  )
}

export function removeInvolvement(applicationId: number, involvementId: number): Promise<void> {
  return unwrapEmpty(
    api.DELETE('/api/applications/{application_id}/involvements/{involvement_id}', {
      params: { path: { application_id: applicationId, involvement_id: involvementId } },
    }),
  )
}

/** Root query key for Contacts and Involvements; invalidate it after any change to either. */
export const CONTACTS_KEY = ['contacts'] as const

/** Contacts matching `filters` (reactive), ordered by name. */
export function useContacts(filters: MaybeRefOrGetter<ContactFilters> = {}) {
  return useQuery({
    queryKey: computed(() => [...CONTACTS_KEY, 'list', { ...toValue(filters) }] as const),
    queryFn: () => fetchContacts(toValue(filters)),
    placeholderData: keepPreviousData,
  })
}

/** One Contact with their Involvements; disabled while `id` is undefined. */
export function useContact(id: MaybeRefOrGetter<number | undefined>) {
  return useQuery({
    queryKey: computed(() => [...CONTACTS_KEY, 'detail', toValue(id)] as const),
    queryFn: () => fetchContact(toValue(id)!),
    enabled: computed(() => toValue(id) !== undefined),
  })
}

/** Who is involved in an Application and how. */
export function useInvolvements(applicationId: MaybeRefOrGetter<number>) {
  return useQuery({
    queryKey: computed(() => [...CONTACTS_KEY, 'involvements', toValue(applicationId)] as const),
    queryFn: () => fetchInvolvements(toValue(applicationId)),
  })
}

/** A mutation on Contacts or Involvements; refreshes every Contact query after. */
function useContactChange<TResult, TVariables>(
  mutationFn: (variables: TVariables) => Promise<TResult>,
) {
  const queryClient = useQueryClient()
  return useMutation<TResult, ApiError, TVariables>({
    mutationFn,
    onSuccess: () => queryClient.invalidateQueries({ queryKey: CONTACTS_KEY }),
  })
}

export function useCreateContact() {
  return useContactChange(createContact)
}

/** Variables: `{id, changes}`. */
export function useUpdateContact() {
  return useContactChange(({ id, changes }: { id: number; changes: ContactUpdate }) =>
    updateContact(id, changes),
  )
}

/** Variables: the Contact id. Their Involvements go with them. */
export function useDeleteContact() {
  return useContactChange(deleteContact)
}

/** Variables: `{contactId, kinds}`; all of them are added or none (409 on a repeat). */
export function useAddInvolvements(applicationId: MaybeRefOrGetter<number>) {
  return useContactChange(({ contactId, kinds }: { contactId: number; kinds: InvolvementKind[] }) =>
    addInvolvements(toValue(applicationId), contactId, kinds),
  )
}

/** Variables: the Involvement id. */
export function useRemoveInvolvement(applicationId: MaybeRefOrGetter<number>) {
  return useContactChange((involvementId: number) =>
    removeInvolvement(toValue(applicationId), involvementId),
  )
}
