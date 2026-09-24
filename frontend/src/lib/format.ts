export const pct = (v: number | null | undefined) =>
  v === null || v === undefined ? '—' : `${v}%`