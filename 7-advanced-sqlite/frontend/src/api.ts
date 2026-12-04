export type DeviceType = 'router' | 'switch' | 'server'
export type DeviceStatus = 'online' | 'offline'
export type Device = {
  device_id: string
  name: string
  device_type: DeviceType
  ip_address: string
  status: DeviceStatus
}

export type Analytics = {
  total_devices: number
  online_devices: number
  offline_devices: number
  by_type_status: { device_type: DeviceType; status: DeviceStatus; count: number }[]
  total_alerts: number
  alert_counts: { device_id: string; name: string; alert_count: number }[]
  repeated_alert_devices: { device_id: string; name: string; alert_count: number }[]
  latest_alerts: { id: number; device_id: string; name: string | null; message: string; timestamp: string }[]
}

export async function getAnalytics(signal: AbortSignal): Promise<Analytics> {
  const response = await fetch('/analytics/devices', { signal })
  if (!response.ok) throw new Error(`Could not load analytics (HTTP ${response.status}).`)
  return response.json() as Promise<Analytics>
}

export async function listDevices(params: URLSearchParams, signal: AbortSignal): Promise<Device[]> {
  const query = params.toString()
  const response = await fetch(`/devices${query ? `?${query}` : ''}`, { signal })
  if (!response.ok) throw new Error(`Could not load devices (HTTP ${response.status}).`)
  return response.json() as Promise<Device[]>
}

export async function registerDevice(device: Device): Promise<void> {
  const response = await fetch('/devices', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(device),
  })
  if (response.status === 409) throw new Error('This device ID already exists.')
  if (response.status === 422) throw new Error('Please check the device details and IPv4 address.')
  if (!response.ok) throw new Error(`Could not add device (HTTP ${response.status}).`)
}
