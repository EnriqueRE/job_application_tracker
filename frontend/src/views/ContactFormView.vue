<script setup lang="ts">
import { computed } from 'vue'
import { useRouter } from 'vue-router'

import { useContact, type ContactDetail } from '@/api/contacts'
import ContactForm from '@/components/ContactForm.vue'
import PageHeader from '@/components/PageHeader.vue'

/** Create a Contact (no `id`) or edit the one with `id`. */
const props = defineProps<{ id?: string }>()

const router = useRouter()
const contactId = computed(() => (props.id === undefined ? undefined : Number(props.id)))
const { data: contact, isPending, error } = useContact(contactId)

const title = computed(() =>
  contactId.value === undefined
    ? 'New Contact'
    : contact.value
      ? `Edit ${contact.value.name}`
      : 'Edit Contact',
)

function openDetail(saved: ContactDetail) {
  void router.push(`/contacts/${saved.id}`)
}

function cancel() {
  void router.push(contactId.value === undefined ? '/contacts' : `/contacts/${contactId.value}`)
}
</script>

<template>
  <PageHeader :title="title" />
  <ContactForm v-if="contactId === undefined" @saved="openDetail" @cancel="cancel" />
  <p v-else-if="isPending" class="text-muted-foreground">Loading Contact…</p>
  <p v-else-if="error" role="alert" class="text-destructive">{{ error.message }}</p>
  <ContactForm
    v-else-if="contact"
    :key="contact.id"
    :contact="contact"
    @saved="openDetail"
    @cancel="cancel"
  />
</template>
