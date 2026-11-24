#!/usr/bin/env node
// labcoat SessionStart hook (startup, resume, clear, compact): re-inject the study's state so it survives compaction.
// No labcoat/state.json above the project dir, or level off: inject nothing.
const { findRoot, readStdin, lc, level, emit } = require('./lib');

const input = readStdin();
const root = findRoot(input.cwd);
if (!root || level(root) === 'off') process.exit(0);
const r = lc(root, ['status', '--hook']);
if (r.code === 0 && r.out.trim()) emit('SessionStart', r.out.trim().slice(0, 1500));
process.exit(0);
