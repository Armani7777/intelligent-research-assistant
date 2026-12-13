import { clsx, type ClassValue } from 'clsx'
import { twMerge } from 'tailwind-merge'

export function cn(...inputs: ClassValue[]): string {
  return twMerge(clsx(inputs))
}

/** Authors list formatted for dense tables: "A, B, C +3". */
export function shortAuthors(authors: string[], max = 3): string {
  if (authors.length === 0) return ''
  const head = authors.slice(0, max).join(', ')
  return authors.length > max ? `${head} +${authors.length - max}` : head
}
