// node --test tests/hooks.test.js
const test = require('node:test');
const assert = require('node:assert');
const fs = require('fs');
const os = require('os');
const path = require('path');
const { execFileSync } = require('child_process');

const HOOKS = path.join(__dirname, '..', 'hooks');
const CLI = path.join(__dirname, '..', 'scripts', 'labcoat_cli.py');

function run(hook, input, cwd) {
  return execFileSync('node', [path.join(HOOKS, hook)], {
    input: typeof input === 'string' ? input : JSON.stringify(input), cwd, encoding: 'utf8',
    env: { ...process.env, CLAUDE_PROJECT_DIR: cwd },
  });
}

function study() {
  const d = fs.mkdtempSync(path.join(os.tmpdir(), 'lc-'));
  execFileSync('python3', [CLI, 'init', '--level', 'full'], { cwd: d });
  return d;
}

test('no study: activate injects nothing', () => {
  const d = fs.mkdtempSync(path.join(os.tmpdir(), 'lc-'));
  assert.strictEqual(run('labcoat-activate.js', { cwd: d }, d), '');
});

test('activate injects state under 1.5 KB', () => {
  const d = study();
  const out = JSON.parse(run('labcoat-activate.js', { cwd: d }, d));
  const ctx = out.hookSpecificOutput.additionalContext;
  assert.match(ctx, /stage 1/);
  assert.ok(ctx.length <= 1500);
});

test('level off: nothing injected', () => {
  const d = study();
  execFileSync('python3', [CLI, 'level', 'off'], { cwd: d });
  assert.strictEqual(run('labcoat-activate.js', { cwd: d }, d), '');
});

test('reviewer and briefer agents stay blind', () => {
  const d = study();
  assert.strictEqual(run('labcoat-subagent.js', { cwd: d, agent_type: 'labcoat:labcoat-reviewer' }, d), '');
  assert.strictEqual(run('labcoat-subagent.js', { cwd: d, agent_type: 'labcoat-briefer' }, d), '');
  const out = JSON.parse(run('labcoat-subagent.js', { cwd: d, agent_type: 'general-purpose' }, d));
  assert.doesNotMatch(out.hookSpecificOutput.additionalContext, /findings:/);
});

test('bad stdin fails silently', () => {
  const d = study();
  assert.strictEqual(run('labcoat-postedit.js', 'not json', d), '');
});

test('postedit flags a typed result in the manuscript', () => {
  const d = study();
  const tex = path.join(d, 'paper', 'article.tex');
  fs.mkdirSync(path.dirname(tex), { recursive: true });
  fs.writeFileSync(tex, 'The model reaches 0.73 macro-F1.\n');
  const out = JSON.parse(run('labcoat-postedit.js', { tool_input: { file_path: tex } }, d));
  assert.match(out.hookSpecificOutput.additionalContext, /N4/);
  execFileSync('python3', [CLI, 'level', 'strict'], { cwd: d });
  const strict = JSON.parse(run('labcoat-postedit.js', { tool_input: { file_path: tex } }, d));
  assert.strictEqual(strict.decision, 'block');
});
