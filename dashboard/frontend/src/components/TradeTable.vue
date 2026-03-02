<template>
  <div class="trade-table-container">
    <div class="table-header">
      <h3>📋 {{ title }}</h3>
      <el-tag v-if="safeTrades.length > 0" type="info">共 {{ safeTrades.length }} 条</el-tag>
    </div>
    
    <el-table 
      :data="safeTrades" 
      stripe 
      v-loading="loading"
      class="trade-table"
    >
      <el-table-column prop="trade_time" label="时间" width="180">
        <template #default="{ row }">
          {{ formatDateTime(row.trade_time) }}
        </template>
      </el-table-column>
      
      <el-table-column prop="vt_symbol" label="合约" width="120" />
      
      <el-table-column prop="direction" label="方向" width="80">
        <template #default="{ row }">
          <el-tag :type="getDirectionType(row.direction)" size="small">
            {{ getDirectionLabel(row.direction) }}
          </el-tag>
        </template>
      </el-table-column>
      
      <el-table-column prop="offset" label="开平" width="80">
        <template #default="{ row }">
          <el-tag :type="getOffsetType(row.offset)" size="small">
            {{ getOffsetLabel(row.offset) }}
          </el-tag>
        </template>
      </el-table-column>
      
      <el-table-column prop="price" label="价格" width="100">
        <template #default="{ row }">
          {{ formatPrice(row.price) }}
        </template>
      </el-table-column>
      
      <el-table-column prop="volume" label="手数" width="80" />
      
      <el-table-column prop="commission" label="手续费" width="100">
        <template #default="{ row }">
          {{ formatMoney(row.commission) }}
        </template>
      </el-table-column>
      
      <el-table-column prop="pnl" label="盈亏">
        <template #default="{ row }">
          <span :class="getPnlClass(row.pnl)">
            {{ row.pnl ? formatMoney(row.pnl) : '--' }}
          </span>
        </template>
      </el-table-column>
    </el-table>
    
    <el-empty v-if="!loading && safeTrades.length === 0" description="暂无成交记录" />
  </div>
</template>

<script setup lang="ts">
import { computed } from 'vue'
import type { Trade } from '@/types'
import { 
  formatDateTime, 
  formatMoney, 
  formatPrice,
  getPnlClass,
  getDirectionType,
  getDirectionLabel,
  getOffsetType,
  getOffsetLabel
} from '@/utils/formatters'

interface Props {
  trades: Trade[]
  title?: string
  loading?: boolean
}

const props = withDefaults(defineProps<Props>(), {
  title: '最近成交',
  loading: false
})

// 确保数据是数组
const safeTrades = computed(() => {
  return Array.isArray(props.trades) ? props.trades : []
})
</script>

<style scoped lang="scss">
.trade-table-container {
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

.trade-table {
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
