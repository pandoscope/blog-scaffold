#!/usr/bin/env node
/**
 * Check a build of the site for the self-healing links; every Netlify build runs it.
 *
 * Usage: validate-build [<public dir> [<content dir>]]   (default: public content)
 * Reads HUGO_BUILDDRAFTS, HUGO_BUILDFUTURE and HUGO_BUILDEXPIRED, as the Hugo build that made <public dir> did.
 * Exits 1 and lists every problem when the build is not sound.
 */

import { existsSync, promises as fs } from 'fs';
import path from 'path';
import { createResolver, type Move, type PurlEntry } from '../assets/js/purl/resolve';
import { readFrontMatter } from './front-matter';

interface PurlMap {
  /** The path of the base URL, e.g. "/" or "/blog/": the part of a page's path that is not in the publish directory. */
  basePath: string;
  entries: PurlEntry[];
  /** The old routes of the sections whose route the route plan changed (#33), each with the route that replaced it. */
  moves: Move[];
}

const FIELDS = ['section', 'id', 'slug', 'originalSlug', 'path'] as const;
const FUNCTION = '/.netlify/functions/purl-resolver';
const MAP_ELEMENT = /<script[^>]*\bid=["']?purl-map["']?[^>]*>([\s\S]*?)<\/script>/;
const REFRESH = /<meta http-equiv=["']?refresh["']? content=["']?0; url=([^"'>\s]+)/;

function parentOf(entry: PurlEntry): string {
  return entry.path.slice(0, entry.path.slice(0, -1).lastIndexOf('/') + 1);
}

async function readIfExists(file: string): Promise<string | null> {
  try {
    return await fs.readFile(file, 'utf8');
  } catch (error) {
    if ((error as NodeJS.ErrnoException).code === 'ENOENT') {
      return null;
    }
    throw error;
  }
}

function shapeErrors(map: unknown): string[] {
  const candidate = map as Partial<PurlMap> | null;
  if (typeof candidate?.basePath !== 'string' || !Array.isArray(candidate.entries) || !Array.isArray(candidate.moves)) {
    return [`purls.json is not an object with a basePath string, an entries list and a moves list: ${JSON.stringify(map).slice(0, 200)}`];
  }
  return [];
}

function moveErrors(map: PurlMap): string[] {
  const errors: string[] = [];
  for (const move of map.moves) {
    const routes = [move.from, move.to];
    const underBase = routes.every((route) => typeof route === 'string' && route.startsWith(map.basePath) && route.endsWith('/'));
    if (!underBase || move.from.toLowerCase() === move.to.toLowerCase()) {
      errors.push(`Move from=${move.from} to=${move.to}: an old and a new route differ, and each is a path under basePath=${map.basePath} ending in "/"`);
    }
  }
  return errors;
}

function entryErrors(map: PurlMap): string[] {
  const errors: string[] = [];
  const seen = new Map<string, string>();
  for (const entry of map.entries) {
    const missing = FIELDS.filter((field) => typeof entry[field] !== 'string' || entry[field] === '');
    if (missing.length > 0) {
      errors.push(`Entry ${JSON.stringify(entry)} lacks ${missing.join(', ')}`);
      continue;
    }
    if (!/^[a-z0-9._-]+$/.test(entry.id) || entry.id.includes('--')) {
      errors.push(`Entry id=${entry.id}: an ID is lowercase [a-z0-9._-] without "--"`);
    }
    if (entry.slug !== `${entry.originalSlug}--${entry.id}`) {
      errors.push(`Entry id=${entry.id} has slug=${entry.slug}, not ${entry.originalSlug}--${entry.id}`);
    }
    if (!entry.path.startsWith(map.basePath) || !entry.path.endsWith(`/${entry.slug}/`)) {
      errors.push(`Entry id=${entry.id} has path=${entry.path}, not under basePath=${map.basePath} ending in /${entry.slug}/`);
    }
    const key = `${parentOf(entry).toLowerCase()}${entry.id.toLowerCase()}`;
    const taken = seen.get(key);
    if (taken) {
      errors.push(`Entries share id=${entry.id} under one parent path: ${taken} and ${entry.path}`);
    }
    seen.set(key, entry.path);
  }
  return errors;
}

async function markdownFiles(dir: string): Promise<string[]> {
  const files: string[] = [];
  for (const item of await fs.readdir(dir, { withFileTypes: true })) {
    const full = path.join(dir, item.name);
    if (item.isDirectory()) {
      files.push(...(await markdownFiles(full)));
    } else if (item.name.endsWith('.md')) {
      files.push(full);
    }
  }
  return files;
}

/** The content a build includes beyond Hugo's default, which leaves out drafts, future pages and expired pages. */
export interface Included {
  drafts: boolean;
  future: boolean;
  expired: boolean;
}

const HUGO_DEFAULT: Included = { drafts: false, future: false, expired: false };

/** The values Go's strconv.ParseBool reads, which Hugo applies to a HUGO_ variable of a boolean setting. */
const BOOLEANS: Record<string, boolean> = {
  '1': true,
  t: true,
  T: true,
  true: true,
  TRUE: true,
  True: true,
  '0': false,
  f: false,
  F: false,
  false: false,
  FALSE: false,
  False: false,
};

function hugoBoolean(env: NodeJS.ProcessEnv, name: string): boolean {
  const value = env[name];
  if (value === undefined) {
    return false;
  }
  const parsed = BOOLEANS[value];
  if (parsed === undefined) {
    throw new Error(`${name}=${JSON.stringify(value)} is not a boolean Hugo reads: use true or false`);
  }
  return parsed;
}

/**
 * The content a Hugo build includes, read from the variables Hugo reads.
 *
 * @param env - the environment Hugo ran with.
 * @returns which of drafts, future pages and expired pages the build includes:
 *   HUGO_BUILDDRAFTS, HUGO_BUILDFUTURE and HUGO_BUILDEXPIRED, each false when unset, as in Hugo.
 * @throws Error naming the variable and its value when it is set to something other than a boolean.
 */
export function includedByHugo(env: NodeJS.ProcessEnv): Included {
  return {
    drafts: hugoBoolean(env, 'HUGO_BUILDDRAFTS'),
    future: hugoBoolean(env, 'HUGO_BUILDFUTURE'),
    expired: hugoBoolean(env, 'HUGO_BUILDEXPIRED'),
  };
}

/** Whether a build that includes `included` leaves the page out. */
function leftOut(data: Record<string, unknown>, included: Included, now: Date): boolean {
  const at = (key: string) => (data[key] === undefined ? null : new Date(data[key] as string | Date));
  const published = at('publishDate') ?? at('date');
  const expiry = at('expiryDate');
  // DECISION:SCOPE — A page the build leaves out may lack its entry, so a draft or a scheduled post
  // does not fail a production build; a deploy preview, which sets HUGO_BUILDFUTURE, checks its future pages.
  // The build's choice comes from the variables Hugo reads, so the --buildFuture flag and a buildFuture
  // in the site's config go unseen; neither is set. Alternative: run `hugo config`, which needs Hugo at validation.
  const draft = data.draft === true && !included.drafts;
  const future = published !== null && published > now && !included.future;
  const expired = expiry !== null && expiry < now && !included.expired;
  return draft || future || expired;
}

async function contentErrors(contentDir: string, map: PurlMap, included: Included, now: Date): Promise<string[]> {
  const errors: string[] = [];
  for (const file of await markdownFiles(contentDir)) {
    const front = readFrontMatter(await fs.readFile(file, 'utf8'));
    const purl = (front?.data.params as { purl?: { id?: unknown; slug?: unknown } } | undefined)?.purl;
    if (!front || purl?.id === undefined || leftOut(front.data, included, now)) {
      continue;
    }
    const found = map.entries.some((entry) => entry.id === String(purl.id) && entry.originalSlug === purl.slug);
    if (!found) {
      errors.push(`${file}: params.purl id=${purl.id} slug=${purl.slug} has no entry in purls.json`);
    }
  }
  return errors;
}

async function pageErrors(publicDir: string, map: PurlMap): Promise<string[]> {
  const errors: string[] = [];
  const fileOf = (urlPath: string) => path.join(publicDir, urlPath.slice(map.basePath.length), 'index.html');
  for (const entry of map.entries) {
    if ((await readIfExists(fileOf(entry.path))) === null) {
      errors.push(`Entry id=${entry.id} has no canonical page: ${fileOf(entry.path)} is missing`);
    }
    const idPath = `${parentOf(entry)}${entry.id}/`;
    const idPage = await readIfExists(fileOf(idPath));
    const target = idPage === null ? null : REFRESH.exec(idPage)?.[1];
    if (!target) {
      errors.push(`${idPath}: no redirect page for id=${entry.id} at ${fileOf(idPath)}`);
    } else if (new URL(target, 'https://host.invalid').pathname !== entry.path) {
      errors.push(`${idPath}: the redirect page sends to ${target}, not to ${entry.path}`);
    }
  }
  return errors;
}

function resolverErrors(map: PurlMap): string[] {
  const resolve = createResolver(map.entries, map.moves);
  const errors: string[] = [];
  for (const move of map.moves) {
    const resolution = resolve(move.from);
    if (resolution.kind !== 'moved' || resolution.location !== move.to) {
      errors.push(`The resolver does not heal the old route ${move.from} to ${move.to}: ${JSON.stringify(resolution)}`);
    }
  }
  for (const entry of map.entries) {
    const parent = parentOf(entry);
    if (resolve(entry.path).kind !== 'canonical') {
      errors.push(`The resolver does not take ${entry.path} for the canonical path of id=${entry.id}`);
    }
    for (const stale of [`${parent}${entry.id}/`, `${parent}renamed--${entry.id}/`, `${parent}${entry.id.toUpperCase()}/`]) {
      const resolution = resolve(stale);
      if (resolution.kind !== 'redirect' || resolution.location !== entry.path) {
        errors.push(`The resolver does not heal ${stale} to ${entry.path}: ${JSON.stringify(resolution)}`);
      }
    }
  }
  return errors;
}

/** The 404 pages Hugo wrote: at the root, and at the root of each language in a subdirectory. */
async function notFoundPages(publicDir: string): Promise<string[]> {
  const candidates = [path.join(publicDir, '404.html')];
  for (const item of await fs.readdir(publicDir, { withFileTypes: true })) {
    if (item.isDirectory()) {
      candidates.push(path.join(publicDir, item.name, '404.html'));
    }
  }
  const found: string[] = [];
  for (const file of candidates) {
    if ((await readIfExists(file)) !== null) {
      found.push(file);
    }
  }
  return found;
}

async function notFoundPageErrors(publicDir: string, map: PurlMap): Promise<string[]> {
  const pages = await notFoundPages(publicDir);
  if (pages.length === 0) {
    return [`The build has no 404.html in ${publicDir} or a language directory of it, so no page carries purl-map`];
  }
  const errors: string[] = [];
  for (const page of pages) {
    const element = MAP_ELEMENT.exec(await fs.readFile(page, 'utf8'));
    const carried = element ? (JSON.parse(element[1]) as Partial<PurlMap>) : {};
    if (!Array.isArray(carried.entries) || carried.entries.length !== map.entries.length) {
      errors.push(`${page}: no purl-map element with the ${map.entries.length} entries of purls.json`);
    }
    if (!Array.isArray(carried.moves) || carried.moves.length !== map.moves.length) {
      errors.push(`${page}: no purl-map element with the ${map.moves.length} moves of purls.json`);
    }
  }
  return errors;
}

async function redirectsErrors(publicDir: string, map: PurlMap): Promise<string[]> {
  const file = path.join(publicDir, '_redirects');
  const text = await readIfExists(file);
  if (text === null) {
    return [`${file} is missing: Netlify routes no stale path to ${FUNCTION}`];
  }
  const rules = new Set(text.split('\n').map((line) => line.trim().split(/\s+/).join(' ')));
  const wanted = new Set<string>();
  for (const entry of map.entries) {
    wanted.add(`${parentOf(entry)}${entry.id}/ ${entry.path} 301!`);
    wanted.add(`${parentOf(entry)}* ${FUNCTION} 200`);
  }
  for (const move of map.moves) {
    wanted.add(`${move.from}* ${FUNCTION} 200`);
  }
  return [...wanted].filter((rule) => !rules.has(rule)).map((rule) => `_redirects lacks the rule "${rule}"`);
}

/**
 * Check a build of the site for the self-healing links.
 *
 * @param publicDir - the build, Hugo's publish directory.
 * @param contentDir - the content the build was made from.
 * @param included - the content the build includes beyond Hugo's default: drafts, future pages, expired pages.
 * @param now - the time a page's dates are compared with.
 * @param netlify - whether the site deploys to Netlify, which routes stale links through _redirects.
 * @returns one message per problem found, each naming the file or entry and the values involved; empty when the build is sound.
 *   It checks that purls.json is an object with basePath, entries and moves, each entry well formed and its ID unique under its parent path,
 *   each move from one route under basePath to another (#33);
 *   that each content file with an ID that the build includes has its entry;
 *   that each entry has its canonical page and its ID page, which redirects to the canonical path;
 *   that the resolver heals each entry's stale paths and each old route;
 *   that each 404 page carries the map; and, on Netlify, that _redirects holds the 301 of each ID
 *   and the rewrite of each parent path and of each old route.
 * @throws Error when purls.json is missing or is not JSON.
 */
export async function findBuildErrors(
  publicDir: string,
  contentDir: string,
  included: Included = HUGO_DEFAULT,
  now = new Date(),
  netlify = true,
): Promise<string[]> {
  const mapFile = path.join(publicDir, 'purls.json');
  const text = await fs.readFile(mapFile, 'utf8');
  let map: PurlMap;
  try {
    map = JSON.parse(text) as PurlMap;
  } catch (error) {
    throw new Error(`${mapFile} is not JSON: ${error}`, { cause: error });
  }
  const shape = shapeErrors(map);
  if (shape.length > 0) {
    return shape;
  }
  const entries = entryErrors(map);
  const moves = moveErrors(map);
  return [
    ...entries,
    ...moves,
    ...(await contentErrors(contentDir, map, included, now)),
    ...(await pageErrors(publicDir, map)),
    // The resolver refuses a map with a malformed entry, a shared ID or a malformed move; entryErrors and moveErrors name those.
    ...(entries.length === 0 && moves.length === 0 ? resolverErrors(map) : []),
    ...(await notFoundPageErrors(publicDir, map)),
    ...(netlify ? await redirectsErrors(publicDir, map) : []),
  ];
}

if (import.meta.url === `file://${process.argv[1]}`) {
  const [publicDir = 'public', contentDir = 'content'] = process.argv.slice(2);
  // DECISION:IFACE — The site deploys to Netlify when its root, the directory npm runs this script in, holds netlify.toml:
  // a stamp for a static host has none (#7). Alternative: a --netlify flag in netlify.toml's build commands,
  // which a local run of npm run validate-build would leave out.
  const netlify = existsSync('netlify.toml');
  findBuildErrors(publicDir, contentDir, includedByHugo(process.env), new Date(), netlify).then((errors) => {
    if (errors.length > 0) {
      console.error(`The self-healing links of the build in ${publicDir} are broken:`);
      errors.forEach((error) => console.error(`- ${error}`));
      process.exit(1);
    }
    console.log(`The self-healing links of the build in ${publicDir} are sound.`);
  });
}
