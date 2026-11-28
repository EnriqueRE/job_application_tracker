<script setup lang="ts">
import { ref } from 'vue'

import { useContacts } from '@/api/contacts'
import PageHeader from '@/components/PageHeader.vue'
import { buttonVariants } from '@/components/ui/button'

const search = ref('')
const { data: contacts, isPending, error } = useContacts(() => ({ q: search.value }))
</script>

<template>
  <PageHeader title="Contacts">
    <template #actions>
      <RouterLink to="/contacts/new" :class="buttonVariants()">New Contact</RouterLink>
    </template>
  </PageHeader>

  <div class="mb-4">
    <input
      v-model="search"
      type="search"
      placeholder="Search by name"
      aria-label="Search Contacts"
      class="h-9 w-full max-w-sm rounded-md border border-input bg-transparent px-3 text-sm shadow-xs outline-none focus-visible:border-ring focus-visible:ring-[3px] focus-visible:ring-ring/50"
    />
  </div>

  <p v-if="isPending" class="text-muted-foreground">Loading Contacts…</p>
  <p v-else-if="error" role="alert" class="text-destructive">
    Could not load Contacts: {{ error.message }}
  </p>
  <p v-else-if="!contacts?.length" class="text-muted-foreground">
    {{ search.trim() ? 'No Contacts match your search.' : 'No Contacts yet.' }}
  </p>
  <div v-else class="overflow-x-auto rounded-md border">
    <table class="w-full text-sm">
      <thead class="bg-muted/50 text-left text-muted-foreground">
        <tr>
          <th class="px-3 py-2 font-medium">Name</th>
          <th class="px-3 py-2 font-medium">Title</th>
          <th class="px-3 py-2 font-medium">Organization</th>
        </tr>
      </thead>
      <tbody>
        <tr v-for="contact in contacts" :key="contact.id" class="border-t">
          <td class="px-3 py-2 font-medium">
            <RouterLink :to="`/contacts/${contact.id}`" class="hover:underline">{{
              contact.name
            }}</RouterLink>
          </td>
          <td class="px-3 py-2">{{ contact.title ?? '' }}</td>
          <td class="px-3 py-2">{{ contact.organization?.name ?? '' }}</td>
        </tr>
      </tbody>
    </table>
  </div>
</template>
