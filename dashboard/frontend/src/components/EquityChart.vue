<template>
  <div class="equity-chart-container">
    <div class="chart-header">
      <h3>📈 {{ title }}</h3>
      <div v-if="showStats && safeData.length > 0" class="chart-stats">
        <span class="stat-item">
          最高: <strong :class="getPnlClass(maxEquity)">{{ formatMoney(maxEquity) }}</strong>
        </span>
        <span class="stat-item">
          最低: <strong :class="getPnlClass(minEquity)">{{ formatMoney(minEquity) }}</strong>
        </span>
      </div>
    </div>
    <div v-if="safeData.length === 0" class="empty-chart">
      <el-empty description="暂无数据" />
    </div>
    <div v-else ref="chartRef" class="chart-body"></div>
  </div>
</template>

<script setup lang="ts">
import { computed, watch, nextTick } from 'vue'
import type { EquityPoint } from '@/types'
import { useEquityChart } from '@/composables/useCharts'
import { formatMoney, getPnlClass } from '@/utils/formatters'

interface Props {
  data: EquityPoint[]
  title?: string
  showStats?: boolean
  loading?: boolean
}

const props = withDefaults(defineProps<Props>(), {
  title: '权益曲线',
  showStats: true,
  loading: false
})

const { chartRef, initChart } = useEquityChart()

// 确保数据是数组
const safeData = computed(() => {
  return Array.isArray(props.data) ? props.data : []
})

const equities = computed(() => safeData.value.map(d => d.equity))
const maxEquity = computed(() => Math.max(...equities.value, 0))
const minEquity = computed(() => Math.min(...equities.value, 0))

// 监听数据变化
watch(() => props.data, (newData) => {
  const data = Array.isArray(newData) ? newData : []
  if (data.length > 0) {
    nextTick(() => initChart(data))
  }
}, { immediate: true })
</script>

<style scoped lang="scss">
.equity-chart-container {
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

.chart-stats {
  display: flex;
  gap: 16px;
}

.stat-item {
  font-size: 13px;
  color: #606266;
  
  strong {
    font-weight: 600;
    &.positive {
      color: #67c23a;
    }
    
    &.negative {
      color: #f56c6c;
    }
  }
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
