// The idempotency keys of uploads that have no answer yet. They live only as long as the page.

interface Attempt {
  name: string
  bytes: Uint8Array
  key: string
}

/** `crypto.randomUUID` is missing on plain HTTP away from localhost; this is not. */
const newKey = () => Array.from(crypto.getRandomValues(new Uint8Array(16)), b => b.toString(16).padStart(2, '0')).join('')

const sameBytes = (a: Uint8Array, b: Uint8Array) => a.length === b.length && a.every((byte, i) => byte === b[i])

export function createUploadKeys() {
  const unanswered: Attempt[] = []

  return {
    /**
     * The key to send `file` with. Every pick gives a new `File` object, so the same file
     * is one with the same name and content.
     */
    async keyFor(file: File): Promise<string> {
      const bytes = new Uint8Array(await file.arrayBuffer())
      let attempt = unanswered.find(a => a.name === file.name && sameBytes(a.bytes, bytes))
      if (!attempt) {
        attempt = { name: file.name, bytes, key: newKey() }
        unanswered.push(attempt)
      }
      return attempt.key
    },

    /** The API accepted or refused the upload: the next one is a new submission. */
    answered(key: string) {
      const index = unanswered.findIndex(a => a.key === key)
      if (index >= 0) unanswered.splice(index, 1)
    },
  }
}
