<template>
  <div class="stat-card" :class="{ highlight }">
    <div class="stat-label">{{ label }}</div>
    <div class="stat-value" :class="valueClass">
      <slot>{{ displayValue }}</slot>
    </div>
    <div v-if="trend !== undefined" class="stat-trend" :class="trend >= 0 ? 'up' : 'down'">
      <el-icon><arrow-up v-if="trend >= 0" /><arrow-down v-else /></el-icon>
      {{ Math.abs(trend).toFixed(2) }}%
    </div>
  </div>
</template>

<script setup lang="ts">
import { computed } from 'vue'
import { ArrowUp, ArrowDown } from '@element-plus/icons-vue'

interface Props {
  label: string
  value: number | string
  type?: 'money' | 'percent' | 'number' | 'raw'
  highlight?: boolean
  trend?: number
}

const props = withDefaults(defineProps<Props>(), {
  type: 'raw',
  highlight: false
})

const displayValue = computed(() => {
  switch (props.type) {
    case 'money':
      const sign = Number(props.value) >= 0 ? '+' : ''
      return `${sign}¥${Number(props.value).toLocaleString('zh-CN', { minimumFractionDigits: 2, maximumFractionDigits: 2 })}`
    case 'percent':
      return `${(Number(props.value) * 100).toFixed(1)}%`
    case 'number':
      return Number(props.value).toLocaleString()
    default:
      return props.value
  }
})

const valueClass = computed(() => {
  if (props.type === 'money') {
    return Number(props.value) >= 0 ? 'positive' : 'negative'
  }
  return ''
})
</script>

<style scoped lang="scss">
.stat-card {
  background: white;
  padding: 24px;
  border-radius: 12px;
  box-shadow: 0 2px 12px rgba(0, 0, 0, 0.08);
  transition: all 0.3s ease;
  
  &:hover {
    transform: translateY(-2px);
    box-shadow: 0 4px 20px rgba(0, 0, 0, 0.12);
  }
  
  &.highlight {
    border: 2px solid #667eea;
  }
}

.stat-label {
  color: #909399;
  font-size: 14px;
  margin-bottom: 12px;
  text-transform: uppercase;
  letter-spacing: 0.5px;
}

.stat-value {
  font-size: 32px;
  font-weight: 700;
  color: #303133;
  line-height: 1.2;
  
  &.positive {
    color: #67c23a;
  }
  
  &.negative {
    color: #f56c6c;
  }
}

.stat-trend {
  margin-top: 8px;
  font-size: 13px;
  display: flex;
  align-items: center;
  gap: 4px;
  
  &.up {
    color: #67c23a;
  }
  
  &.down {
    color: #f56c6c;
  }
}
</style>
