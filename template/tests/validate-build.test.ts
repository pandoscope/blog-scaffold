import { afterEach, test } from 'node:test';
import assert from 'node:assert/strict';
import { spawnSync } from 'node:child_process';
import { mkdirSync, mkdtempSync, rmSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import type { Move, PurlEntry } from '../assets/js/purl/resolve';
import { findBuildErrors, includedByHugo } from '../scripts/validate-build';
import { entry, MOVES, under } from './fixtures';

const SCRIPT = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..', 'scripts', 'validate-build.ts');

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
 * the 404 page with the map, and _redirects, with the rewrite of each old route of `moves`.
 */
function soundBuild(entries: PurlEntry[], basePath = '/', moves: Move[] = []): { publicDir: string; contentDir: string } {
  root = mkdtempSync(path.join(tmpdir(), 'validate-build-'));
  const publicDir = path.join(root, 'public');
  const contentDir = path.join(root, 'content');
  const map = { basePath, entries, moves };
  write(path.join(publicDir, 'purls.json'), JSON.stringify(map));
  const rules: string[] = [];
  for (const e of entries) {
    const inPublic = (urlPath: string) => path.join(publicDir, urlPath.slice(basePath.length), 'index.html');
    write(inPublic(e.path), '<!doctype html><title>page</title>');
    write(inPublic(`${parentOf(e)}${e.id}/`), idPage(e.path));
    write(path.join(contentDir, e.section, e.originalSlug, 'index.md'), contentFile(e));
    rules.push(`${parentOf(e)}${e.id}/ ${e.path} 301!`, `${parentOf(e)}* /.netlify/functions/purl-resolver 200`);
  }
  for (const move of moves) {
    rules.push(`${move.from}* /.netlify/functions/purl-resolver 200`);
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

test('a build that includes drafts, future or expired pages checks those content files against purls.json', async () => {
  const { publicDir, contentDir } = soundBuild([post]);
  write(path.join(contentDir, 'drafts', 'a', 'index.md'), contentFile(entry('posts', 'a', '9aaaaaaaa'), 'draft: true\n'));
  write(path.join(contentDir, 'future', 'b', 'index.md'), contentFile(entry('posts', 'b', '9bbbbbbbb'), 'date: 2999-01-01\n'));
  write(path.join(contentDir, 'expired', 'c', 'index.md'), contentFile(entry('posts', 'c', '9cccccccc'), 'expiryDate: 2000-01-01\n'));
  const cases = [
    { included: { drafts: true, future: false, expired: false }, id: '9aaaaaaaa' },
    { included: { drafts: false, future: true, expired: false }, id: '9bbbbbbbb' },
    { included: { drafts: false, future: false, expired: true }, id: '9cccccccc' },
  ];
  for (const { included, id } of cases) {
    const errors = await findBuildErrors(publicDir, contentDir, included);
    assert.equal(errors.length, 1, `${JSON.stringify(included)}: ${errors.join('\n')}`);
    assert.match(errors[0], new RegExp(`id=${id} .*no entry in purls\\.json`));
  }
});

test('the pages a build includes are the ones Hugo reads from HUGO_BUILDDRAFTS, HUGO_BUILDFUTURE and HUGO_BUILDEXPIRED', () => {
  assert.deepEqual(includedByHugo({}), { drafts: false, future: false, expired: false });
  assert.deepEqual(includedByHugo({ HUGO_BUILDFUTURE: 'true' }), { drafts: false, future: true, expired: false });
  assert.deepEqual(includedByHugo({ HUGO_BUILDDRAFTS: '1', HUGO_BUILDEXPIRED: 'TRUE', HUGO_BUILDFUTURE: 'false' }), {
    drafts: true,
    future: false,
    expired: true,
  });
});

test('a HUGO_BUILDFUTURE that is not a boolean fails', () => {
  assert.throws(() => includedByHugo({ HUGO_BUILDFUTURE: 'yes' }), /HUGO_BUILDFUTURE.*yes/);
});

test('validate-build run with HUGO_BUILDFUTURE=true, as a deploy preview runs it, fails on a future content file missing from purls.json', () => {
  const { publicDir, contentDir } = soundBuild([post]);
  write(path.join(contentDir, 'future', 'b', 'index.md'), contentFile(entry('posts', 'b', '9bbbbbbbb'), 'date: 2999-01-01\n'));
  const run = (env: NodeJS.ProcessEnv) =>
    spawnSync(process.execPath, ['--import', 'tsx', SCRIPT, publicDir, contentDir], { encoding: 'utf8', env: { ...process.env, ...env } });
  const production = run({ HUGO_BUILDFUTURE: 'false' });
  assert.equal(production.status, 0, `${production.stdout}${production.stderr}`);
  const preview = run({ HUGO_BUILDFUTURE: 'true' });
  assert.equal(preview.status, 1, `${preview.stdout}${preview.stderr}`);
  assert.match(preview.stderr, /9bbbbbbbb.*no entry in purls\.json/);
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

test('a site that does not deploy to Netlify needs no _redirects', async () => {
  const { publicDir, contentDir } = soundBuild([post]);
  rmSync(path.join(publicDir, '_redirects'));
  assert.deepEqual(await findBuildErrors(publicDir, contentDir, undefined, undefined, false), []);
  assert.match((await findBuildErrors(publicDir, contentDir)).join('\n'), /_redirects is missing/);
});

test('validate-build checks _redirects only where the site root holds netlify.toml', () => {
  const { publicDir, contentDir } = soundBuild([post]);
  rmSync(path.join(publicDir, '_redirects'));
  const site = path.dirname(publicDir);
  // The run's working directory is the site, outside this package, so the run starts this package's tsx binary.
  const tsx = path.resolve(path.dirname(SCRIPT), '..', 'node_modules', '.bin', 'tsx');
  const run = () => spawnSync(tsx, [SCRIPT, publicDir, contentDir], { encoding: 'utf8', cwd: site });
  const staticHost = run();
  assert.equal(staticHost.status, 0, `${staticHost.stdout}${staticHost.stderr}`);
  writeFileSync(path.join(site, 'netlify.toml'), '[build]\n');
  const netlify = run();
  assert.equal(netlify.status, 1, `${netlify.stdout}${netlify.stderr}`);
  assert.match(netlify.stderr, /_redirects is missing/);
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

// The old routes of the route plan (#33).
const blogPost = under(post, '/blog/');

test('a sound build whose sections moved has no errors', async () => {
  const { publicDir, contentDir } = soundBuild([blogPost], '/', MOVES);
  assert.deepEqual(await findBuildErrors(publicDir, contentDir), []);
});

test('purls.json without a moves list is an error', async () => {
  const { publicDir, contentDir } = soundBuild([blogPost], '/', MOVES);
  write(path.join(publicDir, 'purls.json'), JSON.stringify({ basePath: '/', entries: [blogPost] }));
  assert.match((await findBuildErrors(publicDir, contentDir)).join('\n'), /purls\.json.*moves/);
});

test('a move that is not a path under the base path, or moves nowhere, is an error', async () => {
  const moves = [
    { from: '/elsewhere/posts/', to: '/blog/en/blog/' },
    { from: '/blog/series', to: '/blog/blog/series/' },
    { from: '/blog/same/', to: '/blog/same/' },
  ];
  const { publicDir, contentDir } = soundBuild([entry('projects', 'example-project', '72fx4cdww', '/blog/')], '/blog/', moves);
  const errors = await findBuildErrors(publicDir, contentDir);
  assert.equal(errors.length, 3, errors.join('\n'));
  assert.match(errors[0], /from=\/elsewhere\/posts\//);
  assert.match(errors[1], /from=\/blog\/series /);
  assert.match(errors[2], /from=\/blog\/same\//);
});

test('a 404 page whose map lacks the moves is an error', async () => {
  const { publicDir, contentDir } = soundBuild([blogPost], '/', MOVES);
  const map = { basePath: '/', entries: [blogPost] };
  write(path.join(publicDir, '404.html'), `<script type="application/json" id="purl-map">${JSON.stringify(map)}</script>`);
  assert.match((await findBuildErrors(publicDir, contentDir)).join('\n'), /404\.html.*3 moves/);
});

test('_redirects without the rewrite of an old route is an error', async () => {
  const { publicDir, contentDir } = soundBuild([blogPost], '/', MOVES);
  write(path.join(publicDir, '_redirects'), `${blogPost.path.replace('example-post--72fzmb82r/', '')}72fzmb82r/ ${blogPost.path} 301!\n/blog/* /.netlify/functions/purl-resolver 200\n`);
  const errors = (await findBuildErrors(publicDir, contentDir)).join('\n');
  for (const from of ['/posts/', '/series/', '/articles/']) {
    assert.match(errors, new RegExp(`_redirects lacks the rule "${from}\\* /\\.netlify/functions/purl-resolver 200"`));
  }
});

test('a build without purls.json fails', async () => {
  const { publicDir, contentDir } = soundBuild([post]);
  rmSync(path.join(publicDir, 'purls.json'));
  await assert.rejects(findBuildErrors(publicDir, contentDir), /purls\.json/);
});
