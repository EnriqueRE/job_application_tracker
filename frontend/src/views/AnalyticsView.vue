<script setup lang="ts">
import { computed, ref } from 'vue'

import { formatRate, useAnalytics, type Funnel } from '@/api/analytics'
import { APPLICATION_STATUS_LABELS, CHANNEL_LABELS } from '@/api/applications'
import PageHeader from '@/components/PageHeader.vue'
import { Button } from '@/components/ui/button'

const from = ref('')
const to = ref('')
const {
  data: analytics,
  isPending,
  error,
} = useAnalytics(() => ({
  from: from.value,
  to: to.value,
}))

const rangeError = computed(() =>
  from.value && to.value && from.value > to.value ? 'The start date is after the end date.' : null,
)

const rates = computed(() => {
  const funnel = analytics.value?.funnel
  return [
    { label: 'Response Rate', hint: 'reached screening or beyond', value: funnel?.response_rate },
    {
      label: 'Interview Rate',
      hint: 'reached an interview or beyond',
      value: funnel?.interview_rate,
    },
    { label: 'Offer Rate', hint: 'reached an offer', value: funnel?.offer_rate },
  ]
})

/** Funnel bars: width relative to the applied count, the first stage. */
const stages = computed(() => {
  const funnel = analytics.value?.funnel
  const applied = funnel?.stages[0]?.reached ?? 0
  return (funnel?.stages ?? []).map((row) => ({
    label: APPLICATION_STATUS_LABELS[row.stage],
    reached: row.reached,
    share: applied ? row.reached / applied : 0,
  }))
})

function comparisonRow(label: string, funnel: Funnel) {
  return {
    label,
    applications: funnel.applications,
    applied: funnel.stages[0]?.reached ?? 0,
    response: formatRate(funnel.response_rate),
    interview: formatRate(funnel.interview_rate),
    offer: formatRate(funnel.offer_rate),
  }
}

const byChannel = computed(() =>
  (analytics.value?.by_channel ?? []).map((row) =>
    comparisonRow(CHANNEL_LABELS[row.channel], row.funnel),
  ),
)

const byReferral = computed(() =>
  analytics.value
    ? [
        comparisonRow('With a Referral', analytics.value.with_referral),
        comparisonRow('Without', analytics.value.without_referral),
      ]
    : [],
)

const weekFormat = new Intl.DateTimeFormat(undefined, { day: 'numeric', month: 'short' })
function weekLabel(isoMonday: string) {
  const [year, month, day] = isoMonday.split('-').map(Number) as [number, number, number]
  return weekFormat.format(new Date(year, month - 1, day))
}

const weeks = computed(() => {
  const rows = analytics.value?.weekly ?? []
  const most = Math.max(1, ...rows.map((row) => row.applications))
  return rows.map((row) => ({
    label: weekLabel(row.week_start),
    weekStart: row.week_start,
    applications: row.applications,
    height: row.applications / most,
  }))
})
const weeklyMax = computed(() => Math.max(0, ...weeks.value.map((week) => week.applications)))

/** The week under the pointer or keyboard focus, for the tooltip. */
const hoveredWeek = ref<number | null>(null)

function clearRange() {
  from.value = ''
  to.value = ''
}
</script>

