<script setup lang="ts">
import { computed, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'

import { APPLICATION_STATUS_LABELS } from '@/api/applications'
import { INVOLVEMENT_KIND_LABELS, useContact, useDeleteContact } from '@/api/contacts'
import PageHeader from '@/components/PageHeader.vue'
import { Button } from '@/components/ui/button'

const route = useRoute()
const router = useRouter()
const id = computed(() => Number(route.params.id))

const { data: contact, error, isPending } = useContact(id)
const remove = useDeleteContact()
const confirmingDelete = ref(false)

function deleteNow() {
  remove.mutate(id.value, { onSuccess: () => void router.push('/contacts') })
}

const facts = computed(() => {
  const value = contact.value
  if (!value) return []
  return [
    { label: 'Title', value: value.title },
    { label: 'Email', value: value.email, href: value.email && `mailto:${value.email}` },
    { label: 'Phone', value: value.phone, href: value.phone && `tel:${value.phone}` },
    { label: 'LinkedIn', value: value.linkedin_url, href: value.linkedin_url },
  ].filter((fact) => fact.value)
})

/** Involvements grouped by Application: "Backend Engineer at Acme · Referral, Interviewer". */
const applications = computed(() => {
  const groups = new Map<
    number,
    {
      application: NonNullable<typeof contact.value>['involvements'][number]['application']
      kinds: string[]
    }
  >()
  for (const involvement of contact.value?.involvements ?? []) {
    const group = groups.get(involvement.application.id) ?? {
      application: involvement.application,
      kinds: [],
    }
    group.kinds.push(INVOLVEMENT_KIND_LABELS[involvement.kind])
    groups.set(involvement.application.id, group)
  }
  return [...groups.values()]
})
</script>

<template>
  <p v-if="isPending" class="text-muted-foreground">Loading…</p>
  <p v-else-if="error" role="alert" class="text-destructive">{{ error.message }}</p>
  <article v-else-if="contact" class="min-w-0 space-y-8">
    <div>
      <PageHeader :title="contact.name">
        <template #actions>
          <Button as-child variant="outline" size="sm">
            <RouterLink :to="`/contacts/${contact.id}/edit`">Edit</RouterLink>
          </Button>
          <Button
            v-if="!confirmingDelete"
            variant="outline"
            size="sm"
            @click="
              () => {
                remove.reset()
                confirmingDelete = true
              }
            "
          >
            Delete
          </Button>
        </template>
      </PageHeader>
      <p v-if="contact.organization" class="text-muted-foreground">
        <RouterLink :to="`/organizations/${contact.organization.id}`" class="hover:underline">{{
          contact.organization.name
        }}</RouterLink>
      </p>
      <div
        v-if="confirmingDelete"
        class="mt-3 flex flex-wrap items-center gap-2 rounded-md border border-destructive/40 p-3"
      >
        <span class="text-sm">
          Delete {{ contact.name }}? Their Involvements go too; the Applications stay.
        </span>
        <Button
          variant="destructive"
          size="sm"
          :disabled="remove.isPending.value"
          @click="deleteNow"
        >
          Delete Contact
        </Button>
        <Button variant="ghost" size="sm" @click="confirmingDelete = false">Keep</Button>
        <p v-if="remove.error.value" role="alert" class="w-full text-sm text-destructive">
          {{ remove.error.value.message }}
        </p>
      </div>
    </div>

    <dl v-if="facts.length" class="grid max-w-xl grid-cols-[8rem_1fr] gap-x-4 gap-y-2 text-sm">
      <template v-for="fact in facts" :key="fact.label">
        <dt class="text-muted-foreground">{{ fact.label }}</dt>
        <dd class="min-w-0 break-words">
          <a v-if="fact.href" :href="fact.href" class="hover:underline">{{ fact.value }}</a>
          <template v-else>{{ fact.value }}</template>
        </dd>
      </template>
    </dl>

    <p v-if="contact.notes" class="max-w-3xl text-sm break-words whitespace-pre-line">
      {{ contact.notes }}
    </p>

    <section class="space-y-3">
      <h2 class="text-lg font-semibold">Involvements</h2>
      <p v-if="applications.length === 0" class="text-sm text-muted-foreground">
        Not involved in any Application yet.
      </p>
      <ul v-else class="space-y-2" data-testid="contact-involvements">
        <li v-for="{ application, kinds } in applications" :key="application.id" class="text-sm">
          <RouterLink :to="`/applications/${application.id}`" class="font-medium hover:underline">
            {{ application.role }} at {{ application.organization.name }}
          </RouterLink>
          <span class="text-muted-foreground">
            · {{ kinds.join(', ') }} · {{ APPLICATION_STATUS_LABELS[application.current_status] }}
            <template v-if="application.archived_at"> · Archived</template>
          </span>
        </li>
      </ul>
    </section>
  </article>
</template>
