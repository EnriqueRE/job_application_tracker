<script setup lang="ts">
import { computed, ref } from 'vue'

import {
  APPLICATION_EVENT_TYPE_LABELS,
  STATUS_BEARING_EVENT_TYPES,
  type ApplicationEventType,
} from '@/api/applicationEvents'
import { APPLICATION_STATUS_LABELS, type Application } from '@/api/applications'
import {
  useBulkArchive,
  useBulkChangeStatus,
  useBulkRestore,
  type BulkStatusResult,
} from '@/api/bulkActions'
import { Button } from '@/components/ui/button'
import { blankToNull } from '@/lib/text'

/**
 * The Bulk Actions for the Applications selected in the list. Archive and restore act only
 * on the selected rows they fit, so their buttons show how many that is. A status change
 * applies to every selected row (Archived ones too) and asks for confirmation first, since
 * undoing it means deleting each new Application Event by hand.
 */
const props = defineProps<{ selected: Application[] }>()

const toArchive = computed(() => props.selected.filter((a) => a.archived_at === null))
const toRestore = computed(() => props.selected.filter((a) => a.archived_at !== null))

const archive = useBulkArchive()
const restore = useBulkRestore()
const changeStatus = useBulkChangeStatus()
const mutations = [archive, restore, changeStatus]

const busy = computed(() => mutations.some((m) => m.isPending.value))
const error = computed(() => mutations.map((m) => m.error.value).find(Boolean))

function resetAll() {
  for (const m of mutations) m.reset()
}

function run(mutation: typeof archive | typeof restore, applications: Application[]) {
  resetAll()
  mutation.mutate(applications.map((a) => a.id))
}

/** ISO timestamp → the local `YYYY-MM-DDTHH:mm` a datetime-local input expects. */
function toLocalInput(date: Date): string {
  const offsetMs = date.getTimezoneOffset() * 60_000
  return new Date(date.getTime() - offsetMs).toISOString().slice(0, 16)
}

const step = ref<'closed' | 'form' | 'confirm'>('closed')
const eventType = ref<ApplicationEventType>('no_response')
const occurredAt = ref('')
const notes = ref('')

function openStatusForm() {
  resetAll()
  occurredAt.value = toLocalInput(new Date())
  notes.value = ''
  step.value = 'form'
}

function confirmStatusChange() {
  changeStatus.mutate(
    {
      application_ids: props.selected.map((a) => a.id),
      event_type: eventType.value,
      occurred_at: occurredAt.value ? new Date(occurredAt.value).toISOString() : null,
      notes: blankToNull(notes.value, { keepWhitespace: true }),
    },
    { onSettled: () => (step.value = 'closed') },
  )
}

function plural(count: number) {
  return count === 1 ? 'Application' : 'Applications'
}

function describeResult(result: BulkStatusResult): string {
  const kept = new Set(result.kept_override_ids)
  const changed = result.applications.filter((a) => !kept.has(a.id))
  const parts: string[] = []
  if (changed.length) {
    parts.push(
      `${changed.length} changed to ${APPLICATION_STATUS_LABELS[changed[0]!.current_status]}`,
    )
  }
  if (kept.size) parts.push(`${kept.size} kept their Status Override`)
  return `${parts.join('; ')}.`
}

const statusResult = computed(() =>
  changeStatus.data.value ? describeResult(changeStatus.data.value) : null,
)
</script>

<template>
  <div
    role="region"
    aria-label="Bulk Actions"
    class="mb-4 flex flex-col gap-2 rounded-md border bg-muted/50 px-3 py-2 text-sm"
  >
    <div class="flex flex-wrap items-center gap-3">
      <span class="font-medium">{{ selected.length }} selected</span>
      <Button
        v-if="step === 'closed'"
        variant="outline"
        size="sm"
        :disabled="busy"
        @click="openStatusForm"
      >
        Change status…
      </Button>
      <Button
        variant="outline"
        size="sm"
        :disabled="!toArchive.length || busy"
        @click="run(archive, toArchive)"
      >
        Archive {{ toArchive.length }}
      </Button>
      <Button
        variant="outline"
        size="sm"
        :disabled="!toRestore.length || busy"
        @click="run(restore, toRestore)"
      >
        Restore {{ toRestore.length }}
      </Button>
    </div>

    <form
      v-if="step === 'form'"
      class="flex flex-wrap items-end gap-3"
      @submit.prevent="step = 'confirm'"
    >
      <label class="flex flex-col gap-1">
        <span class="font-medium">Event</span>
        <select
          v-model="eventType"
          name="event_type"
          class="h-9 rounded-md border bg-background px-2"
        >
          <option v-for="type in STATUS_BEARING_EVENT_TYPES" :key="type" :value="type">
            {{ APPLICATION_EVENT_TYPE_LABELS[type] }}
          </option>
        </select>
      </label>
      <label class="flex flex-col gap-1">
        <span class="font-medium">When</span>
        <input
          v-model="occurredAt"
          name="occurred_at"
          type="datetime-local"
          class="h-9 rounded-md border bg-background px-2"
        />
      </label>
      <label class="flex min-w-40 flex-1 flex-col gap-1">
        <span class="font-medium">Note (optional)</span>
        <input
          v-model="notes"
          name="notes"
          type="text"
          class="h-9 rounded-md border bg-background px-2"
        />
      </label>
      <Button type="submit" size="sm">Change status</Button>
      <Button type="button" variant="ghost" size="sm" @click="step = 'closed'">Cancel</Button>
    </form>

    <div v-if="step === 'confirm'" class="flex flex-wrap items-center gap-3">
      <span>
        Add {{ APPLICATION_EVENT_TYPE_LABELS[eventType] }} to {{ selected.length }}
        {{ plural(selected.length) }}?
      </span>
      <Button size="sm" :disabled="busy" @click="confirmStatusChange">Confirm</Button>
      <Button variant="ghost" size="sm" :disabled="busy" @click="step = 'form'">Back</Button>
    </div>

    <p v-if="statusResult" role="status">{{ statusResult }}</p>
    <p v-if="error" role="alert" class="text-destructive">{{ error.message }}</p>
  </div>
</template>
