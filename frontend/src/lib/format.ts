export const percent = (value: number, digits = 0) => `${(value * 100).toFixed(digits)}%`

export const plural = (n: number, one: string, many = `${one}s`) => `${n.toLocaleString('en-US')} ${n === 1 ? one : many}`

const shortDate = new Intl.DateTimeFormat('en-GB', { day: 'numeric', month: 'short', timeZone: 'UTC' })
const longDate = new Intl.DateTimeFormat('en-GB', { day: 'numeric', month: 'short', year: 'numeric', timeZone: 'UTC' })

export const formatDate = (iso: string, style: 'short' | 'long' = 'long') =>
  iso ? (style === 'short' ? shortDate : longDate).format(new Date(iso)) : 'unknown date'

export const daysBetween = (from: string, to: string) =>
  Math.round((new Date(to).getTime() - new Date(from).getTime()) / 86_400_000)

export const initials = (name: string) => {
  const words = name.split(/[\s.]+/).filter(Boolean)
  return (words.length > 1 ? words[0][0] + words[1][0] : name.slice(0, 2)).toUpperCase()
}
