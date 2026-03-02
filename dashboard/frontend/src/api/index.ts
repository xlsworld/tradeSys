import axios from 'axios'
import type { 
  ApiResponse,
  StrategySummary, 
  Trade, 
  PositionsResponse,
  EquityPoint,
  DailyPnl,
  BacktestResult 
} from '@/types'

// 简单的 axios 实例
export const api = axios.create({
  baseURL: '/api',
  timeout: 10000
})

// 导出 API 方法，返回原始响应，让调用者自己解构
export const dashboardApi = {
  // 返回 Promise<ApiResponse<T>>
  async getSummary() {
    return api.get<ApiResponse<StrategySummary>>('/v1/pnl/summary')
  },
  
  async getTrades(limit = 20) {
    return api.get<ApiResponse<Trade[]>>(`/v1/trades?limit=${limit}`)
  },
  
  async getPositions() {
    return api.get<ApiResponse<PositionsResponse>>('/v1/positions')
  },
  
  async getEquityCurve() {
    return api.get<ApiResponse<EquityPoint[]>>('/v1/pnl/equity')
  },
  
  async getDailyPnl(days = 30) {
    return api.get<ApiResponse<DailyPnl[]>>(`/v1/pnl/daily?days=${days}`)
  }
}

export const backtestApi = {
  async getResults() {
    return api.get<ApiResponse<BacktestResult[]>>('/v1/backtest/results')
  },
  
  async getDetail(id: number) {
    return api.get<ApiResponse<BacktestResult>>(`/v1/backtest/detail/${id}`)
  },
  
  async delete(id: number) {
    return api.delete<ApiResponse<void>>(`/v1/backtest/delete/${id}`)
  }
}
