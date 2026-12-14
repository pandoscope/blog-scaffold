/**
 * Read a content file's front matter, and add a persistent ID to it without rewriting the rest.
 *
 * Reads the three front matter formats Hugo reads:
 * YAML between `---` lines, TOML between `+++` lines, and a JSON object,
 * each with LF or CRLF line ends.
 */

import { parse as parseToml } from 'smol-toml';
import { isMap, parseDocument, type YAMLMap } from 'yaml';

export type FrontMatterFormat = 'yaml' | 'toml' | 'json';

export interface FrontMatter {
  format: FrontMatterFormat;
  /** The parsed front matter. */
  data: Record<string, unknown>;
}

/** A file cut at its front matter; every part has LF line ends. */
interface Parts {
  format: FrontMatterFormat;
  /** The opening delimiter line with its line end, or "" for JSON. */
  open: string;
  /** The front matter between the delimiters, ending in a line end. */
  body: string;
  /** The closing delimiter and everything after it. */
  rest: string;
}

const DELIMITERS: Record<string, FrontMatterFormat> = { '---': 'yaml', '+++': 'toml' };

/** Cut `text`, with LF line ends, at its front matter; null when it starts with none. */
function cut(text: string): Parts | null {
  const firstLine = text.slice(0, text.indexOf('\n'));
  const format = DELIMITERS[firstLine];
  if (format) {
    const open = `${firstLine}\n`;
    const end = text.indexOf(`\n${firstLine}`, open.length - 1);
    const after = text.charAt(end + 1 + firstLine.length);
    if (end < 0 || (after !== '\n' && after !== '')) {
      throw new Error(`The ${format} front matter opened by ${firstLine} does not close with a ${firstLine} line`);
    }
    return { format, open, body: text.slice(open.length, end + 1), rest: text.slice(end + 1) };
  }
  if (text.startsWith('{')) {
    return cutJson(text);
  }
  return null;
}

/** Cut JSON front matter at the first line "}" that closes a valid object. */
function cutJson(text: string): Parts {
  let end = text.indexOf('\n}');
  let lastError: unknown = 'no "}" line';
  while (end >= 0) {
    const candidate = text.slice(0, end + 2);
    try {
      JSON.parse(candidate);
      return { format: 'json', open: '', body: candidate, rest: text.slice(end + 2) };
    } catch (error) {
      // A "}" line inside a JSON string does not end the object: the scan goes on to the next one,
      // and the last candidate's error is the one reported.
      lastError = error;
      end = text.indexOf('\n}', end + 2);
    }
  }
  throw new Error(`The JSON front matter does not close with a "}" line that ends a valid object (${lastError}): ${text.slice(0, 200)}`);
}

/** Copy smol-toml's null-prototype tables into plain objects; dates and arrays keep their kind. */
function plain(value: unknown): unknown {
  if (Array.isArray(value)) {
    return value.map(plain);
  }
  if (value !== null && typeof value === 'object' && Object.getPrototypeOf(value) === null) {
    return Object.fromEntries(Object.entries(value).map(([key, item]) => [key, plain(item)]));
  }
  return value;
}

function parseBody(parts: Parts): Record<string, unknown> {
  if (parts.format === 'json') {
    return JSON.parse(parts.body) as Record<string, unknown>;
  }
  if (parts.format === 'toml') {
    return plain(parseToml(parts.body)) as Record<string, unknown>;
  }
  const document = parseDocument(parts.body);
  if (document.errors.length > 0) {
    throw new Error(`Invalid YAML front matter: ${document.errors.map((error) => error.message).join('; ')}`);
  }
  return (document.toJS() ?? {}) as Record<string, unknown>;
}

function lineEnd(text: string): string {
  return /\r\n/.test(text.slice(0, text.indexOf('\n') + 1)) ? '\r\n' : '\n';
}

/**
 * Parse the front matter at the start of a content file.
 *
 * @param text - the whole file.
 * @returns the format and the parsed data; null when the file starts with no front matter.
 * @throws Error with the parser's message when the front matter is not valid,
 *   or when it opens and never closes.
 */
export function readFrontMatter(text: string): FrontMatter | null {
  const parts = cut(text.replaceAll('\r\n', '\n'));
  if (!parts) {
    return null;
  }
  return { format: parts.format, data: parseBody(parts) };
}

