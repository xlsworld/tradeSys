<template>
  <div class="backtest-table-container">
    <div class="table-header">
      <h3>📊 {{ title }}</h3>
      <el-button type="primary" size="small" @click="$emit('refresh')">
        <el-icon><refresh /></el-icon>
        刷新
      </el-button>
    </div>
    
    <el-table 
      :data="safeResults" 
      stripe 
      v-loading="loading"
      highlight-current-row
      @row-click="handleRowClick"
      class="backtest-table"
    >
      <el-table-column prop="id" label="ID" width="60" />
      
      <el-table-column prop="strategy_name" label="策略" width="120" />
      
      <el-table-column prop="vt_symbol" label="合约" width="100">
        <template #default="{ row }">
          <el-tag v-if="row.vt_symbol === 'ALL'" type="warning" size="small">全品种</el-tag>
          <span v-else>{{ row.vt_symbol }}</span>
        </template>
      </el-table-column>
      
      <el-table-column prop="start_date" label="开始" width="100" />
      
      <el-table-column prop="end_date" label="结束" width="100" />
      
      <el-table-column prop="total_return_pct" label="收益率">
        <template #default="{ row }">
          <span :class="getPnlClass(row.total_return_pct)">
            {{ row.total_return_pct?.toFixed(2) }}%
          </span>
        </template>
      </el-table-column>
      
      <el-table-column prop="total_trades" label="交易数" width="80" />
      
      <el-table-column prop="win_rate" label="胜率">
        <template #default="{ row }">
          {{ (row.win_rate * 100).toFixed(1) }}%
        </template>
      </el-table-column>
      
      <el-table-column prop="max_drawdown" label="最大回撤">
        <template #default="{ row }">
          <span class="negative">{{ row.max_drawdown?.toFixed(2) }}%</span>
        </template>
      </el-table-column>
      
      <el-table-column prop="profit_loss_ratio" label="盈亏比" width="80">
        <template #default="{ row }">
          {{ row.profit_loss_ratio ? row.profit_loss_ratio.toFixed(2) : '--' }}
        </template>
      </el-table-column>
      
      <el-table-column label="操作" width="80" fixed="right">
        <template #default="{ row }">
          <el-button 
            type="danger" 
            size="small" 
            @click.stop="handleDelete(row)"
          >
            删除
          </el-button>
        </template>
      </el-table-column>
    </el-table>
    
    <!-- 回测详情面板 -->
    <div v-if="selected" class="backtest-detail">
      <div class="detail-header">
        <h4>📈 {{ selected.strategy_name }} - {{ selected.vt_symbol }} 详情</h4>
        <el-button type="text" @click="$emit('close-detail')">
          <el-icon><close /></el-icon>
        </el-button>
      </div>
      
      <div class="detail-stats">
        <div class="stat-item">
          <div class="label">初始资金</div>
          <div class="value">{{ formatMoney(selected.initial_capital) }}</div>
        </div>
        <div class="stat-item">
          <div class="label">最终资金</div>
          <div class="value">{{ formatMoney(selected.final_capital) }}</div>
        </div>
        <div class="stat-item">
          <div class="label">总盈亏</div>
          <div class="value" :class="getPnlClass(selected.total_return)">
            {{ formatMoney(selected.total_return) }}
          </div>
        </div>
        <div class="stat-item">
          <div class="label">收益率</div>
          <div class="value" :class="getPnlClass(selected.total_return_pct)">
            {{ selected.total_return_pct?.toFixed(2) }}%
          </div>
        </div>
        <div class="stat-item">
          <div class="label">买入持有</div>
          <div class="value" :class="getPnlClass(selected.buy_hold_return)">
            {{ selected.vt_symbol === 'ALL' ? '--' : ((selected.buy_hold_return?.toFixed(2) || '--') + '%') }}
          </div>
        </div>
        <div class="stat-item">
          <div class="label">超额收益</div>
          <div class="value" :class="getPnlClass(selected.excess_return)">
            {{ selected.vt_symbol === 'ALL' ? '--' : ((selected.excess_return?.toFixed(2) || '--') + '%') }}
          </div>
        </div>
      </div>
      
      <!-- 图表区域：双Y轴（左资金 + 右价格 + 买卖标记） -->
      <div class="detail-charts" v-if="selected.equity_curve && selected.equity_curve.length > 0">
        <div class="chart-wrapper full-width">
          <div ref="combinedChartRef" class="chart combined-chart"></div>
        </div>
      </div>

      <!-- 交易明细表格 -->
      <div v-if="tradePairs.length > 0" class="detail-trades">
        <h5>交易明细（共 {{ tradePairs.length }} 笔）</h5>
        <el-table :data="tradePairs" stripe size="small" class="trade-pairs-table">
          <el-table-column v-if="selected?.vt_symbol === 'ALL'" prop="symbol_name" label="品种" width="80">
            <template #default="{ row }">{{ row.symbol_name || row.symbol || '--' }}</template>
          </el-table-column>
          <el-table-column prop="direction" label="方向" width="70">
            <template #default="{ row }">
              <el-tag :type="row.direction === 'LONG' ? 'success' : 'danger'" size="small">
                {{ row.direction === 'LONG' ? '多' : '空' }}
              </el-tag>
            </template>
          </el-table-column>
          <el-table-column prop="entry_action" label="类型" width="90">
            <template #default="{ row }">
              <el-tag size="small" type="info">{{ formatAction(row.entry_action) }}</el-tag>
            </template>
          </el-table-column>
          <el-table-column prop="entry_date" label="开仓日期" width="110">
            <template #default="{ row }">{{ formatDate(row.entry_date) }}</template>
          </el-table-column>
          <el-table-column prop="entry_price" label="开仓价" width="100" align="right">
            <template #default="{ row }">{{ row.entry_price?.toFixed(2) }}</template>
          </el-table-column>
          <el-table-column prop="exit_date" label="平仓日期" width="110">
            <template #default="{ row }">{{ formatDate(row.exit_date) }}</template>
          </el-table-column>
          <el-table-column prop="exit_price" label="平仓价" width="100" align="right">
            <template #default="{ row }">{{ row.exit_price?.toFixed(2) }}</template>
          </el-table-column>
          <el-table-column prop="volume" label="手数" width="60" align="right" />
          <el-table-column prop="holding_days" label="持仓天数" width="80" align="right" />
          <el-table-column prop="profit" label="盈亏" width="110" align="right">
            <template #default="{ row }">
              <span :class="getPnlClass(row.profit)">
                {{ row.profit >= 0 ? '+' : '' }}{{ row.profit?.toFixed(2) }}
              </span>
            </template>
          </el-table-column>
          <el-table-column prop="profit_pct" label="收益率" width="90" align="right">
            <template #default="{ row }">
              <span :class="getPnlClass(row.profit_pct)">
                {{ row.profit_pct >= 0 ? '+' : '' }}{{ row.profit_pct?.toFixed(2) }}%
              </span>
            </template>
          </el-table-column>
          <el-table-column prop="exit_type" label="平仓原因" width="100">
            <template #default="{ row }">{{ formatExitType(row.exit_type) }}</template>
          </el-table-column>
        </el-table>
      </div>
    </div>
    
    <el-empty v-if="!loading && safeResults.length === 0" description="暂无回测结果" />
  </div>
