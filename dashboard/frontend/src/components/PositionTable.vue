<template>
  <div class="position-table-container">
    <div class="table-header">
      <h3>📍 {{ title }}</h3>
      <el-tag v-if="safePositions.length > 0" :type="totalUnrealizedPnl >= 0 ? 'success' : 'danger'">
        总浮动盈亏: {{ formatMoney(totalUnrealizedPnl) }}
      </el-tag>
    </div>
    
    <el-table 
      :data="safePositions" 
      stripe 
      v-loading="loading"
      class="position-table"
    >
      <el-table-column prop="vt_symbol" label="合约" />
      
      <el-table-column prop="direction" label="方向">
        <template #default="{ row }">
          <el-tag :type="getDirectionType(row.direction)">
            {{ getDirectionLabel(row.direction) }}
          </el-tag>
        </template>
      </el-table-column>
      
      <el-table-column prop="volume" label="数量" />
      
      <el-table-column prop="open_price" label="开仓价">
        <template #default="{ row }">
          {{ formatPrice(row.open_price) }}
        </template>
      </el-table-column>
      
      <el-table-column prop="current_price" label="当前价">
        <template #default="{ row }">
          {{ formatPrice(row.current_price) }}
        </template>
      </el-table-column>
      
      <el-table-column label="涨跌">
        <template #default="{ row }">
          <span :class="getPnlClass(row.current_price - row.open_price)">
            {{ ((row.current_price - row.open_price) / row.open_price * 100).toFixed(2) }}%
          </span>
        </template>
      </el-table-column>
      
      <el-table-column prop="unrealized_pnl" label="浮动盈亏">
        <template #default="{ row }">
          <span :class="getPnlClass(row.unrealized_pnl)">
            {{ formatMoney(row.unrealized_pnl) }}
          </span>
        </template>
      </el-table-column>
    </el-table>
    
    <el-empty v-if="!loading && safePositions.length === 0" description="当前无持仓" />
  </div>
</template>

<script setup lang="ts">
import { computed } from 'vue'
import type { Position } from '@/types'
import { 
  formatMoney, 
  formatPrice,
  getPnlClass,
  getDirectionType,
  getDirectionLabel
} from '@/utils/formatters'

interface Props {
  positions: Position[]
  title?: string
  loading?: boolean
}

const props = withDefaults(defineProps<Props>(), {
  title: '当前持仓',
  loading: false
})

// 确保数据是数组
const safePositions = computed(() => {
  return Array.isArray(props.positions) ? props.positions : []
})

const totalUnrealizedPnl = computed(() => {
  return safePositions.value.reduce((sum, p) => sum + (p.unrealized_pnl || 0), 0)
})
</script>

<style scoped lang="scss">
.position-table-container {
  background: white;
  padding: 24px;
  border-radius: 12px;
  box-shadow: 0 2px 12px rgba(0, 0, 0, 0.08);
}

.table-header {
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

.position-table {
  .positive {
    color: #67c23a;
    font-weight: 600;
  }
  
  .negative {
    color: #f56c6c;
    font-weight: 600;
  }
}
</style>
