import { useState, useEffect } from 'react'
import { BACKEND_URL } from '../config'

// Polls GET /health every 10s. Returns true when the backend responds OK.
export function useBackendHealth() {
  const [online, setOnline] = useState(false)
  useEffect(() => {
    const check = async () => {
      try {
        const r = await fetch(`${BACKEND_URL}/health`, { signal: AbortSignal.timeout(3000) })
        setOnline(r.ok)
      } catch { setOnline(false) }
    }
    check()
    const id = setInterval(check, 10000)
    return () => clearInterval(id)
  }, [])
  return online
}
