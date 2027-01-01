#!/usr/bin/env node
/**
 * Give persistent IDs to content files.
 *
 * Processes the Markdown files whose front matter has `params.purl.slug` and no `slug`, and adds:
 * - params.purl.id: the normalized DOI, or a 48-bit ID (19-bit day + 29 random bits) spelled in ALPHABET;
 *   the DOI is `hugoblox.ids.doi`, else the top-level `doi`; one that normalizes to nothing counts as none
 * - slug: `<params.purl.slug>--<id>`
 * Every other line of the file stays as it was (scripts/front-matter.ts).
 *
 * Usage: generate-ids [--dry-run] [<file or directory>...]   (default: the current directory)
 * Log level: LOG_LEVEL=DEBUG|INFO|WARN|ERROR (default INFO).
 */

import { promises as fs } from 'fs';
import path from 'path';
import { randomInt } from 'crypto';
import baseX from 'base-x';
import { addPersistentId, readFrontMatter } from './front-matter';

// Lowercase only, without the look-alikes 1 and l, so an ID survives case folding and retyping.
const ALPHABET = '023456789abcdefghijkmnopqrstuvwxyz';
const encoder = baseX(ALPHABET);

const DAY_MS = 24 * 60 * 60 * 1000;
const DAY_BITS = 19;
const RANDOM_BITS = 29;

enum LogLevel {
  DEBUG = 0,
  INFO = 1,
  WARN = 2,
  ERROR = 3,
}

const logLevel = LogLevel[(process.env.LOG_LEVEL || 'INFO') as keyof typeof LogLevel] ?? LogLevel.INFO;

const logger = {
  debug: (msg: string) => logLevel <= LogLevel.DEBUG && console.log(`[DEBUG] ${msg}`),
  info: (msg: string) => logLevel <= LogLevel.INFO && console.log(`[INFO] ${msg}`),
  error: (msg: string) => logLevel <= LogLevel.ERROR && console.error(`[ERROR] ${msg}`),
};

/**
 * Normalize a DOI into an ID: lowercase, every run of other characters than [a-z0-9.-] one hyphen.
 * Example: "10.5555/EXAMPLE.12345678" becomes "10.5555-example.12345678".
 */
function normalizeDoi(doi: string): string {
  return doi
    .toLowerCase()
    .replace(/[^a-z0-9.-]/g, '-')
    .replace(/-+/g, '-')
    .replace(/^-+|-+$/g, '');
}

/**
 * Whether a DOI key holds a DOI.
 *
 * @param value - the value of the key.
 * @returns false for a missing or empty value, and for a string that normalizes to nothing, such as "-".
 */
function holdsDoi(value: unknown): boolean {
  if (typeof value === 'string') {
    return normalizeDoi(value) !== '';
  }
  return Boolean(value);
}

/**
 * Find the DOI of a page.
 *
 * @param data - the page's front matter.
 * @returns the value of the first key that holds a DOI, `hugoblox.ids.doi` before the top-level `doi`, as written;
 *   undefined when neither does.
 */
function frontMatterDoi(data: Record<string, unknown>): unknown {
  const hugoblox = data.hugoblox as { ids?: { doi?: unknown } | null } | null | undefined;
  // DECISION:SCOPE — A hugoblox.ids.doi that normalizes to nothing counts as absent, so the top-level doi still applies (#62).
  // Alternative: the key wins over the top-level doi, and that page gets a date-based ID.
  return [hugoblox?.ids?.doi, data.doi].find(holdsDoi);
}

/**
 * Generate a persistent ID for a page without a DOI.
 *
 * @param publicationDate - the page's date; its day since the epoch fills the upper 19 of the ID's 48 bits.
 * @param random - returns a whole number in [0, max); the lower 29 bits. Defaults to crypto's randomInt.
 * @returns the 48 bits encoded in ALPHABET, lowercase.
 * @throws Error naming the date when it is before the epoch or past the 19-bit range of days.
 */
