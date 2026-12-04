import { useCallback, useEffect, useRef, useState } from 'react'
import type { FormEvent } from 'react'
import { ApiError, getAnalytics, listDevices, registerDevice, updateDeviceStatus } from './api'
import type { Analytics, Device, DeviceType, User } from './api'
import { useAuth } from './auth'
import './App.css'

const emptyDevice: Device = {
  device_id: '', name: '', device_type: 'router', ip_address: '', status: 'online',
}

function LoginPage() {
  const { signIn } = useAuth()
  const [username, setUsername] = useState('')
  const [password, setPassword] = useState('')
  const [showPassword, setShowPassword] = useState(false)
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState('')

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    setLoading(true)
    setError('')
    try {
      await signIn(username, password)
      setPassword('')
    } catch {
      setError('Unable to sign in. Check your credentials and connection.')
    } finally {
      setLoading(false)
    }
  }
  return <main className="login-page"><form className="panel login-form" onSubmit={submit}>
    <p className="brand login-brand">NETPULSE</p><h1>Sign in</h1>
    <label>Username<input autoComplete="username" required value={username} onChange={(e) => setUsername(e.target.value)} /></label>
    <label>Password<input autoComplete="current-password" required type={showPassword ? 'text' : 'password'} value={password} onChange={(e) => setPassword(e.target.value)} /></label>
    <button className="secondary" type="button" onClick={() => setShowPassword(!showPassword)}>{showPassword ? 'Hide password' : 'Show password'}</button>
    {error && <p role="alert">{error}</p>}
    <button disabled={loading} type="submit">{loading ? 'Signing in...' : 'Sign in'}</button>
  </form></main>
}

function App() {
  const { auth } = useAuth()
  if (!auth) return <LoginPage />
  return <Dashboard key={auth.token} token={auth.token} user={auth.user} />
}

