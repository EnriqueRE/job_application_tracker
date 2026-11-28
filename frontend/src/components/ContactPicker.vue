<script setup lang="ts">
import { computed, ref, useId } from 'vue'

import { useContacts, type Contact } from '@/api/contacts'
import ContactForm from '@/components/ContactForm.vue'
import { Button } from '@/components/ui/button'

export type PickedContact = Pick<Contact, 'id' | 'name'>

/**
 * Choose a Contact by searching their name, or create a new one inline. Searching comes
 * first so an existing Contact is reused. Use with `v-model`. Renders its own `<form>`
 * while creating, so keep it outside other forms.
 */
const model = defineModel<PickedContact | undefined>({ required: true })

const query = ref('')
const creating = ref(false)
const { data: contacts, isFetching } = useContacts(() => ({ q: query.value }))
const options = computed(() => contacts.value ?? [])

function choose(contact: PickedContact) {
  model.value = { id: contact.id, name: contact.name }
  query.value = ''
  creating.value = false
}

const id = useId()
</script>

<template>
  <div class="grid gap-1.5">
    <label :for="`${id}-search`" class="text-sm font-medium">Contact</label>

    <div v-if="model" class="flex items-center gap-2">
      <span data-testid="selected-contact" class="text-sm font-medium">{{ model.name }}</span>
      <Button type="button" variant="outline" size="sm" @click="model = undefined">Change</Button>
    </div>

    <div v-else-if="creating" class="rounded-md border p-4">
      <p class="mb-3 text-sm font-medium">New Contact</p>
      <ContactForm
        :initial-name="query.trim()"
        submit-label="Create and use"
        @saved="choose"
        @cancel="creating = false"
      />
    </div>

    <template v-else>
      <input
        :id="`${id}-search`"
        v-model="query"
        name="contact_search"
        role="combobox"
        aria-autocomplete="list"
        :aria-controls="`${id}-options`"
        aria-expanded="true"
        autocomplete="off"
        placeholder="Search Contacts…"
        class="h-9 w-full rounded-md border border-input bg-transparent px-3 text-sm shadow-xs outline-none focus-visible:border-ring focus-visible:ring-[3px] focus-visible:ring-ring/50"
      />
      <ul
        :id="`${id}-options`"
        role="listbox"
        aria-label="Contact results"
        class="max-h-56 overflow-y-auto rounded-md border"
      >
        <li
          v-for="contact in options"
          :key="contact.id"
          role="option"
          aria-selected="false"
          tabindex="0"
          class="cursor-pointer px-3 py-1.5 text-sm hover:bg-accent focus:bg-accent focus:outline-none"
          @click="choose(contact)"
          @keydown.enter.prevent="choose(contact)"
          @keydown.space.prevent="choose(contact)"
        >
          {{ contact.name }}
          <span v-if="contact.organization || contact.title" class="text-muted-foreground">
            · {{ [contact.title, contact.organization?.name].filter(Boolean).join(', ') }}
          </span>
        </li>
        <li
          v-if="!isFetching && options.length === 0"
          class="px-3 py-1.5 text-sm text-muted-foreground"
        >
          No matching Contacts.
        </li>
      </ul>
      <div>
        <Button type="button" variant="outline" size="sm" @click="creating = true">
          {{ query.trim() ? `Create new Contact “${query.trim()}”` : 'Create new Contact' }}
        </Button>
      </div>
    </template>
  </div>
</template>
