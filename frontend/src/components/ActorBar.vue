<template>
  <div class="actor-bar" data-testid="actor-bar">
    <label class="actor-select-wrap">
      <span class="actor-label">当前经办账号</span>
      <select
        :value="modelValue"
        class="actor-select"
        data-testid="actor-select"
        @change="onChange(($event.target as HTMLSelectElement).value)"
      >
        <option v-for="account in accounts" :key="account.id" :value="account.id">
          {{ account.name }}｜{{ account.role }}
        </option>
      </select>
    </label>
    <div v-if="current" class="actor-meta">
      <span v-for="perm in current.perms" :key="perm" class="perm-chip" :data-perm="perm">{{ permLabel(perm) }}</span>
      <span v-if="!current.perms.length" class="perm-chip denied">无领取/办理权限</span>
    </div>
  </div>
</template>

<script setup lang="ts">
import { computed } from 'vue'
import type { EvidenceAccount } from '@/api/evidence'

const props = defineProps<{ modelValue: string; accounts: EvidenceAccount[] }>()
const emit = defineEmits<{ (e: 'update:modelValue', value: string): void }>()

const PERM_LABELS: Record<string, string> = {
  'packet:create': '批准封包',
  'packet:export': '下载封包',
  'grade:correct': '成绩更正补登',
  'claim:view': '领取号调阅',
  'claim:confirm': '签认/补件',
  'renewal:register': '换证窗口登记',
}

const current = computed(() => props.accounts.find((item) => item.id === props.modelValue))

function permLabel(perm: string): string {
  return PERM_LABELS[perm] ?? perm
}

function onChange(value: string) {
  emit('update:modelValue', value)
}
</script>

<style scoped>
.actor-bar {
  display: flex;
  align-items: center;
  gap: 14px;
  flex-wrap: wrap;
  background: #fff;
  border: 1px solid var(--border);
  border-radius: 10px;
  padding: 10px 14px;
}
.actor-select-wrap { display: flex; align-items: center; gap: 8px; }
.actor-label { font-size: 12px; color: var(--muted); white-space: nowrap; }
.actor-select {
  font: inherit;
  border: 1px solid #9eafa4;
  border-radius: 6px;
  padding: 8px 10px;
  min-width: 240px;
  background: #fff;
}
.actor-meta { display: flex; gap: 6px; flex-wrap: wrap; }
.perm-chip {
  font-size: 12px;
  padding: 3px 9px;
  border-radius: 999px;
  background: #e6ede7;
  color: #163e32;
  border: 1px solid #cfdbd5;
  white-space: nowrap;
}
.perm-chip.denied { background: #fdecec; color: #b42318; border-color: #f3c2c2; }
</style>
