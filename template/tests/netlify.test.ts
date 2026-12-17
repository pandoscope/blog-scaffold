import { afterEach, beforeEach, test } from 'node:test';
import assert from 'node:assert/strict';
import { copyFileSync, mkdirSync, mkdtempSync, rmSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import path from 'node:path';
import { fileURLToPath, pathToFileURL } from 'node:url';
import type { Handler } from '@netlify/functions';
import { createHandler } from '../netlify/purl-handler';
import { entry, MOVES, under } from './fixtures';

const TEMPLATE = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');
const partOne = entry('posts', 'example-post', '72fzmb82r');

const realFetch = globalThis.fetch;

beforeEach(() => {
  globalThis.fetch = () => {
    throw new Error('The function fetched at run time');
  };
});

afterEach(() => {
  globalThis.fetch = realFetch;
});

async function call(handler: Handler, requestPath: string, rawQuery = '') {
  const event = { path: requestPath, rawQuery, headers: {}, httpMethod: 'GET' };
  // @ts-expect-error -- the handler reads only path and rawQuery of the event, and nothing of the context.
  const response = await handler(event, {});
  assert.ok(response, `The handler answered nothing for path=${requestPath}`);
  return response;
}

test('a stale path gets a 301 to the canonical path', async () => {
  const response = await call(createHandler([partOne], []), '/posts/old-title--72fzmb82r/');
  assert.equal(response.statusCode, 301);
  assert.equal(response.headers?.Location, partOne.path);
});

test('the 301 keeps the query of the request', async () => {
  const response = await call(createHandler([partOne], []), '/posts/72fzmb82r/', 'ref=feed');
  assert.equal(response.headers?.Location, `${partOne.path}?ref=feed`);
});

test('a path of an old route gets a 301 to the new route (#33)', async () => {
  const blogPost = under(partOne, '/blog/');
  const handler = createHandler([blogPost], MOVES);
  const post = await call(handler, '/posts/72fzmb82r/', 'ref=feed');
  assert.equal(post.statusCode, 301);
  assert.equal(post.headers?.Location, `${blogPost.path}?ref=feed`);
  const series = await call(handler, '/series/example-series/');
  assert.equal(series.statusCode, 301);
  assert.equal(series.headers?.Location, '/blog/series/example-series/');
});

test('a path that names no page gets a 404', async () => {
  const response = await call(createHandler([partOne], []), '/posts/nonexistent/');
  assert.equal(response.statusCode, 404);
});

test('a canonical path that reaches the function gets a 404 naming the missing file, not an empty 200', async () => {
  const response = await call(createHandler([partOne], []), partOne.path);
  assert.equal(response.statusCode, 404);
  assert.match(response.body ?? '', /72fzmb82r/);
});

/**
 * Copy the deployed function and the modules it imports into a fresh tree,
 * next to a public/purls.json, the way Netlify bundles it after the build.
 */
function deployedFunction(map: unknown): string {
  const root = mkdtempSync(path.join(tmpdir(), 'purl-function-'));
  for (const file of ['netlify/functions/purl-resolver.ts', 'netlify/purl-handler.ts', 'assets/js/purl/resolve.ts']) {
    mkdirSync(path.dirname(path.join(root, file)), { recursive: true });
    copyFileSync(path.join(TEMPLATE, file), path.join(root, file));
  }
  mkdirSync(path.join(root, 'public'));
  writeFileSync(path.join(root, 'public', 'purls.json'), JSON.stringify(map));
  return root;
}

test('the deployed function heals an old route with the moves of its map (#33)', async () => {
  const blogPost = under(partOne, '/blog/');
  const root = deployedFunction({ basePath: '/', entries: [blogPost], moves: MOVES });
  try {
    const module = await import(pathToFileURL(path.join(root, 'netlify/functions/purl-resolver.ts')).href);
    const response = await call(module.handler, '/posts/72fzmb82r/');
    assert.equal(response.statusCode, 301);
    assert.equal(response.headers?.Location, blogPost.path);
  } finally {
    rmSync(root, { recursive: true, force: true });
  }
});

test('the deployed function answers from the map of its own build, without a fetch', async () => {
  const root = deployedFunction({ basePath: '/', entries: [partOne], moves: [] });
  try {
    const module = await import(pathToFileURL(path.join(root, 'netlify/functions/purl-resolver.ts')).href);
    const response = await call(module.handler, '/posts/72fzmb82r/');
    assert.equal(response.statusCode, 301);
    assert.equal(response.headers?.Location, partOne.path);
  } finally {
    rmSync(root, { recursive: true, force: true });
  }
});
