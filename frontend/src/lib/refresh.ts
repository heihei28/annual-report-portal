import type { QueryClient } from '@tanstack/react-query'

/** After a data write, refresh every screen that shows academic numbers. */
export function refreshAfterWrite(qc: QueryClient) {
  for (const k of ['imports', 'dash', 'class', 'student', 'alerts', 'alert']) {
    void qc.invalidateQueries({ queryKey: [k] })
  }
}

export const todayLocal = () => new Date().toLocaleDateString('en-CA') // YYYY-MM-DD in local time