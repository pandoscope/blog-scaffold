import { afterEach, test } from 'node:test';
import assert from 'node:assert/strict';
import { execFileSync } from 'node:child_process';
import { existsSync, mkdirSync, mkdtempSync, readFileSync, rmSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import path from 'node:path';
import { fetchDocsSources } from '../scripts/fetch-docs-sources';

let root: string | null = null;

afterEach(() => {
  if (root) {
    rmSync(root, { recursive: true, force: true });
    root = null;
  }
});

function write(file: string, text: string): void {
  mkdirSync(path.dirname(file), { recursive: true });
  writeFileSync(file, text);
}

function git(cwd: string, ...args: string[]): void {
  execFileSync('git', args, { cwd, stdio: 'pipe' });
}

/** A repository on branch main with docs/README.md and src/main.go; returns its file:// URL. */
function sourceRepository(): string {
  const repo = path.join(root!, 'source');
  write(path.join(repo, 'docs', 'README.md'), '# Docs\n');
  write(path.join(repo, 'docs', 'guide', 'install.md'), '# Install\n');
  write(path.join(repo, 'src', 'main.go'), 'package main\n');
  git(repo, 'init', '-q', '-b', 'main');
  git(repo, 'add', '.');
  git(repo, '-c', 'user.name=Test', '-c', 'user.email=test@example.org', 'commit', '-q', '-m', 'docs');
  return `file://${repo}`;
}

/** A site whose params.yaml holds `docs`; returns its root. */
function site(docs: string): string {
  root = root ?? mkdtempSync(path.join(tmpdir(), 'fetch-docs-'));
  const dir = path.join(root, 'site');
  write(path.join(dir, 'config', '_default', 'params.yaml'), `hugoblox:\n  schema: "2.0"\ndocs:\n${docs}`);
  return dir;
}

function demo(url: string, extra = ''): string {
  return `  enable: true\n  sources:\n    - name: demo\n      title: Demo\n      repo_url: ${url}\n      branch: main\n      dir: docs\n${extra}`;
}

test('clones the docs folder of a source into docs-sources/<name>', () => {
  root = mkdtempSync(path.join(tmpdir(), 'fetch-docs-'));
  const dir = site(demo(sourceRepository()));
  const outcomes = fetchDocsSources(dir, {});
  assert.deepEqual(outcomes, [{ name: 'demo', folder: path.join(dir, 'docs-sources', 'demo'), action: 'cloned' }]);
  assert.equal(readFileSync(path.join(dir, 'docs-sources', 'demo', 'docs', 'guide', 'install.md'), 'utf8'), '# Install\n');
});

test('checks out the docs folder only', () => {
  root = mkdtempSync(path.join(tmpdir(), 'fetch-docs-'));
  const dir = site(demo(sourceRepository()));
  fetchDocsSources(dir, {});
  assert.equal(existsSync(path.join(dir, 'docs-sources', 'demo', 'src', 'main.go')), false);
});

test('keeps a folder that is there already', () => {
  root = mkdtempSync(path.join(tmpdir(), 'fetch-docs-'));
  const dir = site(demo(sourceRepository()));
  write(path.join(dir, 'docs-sources', 'demo', 'docs', 'README.md'), '# A local clone\n');
  const outcomes = fetchDocsSources(dir, {});
  assert.equal(outcomes[0].action, 'kept');
  assert.equal(readFileSync(path.join(dir, 'docs-sources', 'demo', 'docs', 'README.md'), 'utf8'), '# A local clone\n');
});

test('fetches nothing while the docs section is off', () => {
  const dir = site('  enable: false\n  sources:\n    - name: demo\n');
  assert.deepEqual(fetchDocsSources(dir, {}), []);
  assert.equal(existsSync(path.join(dir, 'docs-sources')), false);
});

test('fetches nothing for a site without sources', () => {
  const dir = site('  enable: true\n');
  assert.deepEqual(fetchDocsSources(dir, {}), []);
});

test('reads the docs switch from HUGO_PARAMS_DOCS_ENABLE, as Hugo does', () => {
  root = mkdtempSync(path.join(tmpdir(), 'fetch-docs-'));
  const dir = site(demo(sourceRepository()).replace('enable: true', 'enable: false'));
  assert.equal(fetchDocsSources(dir, { HUGO_PARAMS_DOCS_ENABLE: 'true' })[0].action, 'cloned');
  assert.deepEqual(fetchDocsSources(site(demo('file:///nowhere')), { HUGO_PARAMS_DOCS_ENABLE: 'false' }), []);
});

test('fails naming the source and the key when an entry lacks one', () => {
  const dir = site('  enable: true\n  sources:\n    - name: demo\n      title: Demo\n      branch: main\n      dir: docs\n');
  assert.throws(() => fetchDocsSources(dir, {}), /"demo".*repo_url/);
});

test('fails when a name is no URL segment', () => {
  const dir = site(demo('file:///nowhere').replace('name: demo', 'name: ../escape'));
  assert.throws(() => fetchDocsSources(dir, {}), /"\.\.\/escape".*name/);
  assert.equal(existsSync(path.join(root!, 'escape')), false);
});

test('fails with git output when the clone fails, and leaves no folder', () => {
  root = mkdtempSync(path.join(tmpdir(), 'fetch-docs-'));
  const url = sourceRepository();
  const dir = site(demo(url).replace('branch: main', 'branch: missing'));
  assert.throws(() => fetchDocsSources(dir, {}), (error: Error) => {
    assert.match(error.message, /"demo"/);
    assert.match(error.message, /missing/);
    return true;
  });
  assert.equal(existsSync(path.join(dir, 'docs-sources', 'demo')), false);
});

test('fails when the branch has no such docs folder, and leaves no folder', () => {
  root = mkdtempSync(path.join(tmpdir(), 'fetch-docs-'));
  const dir = site(demo(sourceRepository()).replace('dir: docs', 'dir: documentation'));
  assert.throws(() => fetchDocsSources(dir, {}), /"demo".*documentation/);
  assert.equal(existsSync(path.join(dir, 'docs-sources', 'demo')), false);
});
