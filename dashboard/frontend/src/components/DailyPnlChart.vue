<template>
  <div class="daily-pnl-chart-container">
    <div class="chart-header">
      <h3>📊 {{ title }}</h3>
      <div class="chart-controls">
        <el-radio-group v-model="selectedDays" size="small" @change="handleDaysChange">
          <el-radio-button :label="7">近7天</el-radio-button>
          <el-radio-button :label="30">近30天</el-radio-button>
          <el-radio-button :label="90">近90天</el-radio-button>
        </el-radio-group>
      </div>
    </div>
    <div v-if="safeData.length === 0" class="empty-chart">
      <el-empty description="暂无数据" />
    </div>
    <div v-else ref="chartRef" class="chart-body"></div>
  </div>
</template>

<script setup lang="ts">
import { ref, watch, nextTick, computed } from 'vue'
import type { DailyPnl } from '@/types'
import { useDailyPnlChart } from '@/composables/useCharts'

interface Props {
  data: DailyPnl[]
  title?: string
}

interface Emits {
  (e: 'change-days', days: number): void
}

const props = withDefaults(defineProps<Props>(), {
  title: '每日盈亏'
})

const emit = defineEmits<Emits>()

const { chartRef, initChart } = useDailyPnlChart()
const selectedDays = ref(30)

// 确保数据是数组
const safeData = computed(() => {
  return Array.isArray(props.data) ? props.data : []
})

const handleDaysChange = (days: number) => {
  emit('change-days', days)
}

// 监听数据变化
watch(() => props.data, (newData) => {
  const data = Array.isArray(newData) ? newData : []
  if (data.length > 0) {
    nextTick(() => initChart(data))
  }
}, { immediate: true })
</script>

<style scoped lang="scss">
.daily-pnl-chart-container {
  background: white;
  padding: 24px;
  border-radius: 12px;
  box-shadow: 0 2px 12px rgba(0, 0, 0, 0.08);
}

.chart-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 16px;
  
  h3 {
    margin: 0;
    color: #303133;
    font-size: 16px;
    font-weight: 600;
  }
}

.chart-controls {
  display: flex;
  gap: 8px;
}

.chart-body {
  height: 300px;
}

.empty-chart {
  height: 300px;
  display: flex;
  align-items: center;
  justify-content: center;
}
</style>
