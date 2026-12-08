'use client';

import React, { useEffect, useState } from 'react';
import { clsx } from 'clsx';
import { FileSpreadsheet, Upload, Download, CheckCircle2, AlertTriangle, RefreshCw } from 'lucide-react';
import { GlassCard } from '@/components/ui/GlassCard';
import { MonospaceAmount } from '@/components/ui/MonospaceAmount';

interface ReconciliationBatch {
  batch_id: string;
  name: string;
  status: string;
  total_records: number;
  matched_count: number;
  unmatched_count: number;
  duplicate_count: number;
  discrepancy_count: number;
  pending_settlement_count: number;
  created_at: string;
}

interface ReconciliationRecord {
  id: number;
  source_type: string;
  external_ref: string;
  payment_id?: string;
  order_id?: string;
  amount_paise: number;
  record_status: string;
  match_category: string;
  matched_ref?: string;
  discrepancy_paise: number;
  explanation: string;
}

const SAMPLE_CSV = `source_type,external_ref,payment_id,order_id,amount_paise,record_status
internal,int_901,pay_901,ord_901,125000,settled
gateway,gw_901,pay_901,ord_901,125000,settled
settlement,stl_901,pay_901,ord_901,125000,settled
internal,int_902,pay_902,ord_902,84000,settled
settlement,stl_902,pay_902,ord_902,81500,settled
internal,int_903,pay_903,ord_903,45000,settled
internal,int_903b,pay_903,ord_903,45000,settled
bank_credit,utr_999,pay_999,ord_999,52000,settled`;