function Dashboard({ token, user }: { token: string; user: User }) {
  const { signOut } = useAuth()
  const [devices, setDevices] = useState<Device[]>([])
  const [allDevices, setAllDevices] = useState<Device[]>([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [search, setSearch] = useState('')
  const [status, setStatus] = useState('')
  const [type, setType] = useState('')
  const [refresh, setRefresh] = useState(0)
  const [showForm, setShowForm] = useState(false)
  const [form, setForm] = useState<Device>(emptyDevice)
  const [submitting, setSubmitting] = useState(false)
  const [formError, setFormError] = useState('')
  const [success, setSuccess] = useState('')
  const [analytics, setAnalytics] = useState<Analytics | null>(null)
  const [analyticsError, setAnalyticsError] = useState('')
  const [actionError, setActionError] = useState('')
  const [updating, setUpdating] = useState('')
  const actionControllers = useRef(new Set<AbortController>())

  const handleError = useCallback((err: unknown): string => {
    if (err instanceof ApiError && err.status === 401) signOut()
    return err instanceof Error ? err.message : 'A network error occurred.'
  }, [signOut])

  useEffect(() => {
    const controllers = actionControllers.current
    return () => { controllers.forEach((controller) => controller.abort()); controllers.clear() }
  }, [])

  useEffect(() => {
    const controller = new AbortController()
    setAnalytics(null)
    setAnalyticsError('')
    getAnalytics(token, controller.signal).then(setAnalytics).catch((err: unknown) => {
      if (!controller.signal.aborted) {
        setAnalyticsError(handleError(err))
      }
    })
    return () => controller.abort()
  }, [refresh, token, handleError])

  useEffect(() => {
    const controller = new AbortController()
    const params = new URLSearchParams()
    if (search.trim()) params.set('search', search.trim())
    if (status) params.set('status', status)
    if (type) params.set('device_type', type)
    async function loadDevices() {
      setLoading(true)
      setError('')
      try {
        const [all, filtered] = await Promise.all([
          listDevices(token, new URLSearchParams(), controller.signal),
          listDevices(token, params, controller.signal),
        ])
        setAllDevices(all)
        setDevices(filtered)
      } catch (err) {
        if (!controller.signal.aborted) {
          setError(handleError(err))
        }
      } finally {
        if (!controller.signal.aborted) setLoading(false)
      }
    }
    void loadDevices()
    return () => controller.abort()
  }, [search, status, type, refresh, token, handleError])

  async function submitDevice(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (!form.device_id.trim() || !form.name.trim() || !form.ip_address.trim()) {
      setFormError('Please complete all fields.')
      return
    }
    setSubmitting(true)
    setFormError('')
    setSuccess('')
    const controller = new AbortController()
    actionControllers.current.add(controller)
    try {
      await registerDevice(token, {
        ...form, device_id: form.device_id.trim(), name: form.name.trim(), ip_address: form.ip_address.trim(),
      }, controller.signal)
      if (controller.signal.aborted) return
      setForm(emptyDevice)
      setShowForm(false)
      setSuccess('Device added successfully.')
      setRefresh((value) => value + 1)
    } catch (err) {
      if (!controller.signal.aborted) setFormError(handleError(err))
    } finally {
      actionControllers.current.delete(controller)
      if (!controller.signal.aborted) setSubmitting(false)
    }
  }

  async function changeStatus(device: Device) {
    setActionError('')
    setUpdating(device.device_id)
    const controller = new AbortController()
    actionControllers.current.add(controller)
    try {
      await updateDeviceStatus(token, device, controller.signal)
      if (!controller.signal.aborted) setRefresh((value) => value + 1)
    } catch (err) {
      if (!controller.signal.aborted) setActionError(handleError(err))
    } finally {
      actionControllers.current.delete(controller)
      if (!controller.signal.aborted) setUpdating('')
    }
  }

  const online = allDevices.filter((device) => device.status === 'online').length
  const offline = allDevices.filter((device) => device.status === 'offline').length

  return (
    <>
      <header><div className="container heading-row"><div><p className="brand">NETPULSE</p><p>Network monitoring dashboard</p></div><div>{user.username} ({user.role}) <button className="secondary" onClick={signOut}>Log out</button></div></div></header>
      <main className="container">
        <div className="intro heading-row"><div><h1>Device overview</h1><p>Monitor your network inventory at a glance.</p></div>
          {user.role === 'admin' && <button type="button" onClick={() => { setShowForm(!showForm); setFormError('') }}>
            {showForm ? 'Close form' : 'Add Device'}
          </button>}
        </div>
        {success && <p role="status">{success}</p>}
        {showForm && <form className="panel form-grid" onSubmit={submitDevice}>
          <h2>Add Device</h2>
          <label>Device ID<input required value={form.device_id} onChange={(e) => setForm({ ...form, device_id: e.target.value })} /></label>
          <label>Name<input required value={form.name} onChange={(e) => setForm({ ...form, name: e.target.value })} /></label>
          <label>Type<select value={form.device_type} onChange={(e) => {
            const value = e.target.value
            if (value === 'router' || value === 'switch' || value === 'server') setForm({ ...form, device_type: value })
          }}>
            <option value="router">Router</option><option value="switch">Switch</option><option value="server">Server</option>
          </select></label>
          <label>IPv4 address<input required value={form.ip_address} onChange={(e) => setForm({ ...form, ip_address: e.target.value })} /></label>
          {formError && <p role="alert">{formError}</p>}
          <button disabled={submitting} type="submit">{submitting ? 'Adding...' : 'Save device'}</button>
        </form>}
        {!loading && !error && <section className="stats" aria-label="Device summary">
          <article><h2>Total Devices</h2><strong>{allDevices.length}</strong></article>
          <article><h2>Online Devices</h2><strong>{online}</strong></article>
          <article><h2>Offline Devices</h2><strong>{offline}</strong></article>
        </section>}
        <section className="inventory">
          <h2>Device inventory</h2>
          {actionError && <p role="alert">{actionError}</p>}
          <div className="filters">
            <label>Search<input value={search} onChange={(e) => setSearch(e.target.value)} placeholder="Name, ID or IP" /></label>
            <label>Status<select value={status} onChange={(e) => setStatus(e.target.value)}>
              <option value="">All statuses</option><option value="online">Online</option><option value="offline">Offline</option>
            </select></label>
            <label>Device type<select value={type} onChange={(e) => setType(e.target.value)}>
              <option value="">All types</option><option value="router">Router</option><option value="switch">Switch</option><option value="server">Server</option>
            </select></label>
            <button type="button" className="secondary" onClick={() => { setSearch(''); setStatus(''); setType('') }}>Clear Filters</button>
          </div>
          {loading ? <p role="status">Loading devices...</p> : error ? (
            <p role="alert">{error}</p>
          ) : devices.length === 0 ? <p>No devices match your filters.</p> : (
            <div className="table-scroll">
              <table>
                <thead><tr><th scope="col">ID</th><th scope="col">Name</th><th scope="col">Type</th><th scope="col">IP address</th><th scope="col">Status</th>{user.role === 'admin' && <th scope="col">Action</th>}</tr></thead>
                <tbody>{devices.map((device) => (
                  <tr key={device.device_id}>
                    <td>{device.device_id}</td><td>{device.name}</td><td>{device.device_type}</td><td>{device.ip_address}</td>
                    <td><span className={`status ${device.status}`}>{device.status}</span></td>
                    {user.role === 'admin' && <td><button className="secondary" type="button" disabled={Boolean(updating)} onClick={() => void changeStatus(device)}>{updating === device.device_id ? 'Updating...' : `Mark ${device.status === 'online' ? 'offline' : 'online'}`}</button></td>}
                  </tr>
                ))}</tbody>
              </table>
            </div>
          )}
        </section>
        <section className="inventory">
          <h2>Device Analytics</h2>
          {analyticsError ? <p role="alert">{analyticsError}</p> : !analytics ? (
            <p role="status">Loading analytics...</p>
          ) : analytics.total_devices === 0 ? <p>No devices to analyze.</p> : (
            <div className="bars">
              {(['router', 'switch', 'server'] satisfies DeviceType[]).map((kind) => {
                const onlineCount = analytics.by_type_status.find((item) => item.device_type === kind && item.status === 'online')?.count ?? 0
                const offlineCount = analytics.by_type_status.find((item) => item.device_type === kind && item.status === 'offline')?.count ?? 0
                const total = onlineCount + offlineCount
                return <div key={kind}>
                  <p>{kind}: {onlineCount} online, {offlineCount} offline</p>
                  <div className="bar" aria-label={`${kind}: ${onlineCount} online, ${offlineCount} offline`}>
                    <span className="bar-online" style={{ width: `${total ? onlineCount / total * 100 : 0}%` }} />
                    <span className="bar-offline" style={{ width: `${total ? offlineCount / total * 100 : 0}%` }} />
                  </div>
                </div>
              })}
            </div>
          )}
        </section>
        <section className="inventory">
          <h2>Alert Analytics</h2>
          {analyticsError ? <p role="alert">{analyticsError}</p> : !analytics ? <p role="status">Loading alerts...</p> : <>
            <p>Total alerts: <strong>{analytics.total_alerts}</strong> · Repeated-alert devices: <strong>{analytics.repeated_alert_devices.length}</strong></p>
            <h3>Repeated alerts</h3>
            {analytics.repeated_alert_devices.length === 0 ? <p>No repeated alerts.</p> : <div className="table-scroll"><table>
              <thead><tr><th scope="col">Device ID</th><th scope="col">Name</th><th scope="col">Alerts</th></tr></thead>
              <tbody>{analytics.repeated_alert_devices.map((item) => <tr key={item.device_id}><td>{item.device_id}</td><td>{item.name}</td><td>{item.alert_count}</td></tr>)}</tbody>
            </table></div>}
            <h3>Latest alerts by device</h3>
            {analytics.latest_alerts.length === 0 ? <p>No alerts yet.</p> : <ul className="alert-list">{analytics.latest_alerts.map((alert) => (
              <li key={alert.id}><strong>{alert.name ?? alert.device_id}</strong><p>{alert.message}</p><time dateTime={alert.timestamp}>{new Date(alert.timestamp).toLocaleString()}</time></li>
            ))}</ul>}
          </>}
        </section>
      </main>
    </>
  )
}

export default App
