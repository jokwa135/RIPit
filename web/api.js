const T = typeof window !== 'undefined' ? window.__TAURI__ : null

export async function invoke(cmd, args = {}) {
  if (!T?.core?.invoke) {
    throw new Error(`Tauri runtime unavailable (${cmd})`)
  }
  return T.core.invoke(cmd, args)
}

export async function listen(event, handler) {
  if (!T?.event?.listen) return () => {}
  return T.event.listen(event, (e) => handler(e.payload))
}

export function getWindow() {
  return T?.window?.getCurrentWindow ? T.window.getCurrentWindow() : null
}

export async function readClipboard() {
  if (navigator.clipboard?.readText) {
    return (await navigator.clipboard.readText()).trim()
  }
  throw new Error('Clipboard API unavailable')
}
