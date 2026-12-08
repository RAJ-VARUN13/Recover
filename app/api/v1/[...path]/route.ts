import { NextRequest, NextResponse } from 'next/server';
import { getApiBaseUrl } from '@/lib/api-client';

export const dynamic = 'force-dynamic';

async function proxyRequest(
  req: NextRequest,
  context: { params: Promise<{ path: string[] }> }
) {
  const { path } = await context.params;
  const search = req.nextUrl.search || '';
  const targetUrl = `${getApiBaseUrl()}/api/v1/${path.join('/')}${search}`;

  try {
    const headers: Record<string, string> = {};
    const contentType = req.headers.get('content-type');
    if (contentType) headers['content-type'] = contentType;
    const reqId = req.headers.get('x-request-id');
    if (reqId) headers['x-request-id'] = reqId;

    const init: RequestInit = {
      method: req.method,
      headers,
      cache: 'no-store',
    };
    if (req.method !== 'GET' && req.method !== 'HEAD') {
      init.body = await req.text();
    }

    const upstream = await fetch(targetUrl, init);
    const respType = upstream.headers.get('content-type') || 'application/json';
    const body = await upstream.text();

    const outHeaders: Record<string, string> = { 'content-type': respType };
    const disp = upstream.headers.get('content-disposition');
    if (disp) outHeaders['content-disposition'] = disp;

    return new NextResponse(body, { status: upstream.status, headers: outHeaders });
  } catch (err: any) {
    return NextResponse.json(
      { success: false, error: { code: 'BACKEND_UNREACHABLE', message: err?.message || 'FastAPI offline' } },
      { status: 503 }
    );
  }
}

export async function GET(req: NextRequest, ctx: { params: Promise<{ path: string[] }> }) {
  return proxyRequest(req, ctx);
}

export async function POST(req: NextRequest, ctx: { params: Promise<{ path: string[] }> }) {
  return proxyRequest(req, ctx);
}

