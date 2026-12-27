/** Whether the tab is hidden, passed in so tests can drive it. */
export interface Visibility {
  isHidden(): boolean
  /** Calls `listener` whenever the tab is hidden or shown; returns how to stop listening. */
  onChange(listener: () => void): () => void
}

export const systemVisibility: Visibility = {
  isHidden: () => document.hidden,
  onChange(listener) {
    document.addEventListener('visibilitychange', listener)
    return () => document.removeEventListener('visibilitychange', listener)
  },
}
