export function equalYearComparison(fullStart:string, recent: {start_date:string; end_date_exclusive:string}) {
  const current = recent.start_date
  const date = new Date(current + 'T00:00:00Z')
  date.setUTCFullYear(date.getUTCFullYear() - 1)
  const previous = date.toISOString().slice(0,10)
  if (previous < fullStart) return undefined
  return { previous:{ start: previous, end: current }, current:{ start: current, end: recent.end_date_exclusive }, group_limit:1 }
}
