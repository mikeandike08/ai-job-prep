import type { BoardElement } from '../api/client'

/** Changes whenever any element is added, edited or deleted (Excalidraw bumps `version`). */
export function boardKey(elements: readonly BoardElement[]): string {
  return elements.map((e) => `${e.id}:${e.version}`).join('|')
}

/** What we send and store: live elements only. */
export function liveElements(elements: readonly BoardElement[]): BoardElement[] {
  return elements.filter((e) => !e.isDeleted)
}

export function describeShort(elements: readonly BoardElement[]): string {
  const live = liveElements(elements)
  const shapes = live.filter((e) => ['rectangle', 'ellipse', 'diamond'].includes(e.type)).length
  const links = live.filter((e) => e.type === 'arrow' || e.type === 'line').length
  return `${shapes} ${shapes === 1 ? 'box' : 'boxes'}, ${links} ${links === 1 ? 'connection' : 'connections'}`
}
