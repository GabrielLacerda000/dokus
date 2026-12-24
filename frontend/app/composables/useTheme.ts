export function useTheme() {
  const dark = useState('dark-theme', () => document.documentElement.getAttribute('data-theme') === 'dark')
  function toggle() {
    dark.value = !dark.value
    const theme = dark.value ? 'dark' : 'light'
    document.documentElement.setAttribute('data-theme', theme)
    try { localStorage.setItem('dokus-theme', theme) }
    catch { /* no storage: the choice lasts for this visit */ }
  }
  return { dark, toggle }
}
