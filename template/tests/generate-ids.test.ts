import { afterEach, test } from 'node:test';
import assert from 'node:assert/strict';
import { mkdtempSync, readFileSync, rmSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import path from 'node:path';
import { generateId, processFile } from '../scripts/generate-ids';

const realRandom = Math.random;

afterEach(() => {
  Math.random = realRandom;
});

function noMathRandom(): void {
  Math.random = () => {
    throw new Error('Math.random was called');
  };
}

const DAY = new Date('2025-01-10T00:00:00Z');

test('an ID draws its random bits from crypto, not Math.random', () => {
  noMathRandom();
  const ids = new Set(Array.from({ length: 20 }, () => generateId(DAY)));
  assert.ok(ids.size > 1, `20 IDs of one day were all ${[...ids][0]}`);
});

test('an ID asks for 29 random bits and spells them in the lowercase alphabet', () => {
  const asked: number[] = [];
  const id = generateId(DAY, (max) => {
    asked.push(max);
    return max - 1;
  });
  assert.deepEqual(asked, [2 ** 29]);
  assert.match(id, /^[023456789abcdefghijkmnopqrstuvwxyz]+$/);
});

test('the day sets the upper bits: one day later is another ID, one random draw the same day is the same ID', () => {
  const nextDay = new Date('2025-01-11T00:00:00Z');
  assert.equal(generateId(DAY, () => 7), generateId(DAY, () => 7));
  assert.notEqual(generateId(DAY, () => 7), generateId(nextDay, () => 7));
});

test('a date before the epoch fails', () => {
  assert.throws(() => generateId(new Date('1969-12-31T00:00:00Z'), () => 0), /1969-12-31/);
});

let dir: string | null = null;

afterEach(() => {
  if (dir) {
    rmSync(dir, { recursive: true, force: true });
    dir = null;
  }
});

function contentFile(text: string): string {
  dir = mkdtempSync(path.join(tmpdir(), 'generate-ids-'));
  const file = path.join(dir, 'index.md');
  writeFileSync(file, text);
  return file;
}

const POST = [
  '---',
  '# Keep this comment.',
  'title: A Post',
  'date: 2025-01-10T09:30:00+01:00',
  'params:',
  '  purl:',
  '    slug: a-post',
  '---',
  'Body.',
  '',
].join('\n');

test('generate-ids keeps the comments and every other line of the front matter', async () => {
  noMathRandom();
  const file = contentFile(POST);
  assert.equal(await processFile(file, false), true);
  const after = readFileSync(file, 'utf8');
  const before = new Set(POST.split('\n'));
  const added = after.split('\n').filter((line) => !before.has(line));
  assert.equal(added.length, 2, `added lines: ${JSON.stringify(added)}`);
  assert.match(after, /# Keep this comment\./);
  assert.match(after, /^date: 2025-01-10T09:30:00\+01:00$/m);
  assert.match(after, /^slug: "a-post--[0-9a-z]+"$/m);
});

test('generate-ids reads front matter with CRLF line ends', async () => {
  const file = contentFile(POST.replaceAll('\n', '\r\n'));
  assert.equal(await processFile(file, false), true);
  assert.match(readFileSync(file, 'utf8'), /\r\nslug: "a-post--[0-9a-z]+"\r\n/);
});

test('generate-ids reads TOML front matter', async () => {
  const file = contentFile("+++\ntitle = 'A Post'\ndate = 2025-01-10\n\n[params.purl]\nslug = 'a-post'\n+++\nBody.\n");
  assert.equal(await processFile(file, false), true);
  assert.match(readFileSync(file, 'utf8'), /^slug = "a-post--[0-9a-z]+"$/m);
});

/** Give an ID to a page with `keys` in its front matter; return the ID. */
async function idOfPageWith(...keys: string[]): Promise<string> {
  const file = contentFile(['---', 'title: T', 'date: 2013-03-01', ...keys, 'params:', '  purl:', '    slug: t', '---', ''].join('\n'));
  assert.equal(await processFile(file, false), true);
  const after = readFileSync(file, 'utf8');
  const id = /^ {4}id: "(.*)"$/m.exec(after)?.[1];
  assert.ok(id !== undefined, `no params.purl.id in:\n${after}`);
  return id;
}

test('hugoblox.ids.doi, normalized, is the ID', async () => {
  const id = await idOfPageWith('hugoblox:', '  ids:', '    doi: 10.5555/EXAMPLE.12345678');
  assert.equal(id, '10.5555-example.12345678');
});

test('hugoblox.ids.doi counts before a top-level doi', async () => {
  const id = await idOfPageWith('doi: 10.5555/OLD', 'hugoblox:', '  ids:', '    doi: 10.5555/NEW');
  assert.equal(id, '10.5555-new');
});

test('a top-level doi, normalized, is the ID', async () => {
  assert.equal(await idOfPageWith('doi: 10.5555/EXAMPLE.12345678'), '10.5555-example.12345678');
});

test('the top-level doi is the ID when hugoblox.ids holds no doi', async () => {
  assert.equal(await idOfPageWith('doi: 10.5555/OLD', 'hugoblox:', '  ids:', '    arxiv: "2401.00001"'), '10.5555-old');
});

const DATE_BASED_ID = /^[023456789abcdefghijkmnopqrstuvwxyz]+$/;

test('a top-level doi that normalizes to nothing gets a date-based ID', async () => {
  for (const nothing of ["''", "'-'"]) {
    assert.match(await idOfPageWith(`doi: ${nothing}`), DATE_BASED_ID, `doi: ${nothing}`);
  }
});

test('a hugoblox.ids.doi that is empty or normalizes to nothing counts as absent', async () => {
  for (const nothing of ["''", '', "'-'"]) {
    const keys = ['hugoblox:', '  ids:', `    doi: ${nothing}`];
    assert.equal(await idOfPageWith('doi: 10.5555/OLD', ...keys), '10.5555-old', `hugoblox.ids.doi: ${nothing}`);
    assert.match(await idOfPageWith(...keys), DATE_BASED_ID, `hugoblox.ids.doi: ${nothing}`);
  }
});

test('a file that already has a slug is left alone', async () => {
  const text = '---\ntitle: T\ndate: 2025-01-10\nslug: kept\nparams:\n  purl:\n    slug: t\n---\n';
  const file = contentFile(text);
  assert.equal(await processFile(file, false), false);
  assert.equal(readFileSync(file, 'utf8'), text);
});

test('a dry run writes nothing', async () => {
  const file = contentFile(POST);
  assert.equal(await processFile(file, true), true);
  assert.equal(readFileSync(file, 'utf8'), POST);
});