export function generateId(publicationDate: Date, random: (max: number) => number = randomInt): string {
  const days = Math.floor(publicationDate.getTime() / DAY_MS);
  if (Number.isNaN(days)) {
    throw new Error(`Invalid publication date: ${publicationDate}`);
  }
  if (days < 0) {
    throw new Error(`Publication date ${publicationDate.toISOString()} is before the epoch`);
  }
  if (days >= 2 ** DAY_BITS) {
    throw new Error(`Publication date ${publicationDate.toISOString()} is ${days} days after the epoch, past the ${DAY_BITS}-bit range`);
  }
  const bits = (BigInt(days) << BigInt(RANDOM_BITS)) | BigInt(random(2 ** RANDOM_BITS));
  const bytes = Buffer.alloc(6);
  bytes.writeUIntBE(Number(bits), 0, 6);
  return encoder.encode(bytes);
}

interface Purl {
  slug?: string;
  id?: string;
}

/**
 * Give one file a persistent ID, when it qualifies.
 *
 * @param filePath - the file; only `.md` files qualify.
 * @param dryRun - log the ID instead of writing it.
 * @returns true when the file got (or, in a dry run, would get) an ID;
 *   false when it is not Markdown, has no front matter, has no params.purl.slug, or already has a slug or an ID.
 * @throws Error naming the file when its front matter is invalid, its date is missing or invalid,
 *   or the ID cannot be added (scripts/front-matter.ts).
 */
export async function processFile(filePath: string, dryRun: boolean): Promise<boolean> {
  if (!filePath.endsWith('.md')) {
    return false;
  }
  const text = await fs.readFile(filePath, 'utf8');
  try {
    const front = readFrontMatter(text);
    const purl = (front?.data.params as { purl?: Purl } | undefined)?.purl;
    if (!front || !purl?.slug || front.data.slug || purl.id) {
      logger.debug(`${filePath}: skipped, no front matter with params.purl.slug and without slug and params.purl.id`);
      return false;
    }
    const date = new Date(front.data.date as string | Date);
    if (front.data.date === undefined || Number.isNaN(date.getTime())) {
      throw new Error(`Missing or invalid date: date=${JSON.stringify(front.data.date)}`);
    }
    const doi = frontMatterDoi(front.data);
    const id = typeof doi === 'string' ? normalizeDoi(doi) : generateId(date);
    const updated = addPersistentId(text, id);
    if (!dryRun) {
      await fs.writeFile(filePath, updated, 'utf8');
    }
    logger.info(`${filePath} -> id=${id}${dryRun ? ' (dry run)' : ''}`);
    return true;
  } catch (error) {
    throw new Error(`${filePath}: ${error instanceof Error ? error.message : error}`, { cause: error });
  }
}

/** The files under `target`, skipping hidden directories and node_modules. */
async function filesUnder(target: string): Promise<string[]> {
  const stat = await fs.stat(target);
  if (stat.isFile()) {
    return [target];
  }
  if (!stat.isDirectory()) {
    throw new Error(`Path is neither file nor directory: ${target}`);
  }
  const files: string[] = [];
  for (const entry of await fs.readdir(target, { withFileTypes: true })) {
    if (entry.isDirectory() && (entry.name.startsWith('.') || entry.name === 'node_modules')) {
      continue;
    }
    files.push(...(await filesUnder(path.join(target, entry.name))));
  }
  return files;
}

async function main(args: string[]): Promise<void> {
  const dryRun = args.includes('--dry-run');
  const targets = args.filter((arg) => arg !== '--dry-run');
  let processed = 0;
  let skipped = 0;
  for (const target of targets.length > 0 ? targets : ['.']) {
    for (const file of await filesUnder(path.resolve(target))) {
      if (await processFile(file, dryRun)) {
        processed++;
      } else {
        skipped++;
      }
    }
  }
  logger.info(`Completed${dryRun ? ' (dry run)' : ''}: ${processed} processed, ${skipped} skipped`);
}

if (import.meta.url === `file://${process.argv[1]}`) {
  main(process.argv.slice(2)).catch((error) => {
    logger.error(error instanceof Error ? (error.stack ?? error.message) : String(error));
    process.exit(1);
  });
}
