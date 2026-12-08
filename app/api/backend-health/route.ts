import { NextResponse } from 'next/server';
import { getApiBaseUrl } from '@/lib/api-client';

export const dynamic = 'force-dynamic';

export async function GET() {
  const baseUrl = getApiBaseUrl();
  try {
    const controller = new AbortController();
    const timer = setTimeout(() => controller.abort(), 3000);
    const res = await fetch(`${baseUrl}/health/ready`, {
      cache: 'no-store',
      signal: controller.signal,
    });
    clearTimeout(timer);

    const data = await res.json();
    return NextResponse.json(data, { status: res.status });
  } catch (error: any) {
    return NextResponse.json(
      {
        status: 'unreachable',
        service: 'RecoverFlow',
        version: '0.2.0',
        environment: 'unknown',
        database: { status: 'unknown', detail: error?.message || 'Backend unreachable' },
        redis: { status: 'unknown', detail: null },
        razorpay_testbed: { status: 'unknown', detail: null },
      },
      { status: 503 }
    );
  }
}

