import { test } from 'node:test';
import assert from 'node:assert/strict';
import { addPersistentId, readFrontMatter } from '../scripts/front-matter';

const YAML = [
  '---',
  '# The title shows in the browser tab.',
  'title: A Post',
  'date: "2025-01-10"',
  'params:',
  '  purl:',
  '    slug: a-post  # chosen by hand',
  '---',
  'Body text.',
  '',
].join('\n');

const TOML = [
  '+++',
  '# The title shows in the browser tab.',
  "title = 'A Post'",
  'date = 2025-01-10',
  '',
  '[params.purl]',
  "slug = 'a-post'",
  '+++',
  'Body text.',
  '',
].join('\n');

const JSON_FRONT = ['{', '  "title": "A Post",', '  "params": { "purl": { "slug": "a-post" } }', '}', 'Body text.', ''].join('\n');

function crlf(text: string): string {
  return text.replaceAll('\n', '\r\n');
}

function addedLines(before: string, after: string): string[] {
  const kept = new Set(before.split('\n'));
  return after.split('\n').filter((line) => !kept.has(line));
}

test('YAML front matter reads with LF and with CRLF line ends', () => {
  for (const text of [YAML, crlf(YAML)]) {
    const front = readFrontMatter(text);
    assert.equal(front?.format, 'yaml');
    assert.deepEqual(front?.data.params, { purl: { slug: 'a-post' } });
  }
});

test('TOML front matter reads, with LF and with CRLF line ends', () => {
  for (const text of [TOML, crlf(TOML)]) {
    const front = readFrontMatter(text);
    assert.equal(front?.format, 'toml');
    assert.deepEqual(front?.data.params, { purl: { slug: 'a-post' } });
  }
});

test('JSON front matter reads', () => {
  const front = readFrontMatter(JSON_FRONT);
  assert.equal(front?.format, 'json');
  assert.deepEqual(front?.data.params, { purl: { slug: 'a-post' } });
});

test('a file without front matter reads as null', () => {
  assert.equal(readFrontMatter('Just text.\n'), null);
});

test('front matter that never closes fails', () => {
  assert.throws(() => readFrontMatter('---\ntitle: x\n'), /close/);
  assert.throws(() => readFrontMatter('+++\ntitle = "x"\n'), /close/);
});

test('YAML: the ID and the slug are added, and every other line stays, comments included', () => {
  const after = addPersistentId(YAML, '72fzmb82r');
  assert.deepEqual(addedLines(YAML, after).sort(), ['    id: "72fzmb82r"', 'slug: "a-post--72fzmb82r"']);
  assert.equal(after.split('\n').length, YAML.split('\n').length + 2);
  assert.deepEqual(readFrontMatter(after)?.data.params, { purl: { slug: 'a-post', id: '72fzmb82r' } });
  assert.equal(readFrontMatter(after)?.data.slug, 'a-post--72fzmb82r');
});

test('YAML with CRLF line ends keeps them on every line', () => {
  const after = addPersistentId(crlf(YAML), '72fzmb82r');
  assert.equal(after.split('\r\n').length, YAML.split('\n').length + 2);
  assert.doesNotMatch(after.replaceAll('\r\n', ''), /\n/);
});

test('TOML: the ID and the slug are added, and every other line stays', () => {
  const after = addPersistentId(TOML, '72fzmb82r');
  assert.deepEqual(addedLines(TOML, after).sort(), ['id = "72fzmb82r"', 'slug = "a-post--72fzmb82r"']);
  assert.deepEqual(readFrontMatter(after)?.data.params, { purl: { slug: 'a-post', id: '72fzmb82r' } });
  assert.equal(readFrontMatter(after)?.data.slug, 'a-post--72fzmb82r');
});

test('JSON: the ID and the slug are added', () => {
  const after = addPersistentId(JSON_FRONT, '72fzmb82r');
  assert.deepEqual(readFrontMatter(after)?.data.params, { purl: { slug: 'a-post', id: '72fzmb82r' } });
  assert.equal(readFrontMatter(after)?.data.slug, 'a-post--72fzmb82r');
  assert.match(after, /\nBody text\.\n$/);
});

test('JSON: the ID and the slug are added, and the rest of the text stays, its indentation and one-line objects included', () => {
  const front = ['{', '    "title": "A Post",', '    "params": { "purl": { "slug": "a-post" } }', '}', 'Body text.', ''].join('\n');
  const after = addPersistentId(front, '72fzmb82r');
  const expected = [
    '{',
    '    "slug": "a-post--72fzmb82r",',
    '    "title": "A Post",',
    '    "params": { "purl": { "id": "72fzmb82r", "slug": "a-post" } }',
    '}',
    'Body text.',
    '',
  ].join('\n');
  assert.equal(after, expected);
});

test('JSON with params.purl over several lines: two lines are added, and every other line stays', () => {
  const front = [
    '{',
    '\t"title": "A Post",',
    '\t"params": {',
    '\t\t"purl": {',
    '\t\t\t"slug": "a-post"',
    '\t\t}',
    '\t}',
    '}',
    'Body text.',
    '',
  ].join('\n');
  for (const text of [front, crlf(front)]) {
    const after = addPersistentId(text, '72fzmb82r');
    const eol = text === front ? '\n' : '\r\n';
    assert.deepEqual(addedLines(text.replaceAll('\r\n', '\n'), after.replaceAll('\r\n', '\n')).sort(), ['\t\t\t"id": "72fzmb82r",', '\t"slug": "a-post--72fzmb82r",']);
    assert.equal(after.split(eol).length, front.split('\n').length + 2);
    assert.deepEqual(readFrontMatter(after)?.data.params, { purl: { id: '72fzmb82r', slug: 'a-post' } });
  }
});

test('JSON whose params.purl is the last of two keys named so gets the ID in the one JSON reads', () => {
  const front = ['{', '  "params": { "purl": { "slug": "old" } },', '  "params": { "purl": { "slug": "a-post" } }', '}', ''].join('\n');
  const after = addPersistentId(front, '72fzmb82r');
  assert.deepEqual(readFrontMatter(after)?.data.params, { purl: { id: '72fzmb82r', slug: 'a-post' } });
  assert.match(after, /"slug": "old" \} \},/);
});

test('a params.purl the reader cannot add a line to fails', () => {
  assert.throws(() => addPersistentId('---\nparams:\n  purl: {slug: a-post}\n---\n', 'x'), /params\.purl/);
  assert.throws(() => addPersistentId("+++\nparams = { purl = { slug = 'a-post' } }\n+++\n", 'x'), /params\.purl/);
});

test('front matter without params.purl.slug fails', () => {
  assert.throws(() => addPersistentId('---\ntitle: x\n---\n', 'x'), /params\.purl\.slug/);
});
