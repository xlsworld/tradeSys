import { ref, onMounted, onUnmounted } from 'vue'
import * as echarts from 'echarts'
import type { ECharts, EChartsOption } from 'echarts'
import type { EquityPoint, DailyPnl, BacktestResult } from '@/types'

/**
 * 使用权益曲线图表
 */
export function useEquityChart() {
  const chartRef = ref<HTMLDivElement | null>(null)
  let chartInstance: ECharts | null = null

  const initChart = (data: EquityPoint[]) => {
    if (!chartRef.value) return
    
    chartInstance = echarts.init(chartRef.value)
    
    const option: EChartsOption = {
      grid: { 
        left: '3%', 
        right: '4%', 
        bottom: '3%', 
        top: '10%',
        containLabel: true 
      },
      tooltip: { 
        trigger: 'axis',
        formatter: (params: any) => {
          const p = params[0]
          const date = p.dataIndex < data.length ? data[p.dataIndex].date : ''
          return `${date || ''}<br/>权益: ¥${p.value.toLocaleString()}`
        }
      },
      xAxis: { 
        type: 'category', 
        data: data.map((_, i) => i.toString()),
        axisLine: { lineStyle: { color: '#909399' } }
      },
      yAxis: { 
        type: 'value',
        axisLine: { lineStyle: { color: '#909399' } },
        splitLine: { lineStyle: { color: '#E4E7ED' } }
      },
      series: [{
        name: '权益',
        type: 'line',
        data: data.map(d => d.equity),
        smooth: true,
        symbol: 'none',
        lineStyle: { color: '#667eea', width: 2 },
        areaStyle: {
          color: {
            type: 'linear',
            x: 0, y: 0, x2: 0, y2: 1,
            colorStops: [
              { offset: 0, color: 'rgba(102, 126, 234, 0.3)' },
              { offset: 1, color: 'rgba(102, 126, 234, 0.05)' }
            ]
          }
        }
      }]
    }
    
    chartInstance.setOption(option)
  }

  const resize = () => chartInstance?.resize()
  
  const dispose = () => {
    chartInstance?.dispose()
    chartInstance = null
  }

  onUnmounted(dispose)

  return {
    chartRef,
    initChart,
    resize,
    dispose
  }
}

/**
 * 使用每日盈亏图表
 */
export function useDailyPnlChart() {
  const chartRef = ref<HTMLDivElement | null>(null)
  let chartInstance: ECharts | null = null

  const initChart = (data: DailyPnl[]) => {
    if (!chartRef.value) return
    
    chartInstance = echarts.init(chartRef.value)
    
    const option: EChartsOption = {
      grid: { 
        left: '3%', 
        right: '4%', 
        bottom: '3%', 
        top: '10%',
        containLabel: true 
      },
      tooltip: { 
        trigger: 'axis',
        formatter: (params: any) => {
          const p = params[0]
          return `${p.name}<br/>盈亏: ¥${p.value.toLocaleString()}`
        }
      },
      xAxis: { 
        type: 'category', 
        data: data.map(d => d.date),
        axisLabel: { 
          rotate: 45, 
          fontSize: 10,
          color: '#606266'
        },
        axisLine: { lineStyle: { color: '#DCDFE6' } }
      },
      yAxis: { 
        type: 'value',
        axisLine: { lineStyle: { color: '#909399' } },
        splitLine: { lineStyle: { color: '#E4E7ED' } }
      },
      series: [{
        name: '盈亏',
        type: 'bar',
        data: data.map(d => ({
          value: d.pnl,
          itemStyle: { color: d.pnl >= 0 ? '#67c23a' : '#f56c6c' }
        }))
      }]
    }
    
    chartInstance.setOption(option)
  }

  const resize = () => chartInstance?.resize()
  const dispose = () => {
    chartInstance?.dispose()
    chartInstance = null
  }

  onUnmounted(dispose)

  return {
    chartRef,
    initChart,
    resize,
    dispose
  }
}

/**
 * 使用回测详情图表（双Y轴：左轴资金曲线 + 右轴品种价格 + 买卖标记）
 */