<template>
  <PageHeader title="Analytics" />

  <form class="mb-6 flex flex-wrap items-end gap-3" role="search" @submit.prevent>
    <label class="flex flex-col gap-1 text-sm">
      <span class="font-medium">Applied from</span>
      <input
        v-model="from"
        type="date"
        name="applied_from"
        class="h-9 rounded-md border bg-background px-2"
      />
    </label>
    <label class="flex flex-col gap-1 text-sm">
      <span class="font-medium">Applied to</span>
      <input
        v-model="to"
        type="date"
        name="applied_to"
        class="h-9 rounded-md border bg-background px-2"
      />
    </label>
    <Button v-if="from || to" type="button" variant="ghost" @click="clearRange">All time</Button>
    <p v-if="rangeError" role="alert" class="w-full text-sm text-destructive">{{ rangeError }}</p>
  </form>

  <p
    class="mb-6 max-w-3xl rounded-md border bg-muted/40 px-3 py-2 text-sm text-muted-foreground"
    data-testid="history-note"
  >
    History from before the JobTrack import is incomplete: most of those Applications only show that
    you applied, so these rates understate how far they got. Log the missing Application Events (an
    interview, an offer) on those Applications to correct it. Archived Applications are included.
  </p>

  <p v-if="isPending" class="text-muted-foreground">Loading analytics…</p>
  <p v-else-if="error && !rangeError" role="alert" class="text-destructive">
    Could not load analytics: {{ error.message }}
  </p>
  <div v-else-if="analytics" class="space-y-10">
    <section aria-labelledby="funnel-heading" class="space-y-4">
      <h2 id="funnel-heading" class="text-lg font-semibold">How far Applications get</h2>
      <ul class="grid gap-3 sm:grid-cols-3" data-testid="rates">
        <li v-for="rate in rates" :key="rate.label" class="rounded-md border p-4">
          <p class="text-sm text-muted-foreground">{{ rate.label }}</p>
          <p class="text-3xl font-semibold tabular-nums">{{ formatRate(rate.value) }}</p>
          <p class="text-xs text-muted-foreground">of Applications applied for, {{ rate.hint }}</p>
        </li>
      </ul>
      <p class="text-sm text-muted-foreground">
        {{ analytics.funnel.applications }} Applications, {{ stages[0]?.reached ?? 0 }} applied for.
      </p>
      <ol class="max-w-3xl space-y-1.5" data-testid="funnel">
        <li
          v-for="stage in stages"
          :key="stage.label"
          class="grid grid-cols-[9rem_1fr_5.5rem] items-center gap-3 text-sm"
        >
          <span>{{ stage.label }}</span>
          <span class="h-3 rounded-r-[4px] bg-muted/60" aria-hidden="true">
            <span
              class="block h-full rounded-r-[4px] bg-primary"
              :style="{ width: `${stage.share * 100}%` }"
            />
          </span>
          <span class="text-right tabular-nums">
            {{ stage.reached }}
            <span class="text-muted-foreground"
              >· {{ formatRate(stages[0]?.reached ? stage.share : null) }}</span
            >
          </span>
        </li>
      </ol>
    </section>

    <section aria-labelledby="channel-heading" class="space-y-3">
      <h2 id="channel-heading" class="text-lg font-semibold">By Channel</h2>
      <div class="overflow-x-auto rounded-md border">
        <table class="w-full text-sm" data-testid="by-channel">
          <thead class="bg-muted/50 text-left text-muted-foreground">
            <tr>
              <th class="px-3 py-2 font-medium">Channel</th>
              <th class="px-3 py-2 text-right font-medium">Applications</th>
              <th class="px-3 py-2 text-right font-medium">Applied</th>
              <th class="px-3 py-2 text-right font-medium">Response</th>
              <th class="px-3 py-2 text-right font-medium">Interview</th>
              <th class="px-3 py-2 text-right font-medium">Offer</th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="row in byChannel" :key="row.label" class="border-t">
              <th scope="row" class="px-3 py-2 text-left font-medium">{{ row.label }}</th>
              <td class="px-3 py-2 text-right tabular-nums">{{ row.applications }}</td>
              <td class="px-3 py-2 text-right tabular-nums">{{ row.applied }}</td>
              <td class="px-3 py-2 text-right tabular-nums">{{ row.response }}</td>
              <td class="px-3 py-2 text-right tabular-nums">{{ row.interview }}</td>
              <td class="px-3 py-2 text-right tabular-nums">{{ row.offer }}</td>
            </tr>
          </tbody>
        </table>
      </div>
    </section>

    <section aria-labelledby="referral-heading" class="space-y-3">
      <h2 id="referral-heading" class="text-lg font-semibold">Referrals</h2>
      <p class="text-sm text-muted-foreground">
        Applications with at least one Referral Involvement, against those without.
      </p>
      <div class="overflow-x-auto rounded-md border">
        <table class="w-full text-sm" data-testid="by-referral">
          <thead class="bg-muted/50 text-left text-muted-foreground">
            <tr>
              <th class="px-3 py-2 font-medium"><span class="sr-only">Group</span></th>
              <th class="px-3 py-2 text-right font-medium">Applications</th>
              <th class="px-3 py-2 text-right font-medium">Applied</th>
              <th class="px-3 py-2 text-right font-medium">Response</th>
              <th class="px-3 py-2 text-right font-medium">Interview</th>
              <th class="px-3 py-2 text-right font-medium">Offer</th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="row in byReferral" :key="row.label" class="border-t">
              <th scope="row" class="px-3 py-2 text-left font-medium">{{ row.label }}</th>
              <td class="px-3 py-2 text-right tabular-nums">{{ row.applications }}</td>
              <td class="px-3 py-2 text-right tabular-nums">{{ row.applied }}</td>
              <td class="px-3 py-2 text-right tabular-nums">{{ row.response }}</td>
              <td class="px-3 py-2 text-right tabular-nums">{{ row.interview }}</td>
              <td class="px-3 py-2 text-right tabular-nums">{{ row.offer }}</td>
            </tr>
          </tbody>
        </table>
      </div>
    </section>

    <section aria-labelledby="weekly-heading" class="space-y-3">
      <h2 id="weekly-heading" class="text-lg font-semibold">Applications per week</h2>
      <p v-if="weeks.length === 0" class="text-sm text-muted-foreground">
        No Applications with an applied date in this range.
      </p>
      <div v-else class="relative">
        <div
          class="flex h-40 items-end gap-[2px] border-b"
          role="list"
          aria-label="Applications per week"
          data-testid="weekly"
          @mouseleave="hoveredWeek = null"
        >
          <div
            v-for="(week, index) in weeks"
            :key="week.weekStart"
            role="listitem"
            tabindex="0"
            :aria-label="`Week of ${week.label}: ${week.applications} Applications`"
            class="group flex h-full min-w-0 flex-1 cursor-default items-end outline-none"
            @mouseenter="hoveredWeek = index"
            @focus="hoveredWeek = index"
            @blur="hoveredWeek = null"
          >
            <span
              class="block w-full rounded-t-[4px] bg-primary group-focus-visible:ring-2 group-focus-visible:ring-ring"
              :class="{ 'opacity-60': hoveredWeek !== null && hoveredWeek !== index }"
              :style="{ height: week.applications ? `${Math.max(week.height * 100, 2)}%` : '0' }"
            />
          </div>
        </div>
        <div
          v-if="hoveredWeek !== null && weeks[hoveredWeek]"
          role="tooltip"
          class="pointer-events-none absolute -top-2 rounded-md border bg-background px-2 py-1 text-xs shadow-sm"
          :style="{
            left: `${((hoveredWeek + 0.5) / weeks.length) * 100}%`,
            transform: 'translate(-50%, -100%)',
          }"
        >
          Week of {{ weeks[hoveredWeek].label }}:
          <strong class="tabular-nums">{{ weeks[hoveredWeek].applications }}</strong>
        </div>
        <div class="mt-1 flex justify-between text-xs text-muted-foreground">
          <span>{{ weeks[0]?.label }}</span>
          <span>Most in a week: {{ weeklyMax }}</span>
          <span>{{ weeks.at(-1)?.label }}</span>
        </div>
      </div>
      <p v-if="analytics.without_applied_date" class="text-xs text-muted-foreground">
        {{ analytics.without_applied_date }}
        {{ analytics.without_applied_date === 1 ? 'Application has' : 'Applications have' }}
        no applied date and {{ analytics.without_applied_date === 1 ? 'is' : 'are' }} left out of
        this chart.
      </p>
    </section>
  </div>
</template>
