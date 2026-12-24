/** Screen-reader announcements through a single live region. */
export function useLiveMessage() {
  const message = useState('announcer', () => '')
  function announce(text: string) {
    message.value = ''
    setTimeout(() => { message.value = text }, 50)
  }
  return { message, announce }
}
