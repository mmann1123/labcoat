#!/usr/bin/env node
// labcoat PostToolUse hook on Edit|Write|MultiEdit.
// Manuscript file: fast numbers + cites check on that file; errors go back to Claude (blocking at level strict).
// labcoat/findings.md or labcoat/state.json: state check (stage jumps, confirmed findings without an audit).
const fs = require('fs');
const path = require('path');
const { findRoot, readStdin, lc, level, emit } = require('./lib');

const input = readStdin();
const file = (input.tool_input && (input.tool_input.file_path || input.tool_input.path)) || '';
if (!file) process.exit(0);
const root = findRoot(path.dirname(path.resolve(file)));
if (!root) process.exit(0);
const lvl = level(root);
if (lvl === 'off' || lvl === 'lite') process.exit(0);

let cfg = {};
try { cfg = JSON.parse(fs.readFileSync(path.join(root, 'labcoat', 'config.json'), 'utf8')); } catch (e) { /* defaults */ }
const abs = path.resolve(file);
const manuscript = (cfg.manuscript || []).map((m) => path.resolve(root, m));
const rel = path.relative(root, abs);

let r = null;
let what = '';
if (manuscript.includes(abs)) {
  const a = lc(root, ['check', 'numbers', '--fast', '--file', abs], 20000);
  const b = lc(root, ['check', 'cites', '--fast', '--file', abs], 20000);
  r = { code: Math.max(a.code, b.code), out: a.out + b.out };
  what = `labcoat checks on ${rel}`;
} else if (rel === path.join('labcoat', 'findings.md') || rel === path.join('labcoat', 'state.json')) {
  r = lc(root, ['check', 'state']);
  what = 'labcoat state check';
}
if (!r) process.exit(0);
const hits = r.out.split('\n').filter((l) => /^(ERROR|WARNING) /.test(l));
if (!hits.length) process.exit(0);
const msg = `${what}:\n${hits.slice(0, 15).join('\n')}${hits.length > 15 ? `\n... ${hits.length - 15} more` : ''}`;
if (lvl === 'strict' && hits.some((l) => l.startsWith('ERROR'))) {
  try { process.stdout.write(JSON.stringify({ decision: 'block', reason: msg })); } catch (e) { /* silent */ }
} else {
  emit('PostToolUse', msg);
}
process.exit(0);
