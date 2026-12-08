import { NextRequest, NextResponse } from 'next/server';
import { execFile } from 'child_process';
import util from 'util';
import path from 'path';
import fs from 'fs';
import { resolvePythonExecutable } from '@/lib/python-runner';

const execFileAsync = util.promisify(execFile);

export async function POST(request: NextRequest) {
  try {
    const body = await request.json().catch(() => ({}));
    const rawSeed = Number(body.seed ?? 42);
    const seed = Number.isInteger(rawSeed) && rawSeed >= 0 && rawSeed <= 1_000_000 ? rawSeed : 42;
    const mode = body.mode === 'run' ? 'run' : 'benchmark';

    const cwd = process.cwd();
    const pythonPath = resolvePythonExecutable(cwd);
    const args = ['main.py', mode, String(seed)];
    const command = `${pythonPath} ${args.join(' ')}`;

    console.log(`[RunBatch] Executing: ${command} in ${cwd}`);
    const { stdout, stderr } = await execFileAsync(pythonPath, args, { cwd, timeout: 60000 });

    // Read updated summary and benchmark results
    const summaryPath = path.join(cwd, 'output', 'recovery_summary.json');
    const benchmarkPath = path.join(cwd, 'output', 'benchmark_results.json');

    let summary = null;
    let benchmark = null;

    if (fs.existsSync(summaryPath)) {
      summary = JSON.parse(fs.readFileSync(summaryPath, 'utf8'));
    }
    if (fs.existsSync(benchmarkPath)) {
      benchmark = JSON.parse(fs.readFileSync(benchmarkPath, 'utf8'));
    }

    return NextResponse.json({
      success: true,
      command,
      stdout: stdout.trim(),
      stderr: stderr.trim(),
      summary,
      benchmark,
      timestamp: new Date().toISOString(),
    });
  } catch (error: any) {
    console.error('Error executing batch run:', error);
    return NextResponse.json(
      {
        success: false,
        error: error.message,
        stdout: error.stdout || '',
        stderr: error.stderr || '',
      },
      { status: 500 }
    );
  }
}
