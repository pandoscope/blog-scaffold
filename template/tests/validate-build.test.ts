import { afterEach, test } from 'node:test';
import assert from 'node:assert/strict';
import { mkdirSync, mkdtempSync, rmSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import path from 'node:path';
import type { PurlEntry } from '../assets/js/purl/resolve';
import { findBuildErrors } from '../scripts/validate-build';
import { entry } from './fixtures';

const ORIGIN = 'https://example.org';
const post = entry('posts', 'example-post', '72fzmb82r');
const project = entry('projects', 'example-project', '72fx4cdww');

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

function idPage(target: string): string {
  return `<!doctype html><html><head><meta http-equiv="refresh" content="0; url=${ORIGIN}${target}"></head></html>`;
}

function parentOf(e: PurlEntry): string {
  return e.path.slice(0, e.path.slice(0, -1).lastIndexOf('/') + 1);
}

/** The content file of an entry, its key order as generate-ids leaves it in the example content: slug before id. */
function contentFile(e: PurlEntry, extra = ''): string {
  return `---\ntitle: T\n${extra}params:\n  purl:\n    slug: ${e.originalSlug}\n    id: ${e.id}\nslug: ${e.slug}\n---\n`;
}

/**
 * Write a sound build and its content: purls.json, each canonical page, each ID page,
 * the 404 page with the map, and _redirects.
 */
function soundBuild(entries: PurlEntry[], basePath = '/'): { publicDir: string; contentDir: string } {
  root = mkdtempSync(path.join(tmpdir(), 'validate-build-'));
  const publicDir = path.join(root, 'public');
  const contentDir = path.join(root, 'content');
  const map = { basePath, entries };
  write(path.join(publicDir, 'purls.json'), JSON.stringify(map));
  const rules: string[] = [];
  for (const e of entries) {
    const inPublic = (urlPath: string) => path.join(publicDir, urlPath.slice(basePath.length), 'index.html');
    write(inPublic(e.path), '<!doctype html><title>page</title>');
    write(inPublic(`${parentOf(e)}${e.id}/`), idPage(e.path));
    write(path.join(contentDir, e.section, e.originalSlug, 'index.md'), contentFile(e));
    rules.push(`${parentOf(e)}${e.id}/ ${e.path} 301!`, `${parentOf(e)}* /.netlify/functions/purl-resolver 200`);
  }
  write(path.join(publicDir, '_redirects'), `${rules.join('\n')}\n`);
  write(path.join(publicDir, '404.html'), `<html><head><script type="application/json" id="purl-map">${JSON.stringify(map)}</script></head></html>`);
  return { publicDir, contentDir };
}

test('a sound build has no errors', async () => {
  const { publicDir, contentDir } = soundBuild([post, project]);
  assert.deepEqual(await findBuildErrors(publicDir, contentDir), []);
});

test('a sound build under a base path with a language prefix has no errors', async () => {
  const prefixed = entry('posts', 'example-post', '72fzmb82r', '/blog/en/');
  const { publicDir, contentDir } = soundBuild([prefixed], '/blog/');
  assert.deepEqual(await findBuildErrors(publicDir, contentDir), []);
});

test('a content file whose ID is missing from purls.json is an error, whatever the order of slug and id', async () => {
  const { publicDir, contentDir } = soundBuild([post]);
  write(path.join(contentDir, 'projects', 'example-project', '_index.md'), contentFile(project));
  const errors = await findBuildErrors(publicDir, contentDir);
  assert.equal(errors.length, 1, errors.join('\n'));
  assert.match(errors[0], /_index\.md.*72fx4cdww/);
});

test('a draft or future content file may be missing from purls.json', async () => {
  const { publicDir, contentDir } = soundBuild([post]);
  write(path.join(contentDir, 'drafts', 'a', 'index.md'), contentFile(project, 'draft: true\n'));
  write(path.join(contentDir, 'future', 'b', 'index.md'), contentFile(entry('posts', 'b', '9zzzzzzzz'), 'date: 2999-01-01\n'));
  assert.deepEqual(await findBuildErrors(publicDir, contentDir), []);
});

test('an entry without its canonical page is an error', async () => {
  const { publicDir, contentDir } = soundBuild([post]);
  rmSync(path.join(publicDir, 'posts', post.slug), { recursive: true });
  assert.match((await findBuildErrors(publicDir, contentDir)).join('\n'), /72fzmb82r.*canonical/);
});

test('an entry without its ID page, or with one that redirects elsewhere, is an error', async () => {
  const { publicDir, contentDir } = soundBuild([post]);
  const page = path.join(publicDir, 'posts', post.id, 'index.html');
  write(page, idPage('/posts/elsewhere/'));
  assert.match((await findBuildErrors(publicDir, contentDir)).join('\n'), /posts\/72fzmb82r\/.*elsewhere/);
  rmSync(page);
  assert.match((await findBuildErrors(publicDir, contentDir)).join('\n'), /posts\/72fzmb82r\/.*no redirect page/);
});

test('an entry whose slug is not <originalSlug>--<id> is an error', async () => {
  const { publicDir, contentDir } = soundBuild([{ ...post, slug: 'example-post-72fzmb82r' }]);
  assert.match((await findBuildErrors(publicDir, contentDir)).join('\n'), /slug=example-post-72fzmb82r/);
});

test('two entries with one ID under one parent path are an error', async () => {
  const { publicDir, contentDir } = soundBuild([post, entry('posts', 'copy', post.id)]);
  assert.match((await findBuildErrors(publicDir, contentDir)).join('\n'), /72fzmb82r/);
});

test('a 404 page without the map is an error', async () => {
  const { publicDir, contentDir } = soundBuild([post]);
  write(path.join(publicDir, '404.html'), '<html></html>');
  assert.match((await findBuildErrors(publicDir, contentDir)).join('\n'), /404\.html.*purl-map/);
});

test('_redirects without the 301 of an ID or the rewrite of a parent path is an error', async () => {
  const { publicDir, contentDir } = soundBuild([post]);
  write(path.join(publicDir, '_redirects'), '');
  const errors = (await findBuildErrors(publicDir, contentDir)).join('\n');
  assert.match(errors, /_redirects.*\/posts\/72fzmb82r\/ \/posts\/example-post--72fzmb82r\/ 301!/);
  assert.match(errors, /_redirects.*\/posts\/\* \/\.netlify\/functions\/purl-resolver 200/);
});

test('purls.json without an entries list is an error', async () => {
  const { publicDir, contentDir } = soundBuild([post]);
  write(path.join(publicDir, 'purls.json'), '[]');
  assert.match((await findBuildErrors(publicDir, contentDir)).join('\n'), /purls\.json.*entries/);
});

test('a build without purls.json fails', async () => {
  const { publicDir, contentDir } = soundBuild([post]);
  rmSync(path.join(publicDir, 'purls.json'));
  await assert.rejects(findBuildErrors(publicDir, contentDir), /purls\.json/);
});