</template>

<script setup lang="ts">
import { watch, nextTick, computed } from 'vue'
import { ElMessageBox } from 'element-plus'
import { Refresh, Close } from '@element-plus/icons-vue'
import type { BacktestResult } from '@/types'
import { formatMoney, getPnlClass } from '@/utils/formatters'
import { useBacktestCharts } from '@/composables/useCharts'

interface Props {
  results: BacktestResult[]
  selected?: BacktestResult | null
  title?: string
  loading?: boolean
}

interface Emits {
  (e: 'select', result: BacktestResult): void
  (e: 'delete', id: number): void
  (e: 'refresh'): void
  (e: 'close-detail'): void
}

const props = withDefaults(defineProps<Props>(), {
  title: '回测结果',
  selected: null,
  loading: false
})

const emit = defineEmits<Emits>()

const { 
  combinedChartRef, 
  initCombinedChart 
} = useBacktestCharts()

// 确保数据是数组
const safeResults = computed(() => {
  return Array.isArray(props.results) ? props.results : []
})

// 交易配对明细
const tradePairs = computed(() => {
  return Array.isArray(props.selected?.trade_pairs) ? props.selected!.trade_pairs : []
})

const handleRowClick = (row: BacktestResult) => {
  emit('select', row)
}

const handleDelete = async (row: BacktestResult) => {
  try {
    await ElMessageBox.confirm(
      `确认删除 ${row.strategy_name} 策略回测品类 ${row.vt_symbol} 的结果？`,
      '删除确认',
      { confirmButtonText: '确认删除', cancelButtonText: '取消', type: 'warning' }
    )
    emit('delete', row.id)
  } catch {
    // 用户点了取消
  }
}

