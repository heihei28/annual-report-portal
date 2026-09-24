import { useEffect, useRef } from 'react'
import * as echarts from 'echarts'
import type { EChartsOption } from 'echarts'

export interface ChartClick {
  name: string
  dataIndex: number
  seriesName?: string
}

interface Props {
  option: EChartsOption
  height?: number
  onClick?: (e: ChartClick) => void
}

export default function Chart({ option, height = 300, onClick }: Props) {
  const el = useRef<HTMLDivElement>(null)
  const inst = useRef<echarts.ECharts | null>(null)
  const last = useRef('')
  const handler = useRef(onClick)

  useEffect(() => {
    handler.current = onClick
  })

  useEffect(() => {
    if (!el.current) return
    const c = echarts.init(el.current)
    inst.current = c
    last.current = ''
    c.on('click', (p) => handler.current?.(p as unknown as ChartClick))
    const ro = new ResizeObserver(() => c.resize())
    ro.observe(el.current)
    return () => {
      ro.disconnect()
      c.dispose()
      inst.current = null
    }
  }, [])

  useEffect(() => {
    const s = JSON.stringify(option)
    if (s === last.current) return
    last.current = s
    inst.current?.setOption(option, true)
  })

  return <div ref={el} style={{ height, width: '100%', cursor: onClick ? 'pointer' : 'default' }} />
}