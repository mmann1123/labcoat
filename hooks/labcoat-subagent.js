#!/usr/bin/env node
// labcoat SubagentStart hook. SessionStart context never reaches subagents, so give each one the study's
// question and paths, but never findings or hypotheses. The reviewer and briefer agents get nothing: they
// must judge the artifacts without our conclusions. LABCOAT_SUBAGENT_MATCH (regex) limits which agents get it.
const { findRoot, readStdin, lc, level, emit } = require('./lib');

const input = readStdin();
const type = String(input.agent_type || input.subagent_type || '');
if (/labcoat-(reviewer|briefer)/i.test(type)) process.exit(0);
let match = null;
try {
  if (process.env.LABCOAT_SUBAGENT_MATCH) match = new RegExp(process.env.LABCOAT_SUBAGENT_MATCH, 'i');
} catch (e) { match = null; }
if (match && !match.test(type)) process.exit(0);
const root = findRoot(input.cwd);
if (!root || level(root) === 'off') process.exit(0);
const r = lc(root, ['status', '--subagent']);
if (r.code === 0 && r.out.trim()) {
  emit('SubagentStart', 'labcoat rules apply: no number or citation from memory; preprocessing fitted on training ' +
    'data only; report what you did not check.\n' + r.out.trim().slice(0, 1000));
}
process.exit(0);
