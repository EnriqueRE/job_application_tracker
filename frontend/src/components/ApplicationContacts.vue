<script setup lang="ts">
import { computed, ref } from 'vue'

import {
  INVOLVEMENT_KIND_LABELS,
  INVOLVEMENT_KINDS,
  useAddInvolvements,
  useInvolvements,
  useRemoveInvolvement,
  type Involvement,
  type InvolvementKind,
} from '@/api/contacts'
import ContactPicker, { type PickedContact } from '@/components/ContactPicker.vue'
import { Button } from '@/components/ui/button'

/** Who is involved in an Application and how, with adding and removing Involvements. */
const props = defineProps<{ applicationId: number }>()

const applicationId = () => props.applicationId
const { data: involvements, isPending, error } = useInvolvements(applicationId)
const add = useAddInvolvements(applicationId)
const remove = useRemoveInvolvement(applicationId)

/** One row per Contact: "Jane Doe · Hays · Recruiter, Interviewer". */
const people = computed(() => {
  const rows = new Map<number, { contact: Involvement['contact']; involvements: Involvement[] }>()
  for (const involvement of involvements.value ?? []) {
    const row = rows.get(involvement.contact.id) ?? {
      contact: involvement.contact,
      involvements: [],
    }
    row.involvements.push(involvement)
    rows.set(involvement.contact.id, row)
  }
  return [...rows.values()]
})

const adding = ref(false)
const picked = ref<PickedContact | undefined>()
const kinds = ref<InvolvementKind[]>([])
const formError = ref<string | null>(null)

/** Kinds the picked Contact already has here, so they can't be chosen twice. */
const takenKinds = computed(() => {
  const contactId = picked.value?.id
  return new Set(
    (involvements.value ?? [])
      .filter((involvement) => involvement.contact.id === contactId)
      .map((involvement) => involvement.kind),
  )
})

function startAdding() {
  add.reset()
  picked.value = undefined
  kinds.value = []
  formError.value = null
  adding.value = true
}

function save() {
  formError.value = null
  if (!picked.value) return (formError.value = 'Choose or create a Contact first.')
  const chosen = kinds.value.filter((kind) => !takenKinds.value.has(kind))
  if (chosen.length === 0) return (formError.value = 'Choose how they are involved.')
  add.mutate(
    { contactId: picked.value.id, kinds: chosen },
    { onSuccess: () => (adding.value = false) },
  )
}

function subtitle(contact: Involvement['contact']) {
  return [contact.title, contact.organization?.name].filter(Boolean).join(' · ')
}
</script>

<template>
  <section class="min-w-0 space-y-3">
    <header class="flex items-center justify-between gap-3">
      <h2 class="text-lg font-semibold">Contacts</h2>
      <Button v-if="!adding" variant="outline" size="sm" @click="startAdding">Add Contact</Button>
    </header>

    <div v-if="adding" class="space-y-3 rounded-md border p-3">
      <ContactPicker v-model="picked" />
      <fieldset v-if="picked" class="space-y-2">
        <legend class="text-sm font-medium">How is {{ picked.name }} involved?</legend>
        <div class="flex flex-wrap gap-x-4 gap-y-1">
          <label
            v-for="kind in INVOLVEMENT_KINDS"
            :key="kind"
            class="flex items-center gap-1.5 text-sm"
            :class="{ 'text-muted-foreground': takenKinds.has(kind) }"
          >
            <input
              v-model="kinds"
              type="checkbox"
              name="involvement_kind"
              :value="kind"
              :disabled="takenKinds.has(kind)"
            />
            {{ INVOLVEMENT_KIND_LABELS[kind] }}
          </label>
        </div>
      </fieldset>
      <p v-if="formError ?? add.error.value" role="alert" class="text-sm text-destructive">
        {{ formError ?? add.error.value?.message }}
      </p>
      <div class="flex gap-2">
        <Button size="sm" :disabled="add.isPending.value" @click="save">Add Involvement</Button>
        <Button variant="ghost" size="sm" @click="adding = false">Cancel</Button>
      </div>
    </div>

    <p v-if="isPending" class="text-sm text-muted-foreground">Loading Contacts…</p>
    <p v-else-if="error" role="alert" class="text-sm text-destructive">{{ error.message }}</p>
    <p v-else-if="people.length === 0 && !adding" class="text-sm text-muted-foreground">
      No Contacts involved yet.
    </p>
    <ul v-else class="space-y-3" data-testid="application-contacts">
      <li v-for="row in people" :key="row.contact.id" class="min-w-0 border-l-2 pl-3">
        <p class="font-medium">
          <RouterLink :to="`/contacts/${row.contact.id}`" class="hover:underline">{{
            row.contact.name
          }}</RouterLink>
          <span v-if="subtitle(row.contact)" class="text-sm font-normal text-muted-foreground">
            · {{ subtitle(row.contact) }}
          </span>
        </p>
        <ul class="mt-1 flex flex-wrap gap-1.5">
          <li
            v-for="involvement in row.involvements"
            :key="involvement.id"
            class="inline-flex items-center gap-1 rounded-full border px-2 py-0.5 text-xs"
          >
            {{ INVOLVEMENT_KIND_LABELS[involvement.kind] }}
            <button
              type="button"
              class="rounded-full px-1 text-muted-foreground hover:text-destructive"
              :aria-label="`Remove ${INVOLVEMENT_KIND_LABELS[involvement.kind]} Involvement of ${row.contact.name}`"
              :disabled="remove.isPending.value"
              @click="remove.mutate(involvement.id)"
            >
              ×
            </button>
          </li>
        </ul>
      </li>
    </ul>
    <p v-if="remove.error.value" role="alert" class="text-sm text-destructive">
      {{ remove.error.value.message }}
    </p>
  </section>
</template>
