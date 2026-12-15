import { test } from 'node:test';
import assert from 'node:assert/strict';
import { createResolver, type PurlEntry } from '../assets/js/purl/resolve';
import { entry } from './fixtures';

const partOne = entry('posts', 'example-post', '72fzmb82r');
const sharesAPrefix = entry('posts', 'another-post', '72fzq0000');
const doubleHyphen = entry('posts', 'part--two', '72icepdm5');
const thesis = entry('publications', 'example-thesis-2013', '10.5555-example.12345678');
const project = entry('projects', 'example-project', '72fx4cdww');
const prefixed = entry('posts', 'prefixed', '7aaaaaaaa', '/blog/en/');

const resolve = createResolver([partOne, sharesAPrefix, doubleHyphen, thesis, project, prefixed]);

function assertRedirect(path: string, to: PurlEntry): void {
  assert.deepEqual(resolve(path), { kind: 'redirect', entry: to, location: to.path }, `path=${path}`);
}

function assertNotFound(path: string): void {
  assert.deepEqual(resolve(path), { kind: 'not-found' }, `path=${path}`);
}

test('a canonical path resolves to itself', () => {
  assert.deepEqual(resolve('/posts/example-post--72fzmb82r/'), { kind: 'canonical', entry: partOne });
});

test('a canonical path without its trailing slash redirects', () => {
  assertRedirect('/posts/example-post--72fzmb82r', partOne);
});

test('an ID alone redirects to the canonical path', () => {
  assertRedirect('/posts/72fzmb82r/', partOne);
  assertRedirect('/publications/10.5555-example.12345678/', thesis);
});

test('a renamed slug redirects by its ID', () => {
  assertRedirect('/posts/old-title--72fzmb82r/', partOne);
});

test('the human slug alone redirects', () => {
  assertRedirect('/posts/example-post/', partOne);
});

test('a project, a section page, resolves like a post', () => {
  assertRedirect('/projects/72fx4cdww/', project);
  assertRedirect('/projects/example-project/', project);
});

test('a wrong ID after -- does not redirect, even when the slug matches', () => {
  assertNotFound('/posts/example-post--wrongid/');
  assertNotFound('/posts/example-post--72fzmb82x/');
});

test('a truncated ID redirects when it is the prefix of one ID', () => {
  assertRedirect('/posts/example-post--72fzm/', partOne);
  assertRedirect('/posts/renamed--72fzmb8/', partOne);
});

test('a truncated ID longer than 12 characters redirects', () => {
  assertRedirect('/publications/example-thesis-2013--10.5555-example.1234/', thesis);
});

test('a truncated ID that is the prefix of two IDs does not redirect', () => {
  assertNotFound('/posts/example-post--72fz/');
});

test('a truncated ID shorter than 4 characters does not redirect', () => {
  assertNotFound('/posts/part--two--72i/');
});

test('tokens match whatever their case', () => {
  assertRedirect('/posts/Example-Post--72FZMB82R/', partOne);
  assertRedirect('/POSTS/72FZMB82R/', partOne);
  assertRedirect('/posts/EXAMPLE-POST/', partOne);
});

test('a slug that contains -- resolves', () => {
  assertRedirect('/posts/part--two--72icepdm5', doubleHyphen);
  assertRedirect('/posts/part--two/', doubleHyphen);
  assertRedirect('/posts/renamed--72icepdm5/', doubleHyphen);
  assert.deepEqual(resolve('/posts/part--two--72icepdm5/'), { kind: 'canonical', entry: doubleHyphen });
});

test('a base URL with a path and a language prefix resolve', () => {
  assert.deepEqual(resolve('/blog/en/posts/prefixed--7aaaaaaaa/'), { kind: 'canonical', entry: prefixed });
  assertRedirect('/blog/en/posts/7aaaaaaaa/', prefixed);
  assertRedirect('/blog/en/posts/renamed--7aaaaaaaa/', prefixed);
});

test('an ID resolves only under the parent path of its page', () => {
  assertNotFound('/posts/7aaaaaaaa/');
  assertNotFound('/projects/72fzmb82r/');
  assertNotFound('/en/posts/72fzmb82r/');
});

test('a path that names no page is not found', () => {
  assertNotFound('/posts/nonexistent/');
  assertNotFound('/posts/');
  assertNotFound('/');
  assertNotFound('/posts/example-post/extra/');
});

test('a human slug that two pages share does not redirect', () => {
  const twin = entry('posts', 'example-post', '7bbbbbbbb');
  assert.deepEqual(createResolver([partOne, twin])('/posts/example-post/'), { kind: 'not-found' });
});

test('two pages with one ID under one parent path are refused', () => {
  const copy = entry('posts', 'copy', partOne.id);
  assert.throws(() => createResolver([partOne, copy]), /72fzmb82r/);
});

test('an entry whose path does not start and end with a slash is refused', () => {
  assert.throws(() => createResolver([{ ...partOne, path: 'posts/example-post--72fzmb82r/' }]), /path=/);
  assert.throws(() => createResolver([{ ...partOne, path: '/posts/example-post--72fzmb82r' }]), /path=/);
});
