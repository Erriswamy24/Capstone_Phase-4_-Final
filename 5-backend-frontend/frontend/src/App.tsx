import { useEffect, useState } from 'react'
import './App.css'

type Device = {
  device_id: string
  name: string
  device_type: 'router' | 'switch' | 'server'
  ip_address: string
  status: 'online' | 'offline'
}

function App() {
  const [devices, setDevices] = useState<Device[]>([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')

  useEffect(() => {
    const controller = new AbortController()
    async function loadDevices() {
      try {
        const response = await fetch('/devices', { signal: controller.signal })
        if (!response.ok) throw new Error(`Request failed (HTTP ${response.status})`)
        const data: Device[] = await response.json()
        setDevices(data)
      } catch (err) {
        if (!controller.signal.aborted) {
          setError(err instanceof Error ? err.message : 'Unable to load devices.')
        }
      } finally {
        if (!controller.signal.aborted) setLoading(false)
      }
    }
    void loadDevices()
    return () => controller.abort()
  }, [])

  const online = devices.filter((device) => device.status === 'online').length
  const offline = devices.filter((device) => device.status === 'offline').length

  return (
    <>
      <header><div className="container"><p className="brand">NETPULSE</p><p>Network monitoring dashboard</p></div></header>
      <main className="container">
        <div className="intro"><h1>Device overview</h1><p>Monitor your network inventory at a glance.</p></div>
        {loading ? <p role="status">Loading devices...</p> : error ? (
          <p role="alert">Unable to load devices: {error}</p>
        ) : (
          <>
            <section className="stats" aria-label="Device summary">
              <article><h2>Total Devices</h2><strong>{devices.length}</strong></article>
              <article><h2>Online Devices</h2><strong>{online}</strong></article>
              <article><h2>Offline Devices</h2><strong>{offline}</strong></article>
            </section>
            <section className="inventory">
              <h2>Device inventory</h2>
              {devices.length === 0 ? <p>No devices found.</p> : (
                <div className="table-scroll"><table>
                  <thead><tr><th scope="col">ID</th><th scope="col">Name</th><th scope="col">Type</th><th scope="col">IP address</th><th scope="col">Status</th></tr></thead>
                  <tbody>{devices.map((device) => (
                    <tr key={device.device_id}>
                      <td>{device.device_id}</td><td>{device.name}</td><td>{device.device_type}</td><td>{device.ip_address}</td>
                      <td><span className={`status ${device.status}`}>{device.status}</span></td>
                    </tr>
                  ))}</tbody>
                </table></div>
              )}
            </section>
          </>
        )}
      </main>
    </>
  )
}

export default App
