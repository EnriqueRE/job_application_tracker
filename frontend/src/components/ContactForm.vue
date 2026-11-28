<script setup lang="ts">
import { computed, reactive, ref, useId } from 'vue'

import {
  useCreateContact,
  useUpdateContact,
  type ContactCreate,
  type ContactDetail,
  type ContactUpdate,
} from '@/api/contacts'
import OrganizationPicker, { type PickedOrganization } from '@/components/OrganizationPicker.vue'
import { Button } from '@/components/ui/button'
import { blankToNull } from '@/lib/text'

/**
 * Create or edit a Contact. Saves through the API itself and emits `saved` with the stored
 * Contact. Without `contact` it creates one, starting from `initialName` (handy for creating
 * one inline elsewhere).
 */
const props = withDefaults(
  defineProps<{ contact?: ContactDetail; initialName?: string; submitLabel?: string }>(),
  { contact: undefined, initialName: '', submitLabel: undefined },
)
const emit = defineEmits<{ saved: [contact: ContactDetail]; cancel: [] }>()

const source = props.contact
const organization = ref<PickedOrganization | undefined>(source?.organization ?? undefined)
const form = reactive({
  name: source?.name ?? props.initialName,
  title: source?.title ?? '',
  email: source?.email ?? '',
  phone: source?.phone ?? '',
  linkedin_url: source?.linkedin_url ?? '',
  notes: source?.notes ?? '',
})

const create = useCreateContact()
const update = useUpdateContact()
const nameError = ref<string>()
const saving = computed(() => create.isPending.value || update.isPending.value)
const serverError = computed(() => create.error.value?.message ?? update.error.value?.message)

function payload(): ContactCreate {
  return {
    name: form.name.trim(),
    title: blankToNull(form.title),
    organization_id: organization.value?.id ?? null,
    email: blankToNull(form.email),
    phone: blankToNull(form.phone),
    linkedin_url: blankToNull(form.linkedin_url),
    notes: blankToNull(form.notes, { keepWhitespace: true }),
  }
}

function changes(original: ContactDetail, next: ContactCreate): ContactUpdate {
  const before: Record<string, unknown> = {
    ...original,
    organization_id: original.organization?.id ?? null,
  }
  return Object.fromEntries(Object.entries(next).filter(([key, value]) => before[key] !== value))
}

function submit() {
  create.reset()
  update.reset()
  nameError.value = form.name.trim() ? undefined : 'Name is required.'
  if (nameError.value) return
  const body = payload()
  const onSuccess = (contact: ContactDetail) => emit('saved', contact)
  if (props.contact) {
    const diff = changes(props.contact, body)
    if (Object.keys(diff).length === 0) return emit('saved', props.contact)
    update.mutate({ id: props.contact.id, changes: diff }, { onSuccess })
  } else {
    create.mutate(body, { onSuccess })
  }
}

const textFields = [
  { key: 'title', label: 'Title', type: 'text', placeholder: 'Engineering Manager' },
  { key: 'email', label: 'Email', type: 'email', placeholder: 'name@example.com' },
  { key: 'phone', label: 'Phone', type: 'tel', placeholder: '' },
  { key: 'linkedin_url', label: 'LinkedIn URL', type: 'url', placeholder: 'https://…' },
] as const

const id = useId()
const inputClass =
  'h-9 w-full rounded-md border border-input bg-transparent px-3 text-sm shadow-xs outline-none focus-visible:border-ring focus-visible:ring-[3px] focus-visible:ring-ring/50 aria-invalid:border-destructive'
</script>

<template>
  <div class="grid max-w-3xl gap-4">
    <p
      v-if="serverError"
      role="alert"
      class="rounded-md border border-destructive/40 bg-destructive/10 px-3 py-2 text-sm text-destructive"
    >
      {{ serverError }}
    </p>

    <!-- Outside the <form>: creating an Organization inline renders a form of its own. -->
    <div class="max-w-xl">
      <OrganizationPicker v-model="organization" label="Organization (where they work now)" />
    </div>

    <form data-testid="contact-form" class="grid gap-4" novalidate @submit.prevent="submit">
      <div class="grid gap-4 sm:grid-cols-2">
        <div class="grid gap-1.5 sm:col-span-2">
          <label :for="`${id}-name`" class="text-sm font-medium">Name</label>
          <input
            :id="`${id}-name`"
            v-model="form.name"
            name="name"
            required
            maxlength="255"
            :aria-invalid="nameError ? 'true' : undefined"
            :aria-describedby="nameError ? `${id}-name-error` : undefined"
            :class="inputClass"
          />
          <p v-if="nameError" :id="`${id}-name-error`" class="text-sm text-destructive">
            {{ nameError }}
          </p>
        </div>
        <div v-for="field in textFields" :key="field.key" class="grid min-w-0 gap-1.5">
          <label :for="`${id}-${field.key}`" class="text-sm font-medium">{{ field.label }}</label>
          <input
            :id="`${id}-${field.key}`"
            v-model="form[field.key]"
            :name="field.key"
            :type="field.type"
            :placeholder="field.placeholder || undefined"
            :class="inputClass"
          />
        </div>
      </div>
      <div class="grid gap-1.5">
        <label :for="`${id}-notes`" class="text-sm font-medium">Notes</label>
        <textarea
          :id="`${id}-notes`"
          v-model="form.notes"
          name="notes"
          rows="4"
          class="rounded-md border border-input bg-transparent px-3 py-2 text-sm"
        />
      </div>
      <div class="flex gap-2">
        <Button type="submit" :disabled="saving">
          {{ submitLabel ?? (contact ? 'Save changes' : 'Create Contact') }}
        </Button>
        <Button type="button" variant="outline" @click="emit('cancel')">Cancel</Button>
      </div>
    </form>
  </div>
</template>