// 格式化日期：20250101 -> 2025-01-01
const formatDate = (d: string) => {
  if (!d || d.length < 8) return d || '--'
  return `${d.slice(0, 4)}-${d.slice(4, 6)}-${d.slice(6, 8)}`
}

// 格式化开仓类型
const formatAction = (action: string) => {
  const map: Record<string, string> = {
    'BUY': '首次做多',
    'SHORT': '首次做空',
    'ADD_LONG': '加仓多',
    'ADD_SHORT': '加仓空',
  }
  return map[action] || action
}

// 格式化平仓原因
const formatExitType = (t: string) => {
  const map: Record<string, string> = {
    'STOP_LOSS': '止损',
    'CLOSE_ALL': '平仓',
    'TAKE_PROFIT': '止盈',
    'TRAILING_STOP': '追踪止损',
  }
  return map[t] || t
}

// 监听选中项变化，渲染图表
watch(() => props.selected, (newVal) => {
  if (newVal) {
    nextTick(() => {
      initCombinedChart(newVal)
    })
  }
}, { immediate: true })
</script>

<style scoped lang="scss">
.backtest-table-container {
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

.backtest-table {
  .positive {
    color: #67c23a;
    font-weight: 600;
  }
  
  .negative {
    color: #f56c6c;
    font-weight: 600;
  }
}

.backtest-detail {
  margin-top: 24px;
  padding: 20px;
  background: #f5f7fa;
  border-radius: 8px;
  
  .detail-header {
    display: flex;
    justify-content: space-between;
    align-items: center;
    margin-bottom: 16px;
    
    h4 {
      margin: 0;
      color: #303133;
    }
  }
}

.detail-stats {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(150px, 1fr));
  gap: 15px;
  margin: 15px 0;
  
  .stat-item {
    text-align: center;
    padding: 15px;
    background: white;
    border-radius: 8px;
    box-shadow: 0 1px 4px rgba(0, 0, 0, 0.05);
    
    .label {
      font-size: 12px;
      color: #909399;
      margin-bottom: 8px;
    }
    
    .value {
      font-size: 18px;
      font-weight: 700;
      color: #303133;
      
      &.positive {
        color: #67c23a;
      }
      
      &.negative {
        color: #f56c6c;
      }
    }
  }
}

.detail-charts {
  margin-top: 20px;
  
  .chart-wrapper {
    background: white;
    padding: 15px;
    border-radius: 8px;
    
    &.full-width {
      width: 100%;
    }
    
    h5 {
      margin: 0 0 10px 0;
      color: #606266;
      font-size: 14px;
    }
    
    .chart {
      height: 250px;
    }
    
    .combined-chart {
      height: 420px;
    }
  }
}

.detail-trades {
  margin-top: 20px;
  background: white;
  padding: 15px;
  border-radius: 8px;
  
  h5 {
    margin: 0 0 12px 0;
    color: #606266;
    font-size: 14px;
  }
  
  .trade-pairs-table {
    .positive {
      color: #67c23a;
      font-weight: 600;
    }
    .negative {
      color: #f56c6c;
      font-weight: 600;
    }
  }
}
</style>
