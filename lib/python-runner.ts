import fs from 'fs';
import path from 'path';

/**
 * Resolve the Python executable cross-platform (Windows .venv, POSIX .venv, or PATH).
 */
export function resolvePythonExecutable(cwd: string = process.cwd()): string {
  const envBin = process.env.RECOVERFLOW_PYTHON_BIN;
  if (envBin && fs.existsSync(envBin)) {
    return envBin;
  }

  const candidates =
    process.platform === 'win32'
      ? [
          path.join(cwd, '.venv', 'Scripts', 'python.exe'),
          path.join(cwd, 'venv', 'Scripts', 'python.exe'),
        ]
      : [
          path.join(cwd, '.venv', 'bin', 'python3'),
          path.join(cwd, '.venv', 'bin', 'python'),
          path.join(cwd, 'venv', 'bin', 'python3'),
        ];

  for (const candidate of candidates) {
    if (fs.existsSync(candidate)) {
      return candidate;
    }
  }

  return process.platform === 'win32' ? 'python' : 'python3';
}

