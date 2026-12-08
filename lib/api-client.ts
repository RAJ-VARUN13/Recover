export interface BackendDependencyStatus {
  status: string;
  detail?: string | null;
}

export interface BackendReadiness {
  status: 'ready' | 'not_ready' | 'unreachable';
  service: string;
  version: string;
  environment: string;
  database: BackendDependencyStatus;
  redis: BackendDependencyStatus;
  razorpay_testbed: BackendDependencyStatus;
}

export interface BackendSystemInfo {
  product: string;
  tagline: string;
  version: string;
  environment: string;
  database_dialect: string;
  outbound_comms_enabled: boolean;
  data_mode: string;
  attribution: string;
}

export function getApiBaseUrl(): string {
  if (typeof window === 'undefined') {
    return (
      process.env.RECOVERFLOW_API_URL ||
      process.env.NEXT_PUBLIC_API_BASE_URL ||
      'http://127.0.0.1:8000'
    );
  }
  return process.env.NEXT_PUBLIC_API_BASE_URL || 'http://localhost:8000';
}

export async function fetchBackendReadiness(): Promise<BackendReadiness> {
  const res = await fetch('/api/backend-health', { cache: 'no-store' });
  return res.json();
}