export default function ReconciliationPage() {
  const [batches, setBatches] = useState<ReconciliationBatch[]>([]);
  const [selectedBatch, setSelectedBatch] = useState<(ReconciliationBatch & { records: ReconciliationRecord[] }) | null>(null);
  const [batchName, setBatchName] = useState('Daily Settlement Recon');
  const [csvContent, setCsvContent] = useState(SAMPLE_CSV);
  const [tolerancePaise, setTolerancePaise] = useState(0);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const loadBatches = async () => {
    try {
      const res = await fetch('/api/v1/reconciliation/batches');
      if (!res.ok) return;
      const data = await res.json();
      setBatches(data);
      if (data.length > 0 && !selectedBatch) {
        loadBatchDetail(data[0].batch_id);
      }
    } catch {
      // Backend offline handled gracefully
    }
  };

  const loadBatchDetail = async (batchId: string) => {
    const res = await fetch(`/api/v1/reconciliation/batches/${batchId}`);
    if (res.ok) {
      setSelectedBatch(await res.json());
    }
  };

  useEffect(() => {
    loadBatches();
  }, []);

  const handleFileUpload = (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (!file) return;
    const reader = new FileReader();
    reader.onload = () => {
      if (typeof reader.result === 'string') {
        setCsvContent(reader.result);
      }
    };
    reader.readAsText(file);
  };

  const handleRunBatch = async (e: React.FormEvent) => {
    e.preventDefault();
    setSubmitting(true);
    setError(null);
    try {
      const res = await fetch('/api/v1/reconciliation/batches', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          name: batchName,
          csv_content: csvContent,
          amount_tolerance_paise: Number(tolerancePaise) || 0,
        }),
      });
      const data = await res.json();
      if (!res.ok) {
        throw new Error(data?.error?.message || 'Reconciliation failed');
      }
      setSelectedBatch(data);
      await loadBatches();
    } catch (err: any) {
      setError(err.message);
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="space-y-6 pb-12">
      <div className="flex items-start justify-between border-b border-border-subtle pb-4">
        <div>
          <h1 className="text-xl font-semibold tracking-tight text-text-primary flex items-center gap-2">
            <FileSpreadsheet className="w-5 h-5 text-brand-default" />
            <span>Transaction Reconciliation Center</span>
          </h1>
          <p className="text-xs font-mono text-text-tertiary mt-1">
            Compare internal, gateway, settlement, and bank-credit ledgers with deterministic exception matching
          </p>
        </div>
        <button
          onClick={loadBatches}
          className="px-3 py-1.5 rounded-md text-xs font-mono surface-panel border border-border-subtle hover:bg-canvas text-text-secondary flex items-center gap-1.5"
        >
          <RefreshCw className="w-3.5 h-3.5" />
          <span>Refresh</span>
        </button>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
        <form onSubmit={handleRunBatch} className="lg:col-span-5 p-5 rounded-md surface-panel space-y-4 text-xs font-mono">
          <div className="font-semibold text-text-primary border-b border-border-subtle pb-2">
            Ingest Reconciliation CSV
          </div>

          <div className="space-y-1">
            <label className="text-text-secondary block">Batch Name</label>
            <input
              type="text"
              value={batchName}
              onChange={(e) => setBatchName(e.target.value)}
              required
              className="w-full bg-canvas border border-border-subtle rounded-md px-3 py-2 text-text-primary"
            />
          </div>

          <div className="grid grid-cols-2 gap-3">
            <div className="space-y-1">
              <label className="text-text-secondary block">Amount Tolerance (paise)</label>
              <input
                type="number"
                min={0}
                value={tolerancePaise}
                onChange={(e) => setTolerancePaise(Number(e.target.value))}
                className="w-full bg-canvas border border-border-subtle rounded-md px-3 py-2 text-text-primary"
              />
            </div>
            <div className="space-y-1">
              <label className="text-text-secondary block">Upload CSV File</label>
              <label className="flex items-center justify-center gap-1.5 px-3 py-2 rounded-md border border-border-subtle bg-canvas hover:bg-canvas-raised cursor-pointer text-text-secondary">
                <Upload className="w-3.5 h-3.5" />
                <span>Choose .csv</span>
                <input type="file" accept=".csv,text/csv" onChange={handleFileUpload} className="hidden" />
              </label>
            </div>
          </div>

          <div className="space-y-1">
            <label className="text-text-secondary block">CSV Payload</label>
            <textarea
              rows={8}
              value={csvContent}
              onChange={(e) => setCsvContent(e.target.value)}
              className="w-full bg-canvas border border-border-subtle rounded-md p-2.5 text-[11px] text-text-primary font-mono"
            />
          </div>

          {error && (
            <div className="p-2.5 rounded bg-negative-subtle border border-negative-muted text-negative-emphasis flex items-center gap-2">
              <AlertTriangle className="w-4 h-4 shrink-0" />
              <span>{error}</span>
            </div>
          )}

          <button
            type="submit"
            disabled={submitting}
            className="w-full py-2 rounded-md bg-brand-default hover:bg-brand-emphasis text-white font-semibold transition-colors disabled:opacity-50"
          >
            {submitting ? 'Running Reconciliation...' : 'Run Reconciliation Batch'}
          </button>
        </form>

        <div className="lg:col-span-7 space-y-4">
          {selectedBatch ? (
            <>
              <div className="grid grid-cols-2 sm:grid-cols-5 gap-2">
                <GlassCard padding="sm">
                  <div className="text-[10px] text-text-tertiary font-mono">Total</div>
                  <div className="text-lg font-mono font-bold">{selectedBatch.total_records}</div>
                </GlassCard>
                <GlassCard padding="sm">
                  <div className="text-[10px] text-text-tertiary font-mono">Matched</div>
                  <div className="text-lg font-mono font-bold text-positive-default">{selectedBatch.matched_count}</div>
                </GlassCard>
                <GlassCard padding="sm">
                  <div className="text-[10px] text-text-tertiary font-mono">Discrepancies</div>
                  <div className="text-lg font-mono font-bold text-negative-default">{selectedBatch.discrepancy_count}</div>
                </GlassCard>
                <GlassCard padding="sm">
                  <div className="text-[10px] text-text-tertiary font-mono">Duplicates</div>
                  <div className="text-lg font-mono font-bold text-attention-default">{selectedBatch.duplicate_count}</div>
                </GlassCard>
                <GlassCard padding="sm">
                  <div className="text-[10px] text-text-tertiary font-mono">Unmatched</div>
                  <div className="text-lg font-mono font-bold text-text-primary">{selectedBatch.unmatched_count}</div>
                </GlassCard>
              </div>

              <div className="p-4 rounded-md surface-panel space-y-3">
                <div className="flex items-center justify-between border-b border-border-subtle pb-2">
                  <div className="text-xs font-mono">
                    <span className="font-semibold text-text-primary">{selectedBatch.name}</span>
                    <span className="text-text-tertiary ml-2">({selectedBatch.batch_id})</span>
                  </div>
                  <a
                    href={`/api/v1/reconciliation/batches/${selectedBatch.batch_id}/export`}
                    className="px-2.5 py-1 rounded text-[11px] font-mono bg-brand-subtle text-brand-emphasis border border-brand-muted flex items-center gap-1"
                  >
                    <Download className="w-3 h-3" />
                    <span>Export CSV</span>
                  </a>
                </div>

                <div className="overflow-x-auto">
                  <table className="w-full text-left font-mono text-[11px]">
                    <thead>
                      <tr className="border-b border-border-subtle text-text-tertiary">
                        <th className="py-2 px-2">Source</th>
                        <th className="py-2 px-2">Ref</th>
                        <th className="py-2 px-2 text-right">Amount</th>
                        <th className="py-2 px-2">Category</th>
                        <th className="py-2 px-2">Explanation</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-border-subtle">
                      {selectedBatch.records.map((rec) => (
                        <tr key={rec.id}>
                          <td className="py-2 px-2 text-text-secondary">{rec.source_type}</td>
                          <td className="py-2 px-2 text-text-primary font-semibold">{rec.external_ref}</td>
                          <td className="py-2 px-2 text-right">
                            <MonospaceAmount amountRupees={rec.amount_paise / 100} size="sm" />
                          </td>
                          <td className="py-2 px-2">
                            <span
                              className={clsx(
                                'px-1.5 py-0.5 rounded-xs text-[10px] font-semibold',
                                rec.match_category === 'exact_match' || rec.match_category === 'partial_match'
                                  ? 'bg-positive-subtle text-positive-emphasis'
                                  : 'bg-negative-subtle text-negative-emphasis'
                              )}
                            >
                              {rec.match_category}
                            </span>
                          </td>
                          <td className="py-2 px-2 text-text-secondary font-sans">{rec.explanation}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              </div>
            </>
          ) : (
            <GlassCard padding="lg" className="text-center text-xs font-mono text-text-tertiary">
              <CheckCircle2 className="w-6 h-6 mx-auto mb-2 text-brand-default" />
              Submit a CSV payload on the left to generate a reconciliation report.
            </GlassCard>
          )}

          {batches.length > 0 && (
            <div className="p-4 rounded-md surface-panel space-y-2">
              <div className="text-xs font-mono font-semibold text-text-secondary">Recent Batches</div>
              <div className="divide-y divide-border-subtle text-xs font-mono">
                {batches.map((b) => (
                  <button
                    key={b.batch_id}
                    onClick={() => loadBatchDetail(b.batch_id)}
                    className="w-full py-2 flex items-center justify-between text-left hover:bg-canvas px-2 rounded"
                  >
                    <span className="text-text-primary font-medium">{b.name}</span>
                    <span className="text-text-tertiary">
                      {b.matched_count}/{b.total_records} matched · {b.batch_id}
                    </span>
                  </button>
                ))}
              </div>
            </div>
          )}
        </div>
      </div>
    </div>
  );
}

