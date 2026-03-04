<template>
  <div id="app">
    <header class="app-header">
      <div class="header-content">
        <h1>🚀 TradingSystem 交易系统</h1>
        <p>实时监控面板 | 量化策略管理系统</p>
      </div>
      <div class="header-actions">
        <el-button 
          :type="isAutoRefresh ? 'success' : 'default'"
          size="small"
          @click="toggleAutoRefresh"
        >
          <el-icon><video-play v-if="!isAutoRefresh" /><video-pause v-else /></el-icon>
          {{ isAutoRefresh ? '自动刷新中' : '已暂停' }}
        </el-button>
        <el-button type="primary" size="small" @click="handleRefresh">
          <el-icon><refresh /></el-icon>
          刷新
        </el-button>
      </div>
    </header>

    <main class="main-container">
      <!-- 加载状态 -->
      <div v-if="loading" class="loading-wrapper">
        <el-skeleton :rows="10" animated />
      </div>

      <template v-else>
        <!-- 统计卡片 -->
        <section class="stats-section">
          <stats-card 
            label="总盈亏" 
            :value="totalPnl" 
            type="money"
            :highlight="true"
          />
          <stats-card 
            label="胜率" 
            :value="winRate" 
            type="percent"
          />
          
          <stats-card 
            label="交易次数" 
            :value="totalTrades" 
            type="number"
          />
          
          <stats-card 
            label="夏普比率" 
            :value="sharpeRatio" 
            type="raw"
          >
            {{ sharpeRatio > 0 ? sharpeRatio.toFixed(2) : '--' }}
          </stats-card>
        </section>

        <!-- 图表区域 -->
        <section class="charts-section">
          <equity-chart 
            :data="equityCurve" 
            title="权益曲线"
          />
          
          <daily-pnl-chart 
            :data="dailyPnl" 
            title="每日盈亏"
            @change-days="handleDaysChange"
          />
        </section>

        <!-- 数据表格 -->
        <section class="tables-section">
          <trade-table :trades="trades" />
          <position-table :positions="positions" />
        </section>

        <!-- 回测结果 -->
        <section class="backtest-section">
          <backtest-table 
            :results="backtestResults"
            :selected="selectedBacktest"
            :loading="loading"
            @select="handleSelectBacktest"
            @delete="handleDeleteBacktest"
            @refresh="fetchBacktestResults"
            @close-detail="clearSelectedBacktest"
          />
        </section>
      </template>
    </main>

    <footer class="app-footer">
      <p>TradingSystem Dashboard v1.0 | Vue3 + TypeScript</p>
    </footer>
  </div>
</template>

<script setup lang="ts">
import { ref, computed, onMounted, onUnmounted } from 'vue'
import { ElMessage } from 'element-plus'
import { Refresh, VideoPlay, VideoPause } from '@element-plus/icons-vue'

// 组件
import StatsCard from '@/components/StatsCard.vue'
import EquityChart from '@/components/EquityChart.vue'
import DailyPnlChart from '@/components/DailyPnlChart.vue'
import TradeTable from '@/components/TradeTable.vue'
import PositionTable from '@/components/PositionTable.vue'
import BacktestTable from '@/components/BacktestTable.vue'

// Store
import { useDashboardStore } from '@/stores/dashboard'

// 状态管理
const store = useDashboardStore()

// 本地状态
const isAutoRefresh = ref(true)
let refreshTimer: number | null = null

// 计算属性
const loading = computed(() => store.loading)
const totalPnl = computed(() => store.totalPnl)
const winRate = computed(() => store.winRate)
const totalTrades = computed(() => store.totalTrades)
const sharpeRatio = computed(() => store.sharpeRatio)
const equityCurve = computed(() => store.equityCurve)
const dailyPnl = computed(() => store.dailyPnl)
const trades = computed(() => store.trades)
const positions = computed(() => store.positions)
const backtestResults = computed(() => store.backtestResults)
const selectedBacktest = computed(() => store.selectedBacktest)
// 方法
const handleRefresh = async () => {
  await store.refreshAll()
  ElMessage.success('数据已刷新')
}

const toggleAutoRefresh = () => {
  isAutoRefresh.value = !isAutoRefresh.value
  if (isAutoRefresh.value) {
    startAutoRefresh()
    ElMessage.success('自动刷新已开启')
  } else {
    stopAutoRefresh()
    ElMessage.info('自动刷新已暂停')
  }
}

const startAutoRefresh = () => {
  stopAutoRefresh()
  refreshTimer = window.setInterval(() => {
    store.refreshAll()
  }, 10000)
}

const stopAutoRefresh = () => {
  if (refreshTimer) {
    clearInterval(refreshTimer)
    refreshTimer = null
  }
}

const handleDaysChange = (days: number) => {
  store.fetchDailyPnl(days)
}

const handleSelectBacktest = async (result: any) => {
  await store.fetchBacktestDetail(result.id)
}

const handleDeleteBacktest = async (id: number) => {
  const success = await store.deleteBacktest(id)
  if (success) {
    ElMessage.success('删除成功')
  } else {
    ElMessage.error('删除失败')
  }
}

const clearSelectedBacktest = () => {
  store.clearSelectedBacktest()
}

const fetchBacktestResults = () => {
  store.fetchBacktestResults()
}

// 生命周期
onMounted(async () => {
  await store.refreshAll()
  startAutoRefresh()
  
})

onUnmounted(() => {
  stopAutoRefresh()
})
</script>

<style lang="scss">
* {
  margin: 0;
  padding: 0;
  box-sizing: border-box;
}

body {
  font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, 'Helvetica Neue', Arial, sans-serif;
  background: #f5f7fa;
  color: #303133;
}

#app {
  min-height: 100vh;
  display: flex;
  flex-direction: column;
}

.app-header {
  background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
  color: white;
  padding: 30px;
  border-radius: 0 0 12px 12px;
  margin-bottom: 24px;
  display: flex;
  justify-content: space-between;
  align-items: center;
  
  .header-content {
    h1 {
      font-size: 28px;
      margin-bottom: 8px;
      font-weight: 700;
    }
    
    p {
      opacity: 0.9;
      font-size: 14px;
    }
  }
  
  .header-actions {
    display: flex;
    gap: 12px;
  }
}

.main-container {
  flex: 1;
  max-width: 1400px;
  width: 100%;
  margin: 0 auto;
  padding: 0 20px 40px;
}

.loading-wrapper {
  padding: 40px;
  background: white;
  border-radius: 12px;
  box-shadow: 0 2px 12px rgba(0, 0, 0, 0.08);
}

.stats-section {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(250px, 1fr));
  gap: 20px;
  margin-bottom: 24px;
}

.charts-section {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(400px, 1fr));
  gap: 24px;
  margin-bottom: 24px;
}

.tables-section {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(500px, 1fr));
  gap: 24px;
  margin-bottom: 24px;
}

.backtest-section {
  margin-bottom: 24px;
}

.app-footer {
  text-align: center;
  padding: 20px;
  color: #909399;
  font-size: 13px;
  border-top: 1px solid #e4e7ed;
}

// 响应式
@media (max-width: 768px) {
  .app-header {
    flex-direction: column;
    text-align: center;
    gap: 16px;
    
    .header-content h1 {
      font-size: 22px;
    }
  }
  
  .charts-section,
  .tables-section {
    grid-template-columns: 1fr;
  }
}
</style>
