<script setup lang="ts">
import { computed, ref, useId, watch } from 'vue'

import {
  APPLICATION_EVENT_TYPE_LABELS,
  APPLICATION_EVENT_TYPES,
  nextActionDefault,
  useApplicationEventTypes,
  type ApplicationEventCreate,
  type ApplicationEventType,
  type NextActionChange,
  type NextActionChoice,
} from '@/api/applicationEvents'
import type { Schemas } from '@/api/client'
import { Button } from '@/components/ui/button'
import { blankToNull } from '@/lib/text'

export interface CurrentNextAction {
  at: string
  description: string
}

/**
 * Add or edit one Application Event. Emits `submit` with the full event fields.
 *
 * When adding (no `event`), it also asks what to do with the Application's Next Action
 * (`nextAction`, null when there is none): keep, clear or replace it. It starts on the
 * choice the selected event type defaults to, until a choice is picked by hand.
 */
const props = defineProps<{
  event?: Schemas['ApplicationTimelineEvent']
  nextAction?: CurrentNextAction | null
  saving?: boolean
  error?: string | null
}>()

export type EventFormSubmit = Required<
  Pick<ApplicationEventCreate, 'event_type' | 'occurred_at' | 'notes'>
> &
  Pick<ApplicationEventCreate, 'next_action'>

const emit = defineEmits<{
  submit: [body: EventFormSubmit]
  cancel: []
}>()

/** ISO timestamp → the local `YYYY-MM-DDTHH:mm` a datetime-local input expects. */
function toLocalInput(iso: string): string {
  const date = new Date(iso)
  const offsetMs = date.getTimezoneOffset() * 60_000
  return new Date(date.getTime() - offsetMs).toISOString().slice(0, 16)
}

const eventType = ref<ApplicationEventType>(props.event?.event_type ?? 'note')
const occurredAt = ref(toLocalInput(props.event?.occurred_at ?? new Date().toISOString()))
const notes = ref(props.event?.notes ?? '')

const adding = computed(() => !props.event)
const hasNextAction = computed(() => !!props.nextAction)

const eventTypes = useApplicationEventTypes()
const typeDefault = computed(() => nextActionDefault(eventTypes.data.value, eventType.value))

/** keep / clear / replace. Without a Next Action only keep ("none") and replace ("set") apply. */
const choice = ref<NextActionChoice>('keep')
const pickedByHand = ref(false)
watch(
  [typeDefault, hasNextAction],
  ([fallback, present]) => {
    if (pickedByHand.value) return
    choice.value = present ? fallback : 'keep'
  },
  { immediate: true },
)

function pick(value: NextActionChoice) {
  choice.value = value
  pickedByHand.value = true
}

const nextAt = ref('')
const nextDescription = ref('')
const nextActionError = ref<string | null>(null)

const choices = computed<{ value: NextActionChoice; label: string }[]>(() =>
  hasNextAction.value
    ? [
        { value: 'keep', label: 'Keep' },
        { value: 'clear', label: 'Clear' },
        { value: 'replace', label: 'Replace' },
      ]
    : [
        { value: 'keep', label: 'None' },
        { value: 'replace', label: 'Set one' },
      ],
)

function nextActionChange(): NextActionChange | null {
  if (choice.value !== 'replace') return { choice: choice.value }
  const description = nextDescription.value.trim()
  if (!nextAt.value || !description) return null
  return { choice: 'replace', at: nextAt.value, description }
}

function submit() {
  nextActionError.value = null
  const body: EventFormSubmit = {
    event_type: eventType.value,
    occurred_at: occurredAt.value ? new Date(occurredAt.value).toISOString() : null,
    notes: blankToNull(notes.value, { keepWhitespace: true }),
  }
  if (adding.value) {
    const change = nextActionChange()
    if (!change) {
      nextActionError.value = 'A Next Action needs both a date and a description.'
      return
    }
    body.next_action = change
  }
  emit('submit', body)
}

const id = useId()
</script>

<template>
  <div class="space-y-3 rounded-md border p-3">
    <div class="grid gap-3 sm:grid-cols-2">
      <label class="flex min-w-0 flex-col gap-1.5 text-sm font-medium">
        Type
        <select
          v-model="eventType"
          name="event_type"
          class="h-9 rounded-md border bg-background px-2 font-normal"
        >
          <option v-for="type in APPLICATION_EVENT_TYPES" :key="type" :value="type">
            {{ APPLICATION_EVENT_TYPE_LABELS[type] }}
          </option>
        </select>
      </label>
      <label class="flex min-w-0 flex-col gap-1.5 text-sm font-medium">
        When
        <input
          v-model="occurredAt"
          type="datetime-local"
          name="occurred_at"
          class="h-9 min-w-0 rounded-md border bg-background px-2 font-normal"
        />
      </label>
    </div>
    <label class="flex flex-col gap-1.5 text-sm font-medium">
      Notes
      <textarea
        v-model="notes"
        name="notes"
        rows="3"
        class="rounded-md border bg-background px-3 py-2 font-normal"
      />
    </label>

    <fieldset v-if="adding" class="min-w-0 space-y-2" data-testid="next-action-choice">
      <legend class="text-sm font-medium">Next Action</legend>
      <p v-if="nextAction" class="text-sm break-words text-muted-foreground">
        {{ nextAction.description }} · {{ nextAction.at }}
      </p>
      <div class="flex flex-wrap gap-x-4 gap-y-1">
        <label
          v-for="option in choices"
          :key="option.value"
          class="flex items-center gap-1.5 text-sm"
        >
          <input
            type="radio"
            :name="`${id}-next_action`"
            :value="option.value"
            :checked="choice === option.value"
            @change="pick(option.value)"
          />
          {{ option.label }}
        </label>
      </div>
      <div v-if="choice === 'replace'" class="grid gap-3 sm:grid-cols-[10rem_1fr]">
        <label class="flex min-w-0 flex-col gap-1.5 text-sm font-medium">
          Date
          <input
            v-model="nextAt"
            type="date"
            name="next_action_at"
            class="h-9 min-w-0 rounded-md border bg-background px-2 font-normal"
          />
        </label>
        <label class="flex min-w-0 flex-col gap-1.5 text-sm font-medium">
          What to do
          <input
            v-model="nextDescription"
            name="next_action_description"
            maxlength="255"
            class="h-9 min-w-0 rounded-md border bg-background px-2 font-normal"
          />
        </label>
      </div>
      <p v-if="nextActionError" role="alert" class="text-sm text-destructive">
        {{ nextActionError }}
      </p>
    </fieldset>

    <p v-if="error" role="alert" class="text-sm text-destructive">{{ error }}</p>
    <div class="flex gap-2">
      <Button size="sm" :disabled="saving" @click="submit">Save event</Button>
      <Button variant="ghost" size="sm" :disabled="saving" @click="emit('cancel')">Cancel</Button>
    </div>
  </div>
</template>
