export type DeviceType = 'router' | 'switch' | 'server'
export type DeviceStatus = 'online' | 'offline'
export type Device = {
  device_id: string
  name: string
  device_type: DeviceType
  ip_address: string
  status: DeviceStatus
}
export type User = { username: string; role: 'admin' | 'viewer'; is_active: boolean }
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

export class ApiError extends Error {
  readonly status: number
  constructor(status: number, message: string) {
    super(message)
    this.status = status
  }
}

async function request<T>(path: string, token: string | null, options: RequestInit = {}): Promise<T> {
  const headers = new Headers(options.headers)
  if (token) headers.set('Authorization', `Bearer ${token}`)
  const response = await fetch(path, { ...options, headers })
  if (!response.ok) {
    const message = response.status === 401 ? 'Authentication required.'
      : response.status === 403 ? 'You do not have permission for this action.'
        : response.status === 409 ? 'This device ID already exists.'
          : response.status === 422 ? 'Please check the provided details.'
            : `Request failed (HTTP ${response.status}).`
    throw new ApiError(response.status, message)
  }
  return response.json() as Promise<T>
}

export async function login(username: string, password: string): Promise<{ token: string; user: User }> {
  const result = await request<{ access_token: string }>('/auth/login', null, {
    method: 'POST', headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ username, password }),
  })
  const user = await request<User>('/auth/me', result.access_token)
  return { token: result.access_token, user }
}

export async function listDevices(token: string, params: URLSearchParams, signal: AbortSignal): Promise<Device[]> {
  const query = params.toString()
  return request<Device[]>(`/devices${query ? `?${query}` : ''}`, token, { signal })
}

export async function getAnalytics(token: string, signal: AbortSignal): Promise<Analytics> {
  return request<Analytics>('/analytics/devices', token, { signal })
}

export async function registerDevice(token: string, device: Device, signal: AbortSignal): Promise<Device> {
  return request<Device>('/devices', token, {
    method: 'POST', headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(device), signal,
  })
}

export async function updateDeviceStatus(token: string, device: Device, signal: AbortSignal): Promise<Device> {
  return request<Device>(`/devices/${encodeURIComponent(device.device_id)}/status`, token, {
    method: 'PATCH', headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ status: device.status === 'online' ? 'offline' : 'online' }), signal,
  })
}
