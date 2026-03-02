import dayjs from 'dayjs'

/**
 * 格式化金额
 * @param val 数值
 * @returns 格式化后的字符串，如 "+¥123,456.78"
 */
export function formatMoney(val: number | null | undefined): string {
  if (val === null || val === undefined) return '--'
  const sign = val >= 0 ? '+' : ''
  return `${sign}¥${val.toLocaleString('zh-CN', { 
    minimumFractionDigits: 2, 
    maximumFractionDigits: 2 
  })}`
}

/**
 * 格式化百分比
 * @param val 小数，如 0.55
 * @returns 百分比字符串，如 "55.0%"
 */
export function formatPercent(val: number | null | undefined): string {
  if (val === null || val === undefined) return '--'
  return `${(val * 100).toFixed(1)}%`
}

/**
 * 格式化日期时间
 * @param val ISO 日期字符串或 Date
 * @returns 本地格式，如 "2024/1/15 09:30:00"
 */
export function formatDateTime(val: string | Date | null | undefined): string {
  if (!val) return '--'
  return dayjs(val).format('YYYY/MM/DD HH:mm:ss')
}

/**
 * 格式化日期
 * @param val ISO 日期字符串或 Date
 * @returns 本地格式，如 "2024/1/15"
 */
export function formatDate(val: string | Date | null | undefined): string {
  if (!val) return '--'
  return dayjs(val).format('YYYY/MM/DD')
}

/**
 * 格式化价格
 * @param val 价格数值
 * @param decimals 小数位数
 * @returns 格式化后的价格
 */
export function formatPrice(val: number | null | undefined, decimals: number = 2): string {
  if (val === null || val === undefined) return '--'
  return val.toFixed(decimals)
}

/**
 * 获取盈亏颜色类名
 * @param val 数值
 * @returns 'positive' | 'negative' | ''
 */
export function getPnlClass(val: number | null | undefined): string {
  if (val === null || val === undefined) return ''
  return val >= 0 ? 'positive' : 'negative'
}

/**
 * 获取方向标签类型
 * @param direction 'LONG' | 'SHORT'
 * @returns Element Plus tag type
 */
export function getDirectionType(direction: string): 'danger' | 'success' {
  return direction === 'LONG' ? 'danger' : 'success'
}

/**
 * 获取方向中文
 * @param direction 'LONG' | 'SHORT'
 * @returns '多' | '空'
 */
export function getDirectionLabel(direction: string): string {
  return direction === 'LONG' ? '多' : '空'
}

/**
 * 获取开平标签类型
 * @param offset 'OPEN' | 'CLOSE'
 * @returns Element Plus tag type
 */
export function getOffsetType(offset: string): 'primary' | 'warning' {
  return offset === 'OPEN' ? 'primary' : 'warning'
}

/**
 * 获取开平中文
 * @param offset 'OPEN' | 'CLOSE'
 * @returns '开' | '平'
 */
export function getOffsetLabel(offset: string): string {
  return offset === 'OPEN' ? '开' : '平'
}

/**
 * 计算最大回撤
 * @param equityCurve 权益曲线数组
 * @returns 最大回撤百分比
 */
export function calculateMaxDrawdown(equityCurve: number[]): number {
  if (equityCurve.length < 2) return 0
  
  let maxDrawdown = 0
  let peak = equityCurve[0]
  
  for (const equity of equityCurve) {
    if (equity > peak) {
      peak = equity
    } else {
      const drawdown = (peak - equity) / peak
      maxDrawdown = Math.max(maxDrawdown, drawdown)
    }
  }
  
  return -maxDrawdown * 100
}

/**
 * 延迟函数
 * @param ms 毫秒
 */
export function sleep(ms: number): Promise<void> {
  return new Promise(resolve => setTimeout(resolve, ms))
}
