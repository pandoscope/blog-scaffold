import { test } from 'node:test';
import assert from 'node:assert/strict';
import { healPage, healTarget, type HealPage } from '../assets/js/purl/heal';
import { createResolver } from '../assets/js/purl/resolve';
import { entry, MOVES, under } from './fixtures';

const partOne = entry('posts', 'example-post', '72fzmb82r');
const resolve = createResolver([partOne], []);

function at(pathname: string, search = '', hash = '') {
  return { pathname, search, hash };
}

test('a stale URL heals to the canonical path, keeping its query and fragment', () => {
  assert.equal(healTarget(at('/posts/old-title--72fzmb82r/', '?ref=feed', '#part-2'), resolve), `${partOne.path}?ref=feed#part-2`);
});

test('a URL that names no page stays on the 404 page', () => {
  assert.equal(healTarget(at('/posts/nonexistent/'), resolve), null);
});

test('a canonical URL stays on the 404 page instead of sending the browser in a loop', () => {
  assert.equal(healTarget(at(partOne.path), resolve), null);
});

function pageWithMap(text: string | null): HealPage {
  return {
    getElementById: (id: string) => (id === 'purl-map' && text !== null ? { textContent: text } : null),
  };
}

function locationAt(pathname: string) {
  const replaced: string[] = [];
  return { replaced, location: { ...at(pathname), replace: (url: string) => replaced.push(url) } };
}

test('the 404 page replaces its URL with the page the map names', () => {
  const { replaced, location } = locationAt('/posts/72fzmb82r/');
  healPage(pageWithMap(JSON.stringify({ entries: [partOne], moves: [] })), location);
  assert.deepEqual(replaced, [partOne.path]);
});

test('the 404 page keeps its URL when the map names no page', () => {
  const { replaced, location } = locationAt('/posts/nonexistent/');
  healPage(pageWithMap(JSON.stringify({ entries: [partOne], moves: [] })), location);
  assert.deepEqual(replaced, []);
});

test('a 404 page without the map fails', () => {
  const { location } = locationAt('/posts/72fzmb82r/');
  assert.throws(() => healPage(pageWithMap(null), location), /purl-map/);
});

test('a 404 page whose map has no entries list fails', () => {
  const { location } = locationAt('/posts/72fzmb82r/');
  assert.throws(() => healPage(pageWithMap('[]'), location), /entries/);
});

test('a URL of an old route heals to the new route, keeping its query and fragment (#33)', () => {
  const movedResolve = createResolver([], MOVES);
  assert.equal(healTarget(at('/series/example-series/', '?ref=feed', '#top'), movedResolve), '/blog/series/example-series/?ref=feed#top');
});

test('the 404 page heals an old route with the moves of the map', () => {
  const blogPost = under(partOne, '/blog/');
  const { replaced, location } = locationAt('/posts/72fzmb82r/');
  healPage(pageWithMap(JSON.stringify({ entries: [blogPost], moves: MOVES })), location);
  assert.deepEqual(replaced, [blogPost.path]);
});

test('a 404 page whose map has no moves list fails', () => {
  const { location } = locationAt('/posts/72fzmb82r/');
  assert.throws(() => healPage(pageWithMap(JSON.stringify({ entries: [], moves: {} })), location), /moves/);
  assert.throws(() => healPage(pageWithMap(JSON.stringify({ entries: [] })), location), /moves/);
});
