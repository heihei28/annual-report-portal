const esc = (s: string) =>
  s.replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' })[c] as string)

/** Axis tooltip that shows a full name (e.g. the course name) as its heading. */
export function axisTooltip(names: string[], suffix = '%') {
  return {
    trigger: 'axis' as const,
    formatter: (p: unknown) => {
      const rows = p as { dataIndex: number; marker: string; seriesName: string; value: number | null }[]
      if (!rows.length) return ''
      const head = esc(names[rows[0].dataIndex] ?? '')
      return (
        `<b>${head}</b><br/>` +
        rows.map((r) => `${r.marker} ${esc(r.seriesName)}: ${r.value ?? '—'}${suffix}`).join('<br/>')
      )
    },
  }
}