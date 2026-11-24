// Shared helpers for labcoat hooks. Every hook fails silently: a broken hook must never block the session.
const fs = require('fs');
const path = require('path');
const { execFileSync } = require('child_process');

const CLI = path.join(__dirname, '..', 'scripts', 'labcoat_cli.py');

function findRoot(start) {
  let d = path.resolve(start || process.env.CLAUDE_PROJECT_DIR || process.cwd());
  for (;;) {
    if (fs.existsSync(path.join(d, 'labcoat', 'state.json'))) return d;
    const parent = path.dirname(d);
    if (parent === d) return null;
    d = parent;
  }
}

function readStdin() {
  try {
    return JSON.parse(fs.readFileSync(0, 'utf8') || '{}');
  } catch (e) {
    return {};
  }
}

function python() {
  return process.env.LABCOAT_PYTHON || (process.platform === 'win32' ? 'python' : 'python3');
}

// Run the CLI in the study root; returns {code, out}. Never throws.
function lc(root, args, timeout) {
  try {
    const out = execFileSync(python(), [CLI, ...args], {
      cwd: root, encoding: 'utf8', timeout: timeout || 8000, maxBuffer: 1 << 20,
      stdio: ['ignore', 'pipe', 'pipe'], env: { ...process.env, CLAUDE_PROJECT_DIR: root },
    });
    return { code: 0, out };
  } catch (e) {
    return { code: typeof e.status === 'number' ? e.status : -1, out: (e.stdout || '') + '' };
  }
}

function level(root) {
  try {
    return JSON.parse(fs.readFileSync(path.join(root, 'labcoat', 'state.json'), 'utf8')).level || 'full';
  } catch (e) {
    return 'full';
  }
}

function emit(event, context) {
  try {
    process.stdout.write(JSON.stringify({ hookSpecificOutput: { hookEventName: event, additionalContext: context } }));
  } catch (e) { /* silent */ }
}

module.exports = { findRoot, readStdin, lc, level, emit, CLI };