export function useBacktestCharts() {
  const combinedChartRef = ref<HTMLDivElement | null>(null)
  let combinedChart: ECharts | null = null

  const initCombinedChart = (backtest: BacktestResult) => {
    if (!combinedChartRef.value) return
    if (!backtest.equity_curve && !backtest.price_curve) return

    combinedChart?.dispose()
    combinedChart = echarts.init(combinedChartRef.value)

    const equityCurve = backtest.equity_curve || []
    const priceCurve = backtest.price_curve || []
    const tradePairs = backtest.trade_pairs || []

    // 以资金曲线日期为主轴（通常更完整）
    const dates = equityCurve.length > 0
      ? equityCurve.map((d: any) => d.date)
      : priceCurve.map((d: any) => d.date)

    const equityData = equityCurve.map((d: any) => d.equity || d.value)

    // 构建价格日期索引以对齐
    const priceMap = new Map<string, number>()
    priceCurve.forEach((d: any) => priceMap.set(d.date, d.price || d.close))
    const priceData = dates.map((d: string) => priceMap.get(d) ?? null)

    // 构建买卖标记数据
    type MarkItem = { coord: [string, number]; symbol: string; symbolSize: number; label: { show: boolean; formatter: string; color: string; fontSize: number; fontWeight: string }; itemStyle: { color: string } }
    const entryMarks: MarkItem[] = []
    const exitMarks: MarkItem[] = []

    for (const tp of tradePairs) {
      const entryDate = tp.entry_date
      const exitDate = tp.exit_date
      const entryPrice = priceMap.get(entryDate) ?? tp.entry_price
      const exitPrice = priceMap.get(exitDate) ?? tp.exit_price

      // 开仓标记：多=红色向上三角，空=绿色向下三角
      const isLong = tp.direction === 'LONG'
      let entryLabel = isLong ? '多' : '空'

      entryMarks.push({
        coord: [entryDate, entryPrice],
        symbol: isLong ? 'triangle' : 'path://M0,0 L10,0 L5,10 Z',
        symbolSize: 12,
        label: {
          show: true,
          formatter: entryLabel,
          color: isLong ? '#f56c6c' : '#67c23a',
          fontSize: 11,
          fontWeight: 'bold'
        },
        itemStyle: { color: isLong ? '#f56c6c' : '#67c23a' }
      })

      // 平仓标记：用 "平" 或 "T" 标记
      // T = 日内平仓（holding_days <= 1）
      const isT = tp.holding_days !== undefined && tp.holding_days <= 1
      const exitLabel = isT ? 'T' : '平'

      exitMarks.push({
        coord: [exitDate, exitPrice],
        symbol: 'circle',
        symbolSize: 10,
        label: {
          show: true,
          formatter: exitLabel,
          color: '#909399',
          fontSize: 11,
          fontWeight: 'bold'
        },
        itemStyle: { color: '#909399' }
      })
    }

    const option: EChartsOption = {
      title: {
        text: `资金曲线 & ${backtest.vt_symbol} 价格`,
        left: 'center',
        textStyle: { fontSize: 14, color: '#303133' }
      },
      legend: {
        data: ['资金', '价格'],
        top: 30,
        textStyle: { fontSize: 12 }
      },
      grid: {
        left: '3%',
        right: '4%',
        bottom: '15%',
        top: '18%',
        containLabel: true
      },
      tooltip: {
        trigger: 'axis',
        axisPointer: { type: 'cross' },
        formatter: (params: any) => {
          if (!Array.isArray(params) || params.length === 0) return ''
          let html = `<b>${params[0].axisValue}</b><br/>`
          for (const p of params) {
            const color = p.color || '#666'
            const val = p.value != null ? Number(p.value).toLocaleString() : '--'
            const prefix = p.seriesName === '资金' ? '¥' : ''
            html += `<span style="display:inline-block;width:10px;height:10px;border-radius:50%;background:${color};margin-right:5px;"></span>${p.seriesName}: ${prefix}${val}<br/>`
          }
          return html
        }
      },
      xAxis: {
        type: 'category',
        data: dates,
        axisLabel: { rotate: 45, fontSize: 10 },
        axisLine: { lineStyle: { color: '#DCDFE6' } }
      },
      yAxis: [
        {
          type: 'value',
          name: '资金',
          position: 'left',
          axisLine: { lineStyle: { color: '#667eea' } },
          axisLabel: {
            formatter: (v: number) => {
              if (v >= 1000000) return (v / 10000).toFixed(0) + '万'
              if (v >= 10000) return (v / 10000).toFixed(1) + '万'
              return v.toFixed(0)
            }
          },
          splitLine: { lineStyle: { color: '#E4E7ED', type: 'dashed' } }
        },
        {
          type: 'value',
          name: '价格',
          position: 'right',
          axisLine: { lineStyle: { color: '#e6a23c' } },
          splitLine: { show: false }
        }
      ],
      series: [
        {
          name: '资金',
          type: 'line',
          yAxisIndex: 0,
          data: equityData,
          smooth: true,
          symbol: 'none',
          lineStyle: { color: '#667eea', width: 2 },
          areaStyle: {
            color: {
              type: 'linear',
              x: 0, y: 0, x2: 0, y2: 1,
              colorStops: [
                { offset: 0, color: 'rgba(102, 126, 234, 0.25)' },
                { offset: 1, color: 'rgba(102, 126, 234, 0.02)' }
              ]
            } as any
          }
        },
        {
          name: '价格',
          type: 'line',
          yAxisIndex: 1,
          data: priceData,
          smooth: true,
          symbol: 'none',
          lineStyle: { color: '#e6a23c', width: 2 },
          markPoint: {
            data: [...entryMarks, ...exitMarks] as any,
            animation: false
          }
        }
      ],
      dataZoom: [
        {
          type: 'inside',
          start: 0,
          end: 100
        },
        {
          type: 'slider',
          start: 0,
          end: 100,
          height: 20,
          bottom: 5
        }
      ]
    }

    combinedChart.setOption(option)
  }

  const resize = () => {
    combinedChart?.resize()
  }

  const dispose = () => {
    combinedChart?.dispose()
    combinedChart = null
  }

  onUnmounted(dispose)

  return {
    combinedChartRef,
    initCombinedChart,
    resize,
    dispose
  }
}

/**
 * 使用自动刷新
 */
export function useAutoRefresh(callback: () => void, interval: number = 10000) {
  let timer: number | null = null

  const start = () => {
    stop()
    timer = window.setInterval(callback, interval)
  }

  const stop = () => {
    if (timer) {
      clearInterval(timer)
      timer = null
    }
  }

  onMounted(start)
  onUnmounted(stop)

  return { start, stop }
}