/** Insert `line` before the line that holds offset `at` of `body`, with that line's indentation. */
function insertBefore(body: string, at: number, line: string, where: string): string {
  const start = body.lastIndexOf('\n', at - 1) + 1;
  const indent = body.slice(start, at);
  if (indent.trim() !== '') {
    throw new Error(`Cannot add a line before ${where}: it shares its line with ${JSON.stringify(indent.trim())}`);
  }
  return `${body.slice(0, start)}${indent}${line}\n${body.slice(start)}`;
}

function addToYaml(body: string, id: string, slug: string): string {
  const document = parseDocument(body);
  const root = document.contents;
  const purl = document.getIn(['params', 'purl'], true);
  if (!isMap(root) || root.flow || !isMap(purl) || purl.flow || purl.items.length === 0) {
    throw new Error('Cannot add params.purl.id to YAML front matter: params.purl is not a block mapping');
  }
  const firstPurlKey = (purl as YAMLMap).items[0].key as { range: [number, number, number] };
  const firstRootKey = root.items[0].key as { range: [number, number, number] };
  // The later offset first, so the earlier one still holds.
  const withId = insertBefore(body, firstPurlKey.range[0], `id: ${JSON.stringify(id)}`, 'params.purl');
  return insertBefore(withId, firstRootKey.range[0], `slug: ${JSON.stringify(slug)}`, 'the first top-level key');
}

function addToToml(body: string, id: string, slug: string): string {
  const header = /^[ \t]*\[[ \t]*params[ \t]*\.[ \t]*purl[ \t]*\][ \t]*(#.*)?$/m.exec(body);
  if (!header) {
    throw new Error('Cannot add params.purl.id to TOML front matter: params.purl is not a [params.purl] table');
  }
  const afterHeader = header.index + header[0].length + 1;
  const withId = `${body.slice(0, afterHeader)}id = ${JSON.stringify(id)}\n${body.slice(afterHeader)}`;
  // Keys before the first table header belong to the root table.
  return `slug = ${JSON.stringify(slug)}\n${withId}`;
}

function addToJson(body: string, id: string, slug: string): string {
  const data = JSON.parse(body) as { slug?: string; params: { purl: { id?: string } } };
  data.params.purl.id = id;
  data.slug = slug;
  return JSON.stringify(data, null, 2);
}

function purlSlug(data: Record<string, unknown>): string {
  const params = data.params as { purl?: { slug?: unknown } } | undefined;
  const slug = params?.purl?.slug;
  if (typeof slug !== 'string' || slug === '') {
    throw new Error(`The front matter has no params.purl.slug: params=${JSON.stringify(data.params)}`);
  }
  return slug;
}

/**
 * Add a persistent ID to a content file's front matter.
 *
 * Adds `params.purl.id` and the top-level `slug` `<params.purl.slug>--<id>`,
 * and leaves every other line as it was, comments and line ends included.
 * JSON front matter, which holds no comments, is written anew with two-space indentation.
 *
 * @param text - the whole file; its front matter has `params.purl.slug`, and neither `slug` nor `params.purl.id`.
 * @param id - the persistent ID.
 * @returns the whole file with the two keys added.
 * @throws Error naming the format when the file has no front matter,
 *   when `params.purl` is not a block mapping (YAML) or a `[params.purl]` table (TOML),
 *   when `params.purl.slug` is missing,
 *   or when the result does not read back with the two keys.
 */
export function addPersistentId(text: string, id: string): string {
  const eol = lineEnd(text);
  const parts = cut(text.replaceAll('\r\n', '\n'));
  if (!parts) {
    throw new Error(`Cannot add id=${id}: the file starts with no front matter`);
  }
  const slug = `${purlSlug(parseBody(parts))}--${id}`;
  const add = { yaml: addToYaml, toml: addToToml, json: addToJson }[parts.format];
  const updated = { ...parts, body: add(parts.body, id, slug) };
  const data = parseBody(updated);
  const readBack = (data.params as { purl: { id?: unknown } }).purl.id;
  if (readBack !== id || data.slug !== slug) {
    throw new Error(`The ${parts.format} front matter does not read back with id=${id} and slug=${slug}: id=${readBack} slug=${data.slug}`);
  }
  return `${updated.open}${updated.body}${updated.rest}`.replaceAll('\n', eol);
}
