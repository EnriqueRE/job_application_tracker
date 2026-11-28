<script setup lang="ts">
import { computed } from 'vue'
import { useRouter } from 'vue-router'

import { useContacts } from '@/api/contacts'
import { useOrganization } from '@/api/organizations'
import OrganizationForm from '@/components/OrganizationForm.vue'
import PageHeader from '@/components/PageHeader.vue'

/** Create an Organization (no `id`) or edit the one with `id`. */
const props = defineProps<{ id?: string }>()

const router = useRouter()
const organizationId = computed(() => (props.id === undefined ? undefined : Number(props.id)))
const { data: organization, isPending, error } = useOrganization(organizationId)
const contactsQuery = useContacts(() => ({ organizationId: organizationId.value }))
const contacts = computed(() =>
  organizationId.value === undefined ? [] : (contactsQuery.data.value ?? []),
)

const title = computed(() =>
  organizationId.value === undefined
    ? 'New Organization'
    : organization.value
      ? `Edit ${organization.value.name}`
      : 'Edit Organization',
)

function backToList() {
  void router.push('/organizations')
}
</script>

<template>
  <PageHeader :title="title" />
  <OrganizationForm v-if="organizationId === undefined" @saved="backToList" @cancel="backToList" />
  <p v-else-if="isPending" class="text-muted-foreground">Loading Organization…</p>
  <p v-else-if="error" role="alert" class="text-destructive">{{ error.message }}</p>
  <OrganizationForm
    v-else-if="organization"
    :key="organization.id"
    :organization="organization"
    @saved="backToList"
    @cancel="backToList"
  />

  <section v-if="organization" class="mt-8 max-w-3xl space-y-3">
    <h2 class="text-lg font-semibold">Contacts</h2>
    <p v-if="contacts.length === 0" class="text-sm text-muted-foreground">
      Nobody works here among your Contacts.
    </p>
    <ul v-else class="space-y-1 text-sm" data-testid="organization-contacts">
      <li v-for="contact in contacts" :key="contact.id">
        <RouterLink :to="`/contacts/${contact.id}`" class="font-medium hover:underline">{{
          contact.name
        }}</RouterLink>
        <span v-if="contact.title" class="text-muted-foreground"> · {{ contact.title }}</span>
      </li>
    </ul>
  </section>
</template>
