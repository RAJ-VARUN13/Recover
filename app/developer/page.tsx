'use client';

import React, { useEffect, useState } from 'react';
import { Terminal, ShieldCheck, Send, RefreshCw } from 'lucide-react';
import { GlassCard } from '@/components/ui/GlassCard';

export default function DeveloperConsolePage() {
  const [events, setEvents] = useState<any[]>([]);
  const [auditCheck, setAuditCheck] = useState<any>(null);
  const [orderId, setOrderId] = useState('ord_dev_101');
  const [customerId, setCustomerId] = useState('cust_dev_101');
  const [amountPaise, setAmountPaise] = useState(149900);
  const [errorReason, setErrorReason] = useState('insufficient_funds');
  const [processResult, setProcessResult] = useState<any>(null);

  const loadConsoleData = async () => {
    try {
      const [evRes, audRes] = await Promise.all([
        fetch('/api/v1/webhooks/events'),
        fetch('/api/v1/audit/verify'),
      ]);
      if (evRes.ok) {
        const d = await evRes.json();
        setEvents(d.items || []);
      }
      if (audRes.ok) {
        setAuditCheck(await audRes.json());
      }
    } catch {
      // Backend offline handled gracefully
    }
  };

  useEffect(() => {
    loadConsoleData();
  }, []);

  const handleProcessEvent = async (e: React.FormEvent) => {
    e.preventDefault();
    const res = await fetch('/api/v1/recovery/process', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        order_id: orderId,
        customer_id: customerId,
        amount_paise: Number(amountPaise),
        error_reason: errorReason,
        method: 'card',
        rail: 'HDFC',
      }),
    });
    if (res.ok) {
      setProcessResult(await res.json());
      loadConsoleData();
    }
  };

  return (
    <div className="space-y-6 pb-12">
      <div className="flex items-start justify-between border-b border-border-subtle pb-4">
        <div>
          <h1 className="text-xl font-semibold tracking-tight text-text-primary flex items-center gap-2">
            <Terminal className="w-5 h-5 text-brand-default" />
            <span>Developer Console</span>
          </h1>
          <p className="text-xs font-mono text-text-tertiary mt-1">
            Webhook event log, recovery pipeline tester, and ledger verification
          </p>
        </div>
        <button
          onClick={loadConsoleData}
          className="px-3 py-1.5 rounded-md text-xs font-mono surface-panel border border-border-subtle hover:bg-canvas text-text-secondary flex items-center gap-1.5"
        >
          <RefreshCw className="w-3.5 h-3.5" />
          <span>Refresh</span>
        </button>
      </div>

      {auditCheck && (
        <GlassCard padding="md" className="flex items-center justify-between font-mono text-xs">
          <div className="flex items-center gap-2">
            <ShieldCheck className="w-4 h-4 text-positive-default" />
            <span className="font-semibold text-text-primary">
              DB Audit Chain: {auditCheck.valid ? 'VALID' : 'BROKEN'}
            </span>
            <span className="text-text-tertiary">({auditCheck.total_records} records)</span>
          </div>
          <span className="text-text-secondary">{auditCheck.message}</span>
        </GlassCard>
      )}

      <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
        <form onSubmit={handleProcessEvent} className="lg:col-span-5 p-5 rounded-md surface-panel space-y-3 text-xs font-mono">
          <div className="font-semibold text-text-primary border-b border-border-subtle pb-2">
            Trigger Recovery Pipeline (/api/v1/recovery/process)
          </div>
          <div>
            <label className="text-text-secondary block mb-1">Order ID</label>
            <input
              value={orderId}
              onChange={(e) => setOrderId(e.target.value)}
              className="w-full bg-canvas border border-border-subtle rounded px-3 py-1.5 text-text-primary"
            />
          </div>
          <div>
            <label className="text-text-secondary block mb-1">Customer ID</label>
            <input
              value={customerId}
              onChange={(e) => setCustomerId(e.target.value)}
              className="w-full bg-canvas border border-border-subtle rounded px-3 py-1.5 text-text-primary"
            />
          </div>
          <div>
            <label className="text-text-secondary block mb-1">Amount (paise)</label>
            <input
              type="number"
              value={amountPaise}
              onChange={(e) => setAmountPaise(Number(e.target.value))}
              className="w-full bg-canvas border border-border-subtle rounded px-3 py-1.5 text-text-primary"
            />
          </div>
          <div>
            <label className="text-text-secondary block mb-1">Error Reason</label>
            <select
              value={errorReason}
              onChange={(e) => setErrorReason(e.target.value)}
              className="w-full bg-canvas border border-border-subtle rounded px-3 py-1.5 text-text-primary"
            >
              <option value="insufficient_funds">insufficient_funds</option>
              <option value="card_expired">card_expired</option>
              <option value="gateway_technical_error">gateway_technical_error</option>
              <option value="bank_technical_error">bank_technical_error</option>
              <option value="payment_failed">payment_failed</option>
            </select>
          </div>
          <button
            type="submit"
            className="w-full py-2 rounded bg-brand-default text-white font-semibold flex items-center justify-center gap-1.5"
          >
            <Send className="w-3.5 h-3.5" />
            <span>Process Failure Event</span>
          </button>

          {processResult && (
            <pre className="p-2.5 rounded bg-canvas border border-border-subtle text-[10px] overflow-x-auto text-text-secondary">
              {JSON.stringify(processResult, null, 2)}
            </pre>
          )}
        </form>

        <div className="lg:col-span-7 p-5 rounded-md surface-panel space-y-3">
          <div className="text-xs font-mono font-semibold text-text-primary border-b border-border-subtle pb-2">
            Recent Payment &amp; Webhook Events ({events.length})
          </div>
          <div className="divide-y divide-border-subtle font-mono text-xs">
            {events.length === 0 ? (
              <div className="py-6 text-center text-text-tertiary">No events recorded in database yet.</div>
            ) : (
              events.map((ev) => (
                <div key={ev.event_id} className="py-2.5 flex items-center justify-between gap-3">
                  <div>
                    <div className="text-text-primary font-semibold">{ev.event_type}</div>
                    <div className="text-[10px] text-text-tertiary">
                      key: {ev.idempotency_key} · source: {ev.source}
                    </div>
                  </div>
                  <span className="px-2 py-0.5 rounded-xs text-[10px] bg-positive-subtle text-positive-emphasis">
                    {ev.processing_status}
                  </span>
                </div>
              ))
            )}
          </div>
        </div>
      </div>
    </div>
  );
}

