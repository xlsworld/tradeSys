import { defineStore } from 'pinia'
import { ref, computed } from 'vue'
import type { 
  StrategySummary, 
  Trade, 
  Position, 
  EquityPoint, 
  DailyPnl,
  BacktestResult 
} from '@/types'
import { dashboardApi, backtestApi } from '@/api'

// 辅助函数：从响应中提取数据
function unwrap<T>(res: { data: { code: number; message: string; data: T } }): T {
  if (res.data.code !== 200) {
    throw new Error(res.data.message)
  }
  return res.data.data
}

export const useDashboardStore = defineStore('dashboard', () => {
  // State
  const summary = ref<StrategySummary | null>(null)
  const trades = ref<Trade[]>([])
  const positions = ref<Position[]>([])
  const equityCurve = ref<EquityPoint[]>([])
  const dailyPnl = ref<DailyPnl[]>([])
  const backtestResults = ref<BacktestResult[]>([])
  const selectedBacktest = ref<BacktestResult | null>(null)
  const loading = ref(false)
  const error = ref<string | null>(null)

  // Getters
  const totalPnl = computed(() => summary.value?.total_pnl ?? 0)
  const winRate = computed(() => summary.value?.win_rate ?? 0)
  const totalTrades = computed(() => summary.value?.total_trades ?? 0)
  const sharpeRatio = computed(() => summary.value?.sharpe_ratio ?? 0)
  const isPositiveReturn = computed(() => totalPnl.value >= 0)

  // Actions
  async function fetchSummary() {
    try {
      error.value = null
      const res = await dashboardApi.getSummary()
      summary.value = unwrap(res)
    } catch (e) {
      error.value = '获取汇总数据失败'
      console.error(e)
    }
  }

  async function fetchTrades(limit = 20) {
    try {
      const res = await dashboardApi.getTrades(limit)
      trades.value = unwrap(res)
    } catch (e) {
      console.error('获取成交记录失败:', e)
      trades.value = []
    }
  }

  async function fetchPositions() {
    try {
      const res = await dashboardApi.getPositions()
      const data = unwrap(res)
      positions.value = data.positions || []
    } catch (e) {
      console.error('获取持仓失败:', e)
      positions.value = []
    }
  }

  async function fetchEquityCurve() {
    try {
      const res = await dashboardApi.getEquityCurve()
      equityCurve.value = unwrap(res)
    } catch (e) {
      console.error('获取权益曲线失败:', e)
      equityCurve.value = []
    }
  }

  async function fetchDailyPnl(days = 30) {
    try {
      const res = await dashboardApi.getDailyPnl(days)
      dailyPnl.value = unwrap(res)
    } catch (e) {
      console.error('获取每日盈亏失败:', e)
      dailyPnl.value = []
    }
  }

  async function fetchBacktestResults() {
    try {
      const res = await backtestApi.getResults()
      backtestResults.value = unwrap(res)
    } catch (e) {
      console.error('获取回测结果失败:', e)
      backtestResults.value = []
    }
  }

  async function fetchBacktestDetail(id: number) {
    try {
      const res = await backtestApi.getDetail(id)
      selectedBacktest.value = unwrap(res)
    } catch (e) {
      console.error('获取回测详情失败:', e)
    }
  }

  async function deleteBacktest(id: number) {
    try {
      await backtestApi.delete(id)
      backtestResults.value = backtestResults.value.filter(r => r.id !== id)
      if (selectedBacktest.value?.id === id) {
        selectedBacktest.value = null
      }
      return true
    } catch (e) {
      console.error('删除回测失败:', e)
      return false
    }
  }

  // 首次加载标记
  const initialized = ref(false)

  async function refreshAll() {
    // 仅首次加载时显示骨架屏，后续静默刷新
    if (!initialized.value) {
      loading.value = true
    }
    await Promise.all([
      fetchSummary(),
      fetchTrades(),
      fetchPositions(),
      fetchEquityCurve(),
      fetchDailyPnl(),
      fetchBacktestResults()
    ])
    loading.value = false
    initialized.value = true
  }

  function selectBacktest(result: BacktestResult) {
    selectedBacktest.value = result
  }

  function clearSelectedBacktest() {
    selectedBacktest.value = null
  }

  return {
    // State
    summary,
    trades,
    positions,
    equityCurve,
    dailyPnl,
    backtestResults,
    selectedBacktest,
    loading,
    error,
    // Getters
    totalPnl,
    winRate,
    totalTrades,
    sharpeRatio,
    isPositiveReturn,
    // Actions
    fetchSummary,
    fetchTrades,
    fetchPositions,
    fetchEquityCurve,
    fetchDailyPnl,
    fetchBacktestResults,
    fetchBacktestDetail,
    deleteBacktest,
    refreshAll,
    selectBacktest,
    clearSelectedBacktest
  }
})
