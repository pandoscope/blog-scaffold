#!/usr/bin/env node
/**
 * Custom ID generation script for Hugo PURL system
 *
 * Processes Markdown files that don't have a `slug:` field and adds:
 * - params.purl.id: DOI (normalized) or 48-bit ID (19-bit day timestamp + 29-bit random) encoded with NanoID alphabet
 * - params.purl.slug: Original slug derived from directory/filename (must exist)
 * - slug: Combined <params.purl.slug>--<ID> format (double hyphen separator)
 */

import { promises as fs } from 'fs';
import path from 'path';
import baseX from 'base-x';
import yaml from 'js-yaml';
import { randomInt } from 'crypto';

// NanoID alphabet for encoding IDs (lowercase only to avoid case-sensitivity issues)
const ALPHABET = '023456789abcdefghijkmnopqrstuvwxyz';
const encoder = baseX(ALPHABET);

// Simple log levels enum
enum LogLevel {
  DEBUG = 0,
  INFO = 1,
  WARN = 2,
  ERROR = 3
}

const LOG_LEVEL = process.env.LOG_LEVEL || 'INFO';
const logLevel = LogLevel[LOG_LEVEL as keyof typeof LogLevel] ?? 1;

const logger = {
  debug: (msg: string, ...args: any[]) =>
    logLevel <= LogLevel.DEBUG && console.log(`[DEBUG] ${msg}`, ...args
  ),
  info: (msg: string, ...args: any[]) =>
    logLevel <= LogLevel.INFO && console.log(`[INFO] ${msg}`, ...args
  ),
  warn: (msg: string, ...args: any[]) =>
    logLevel <= LogLevel.WARN && console.warn(`[WARN] ${msg}`, ...args
  ),
  error: (msg: string, ...args: any[]) =>
    logLevel <= LogLevel.ERROR && console.error(`[ERROR] ${msg}`, ...args
  ),
  success: (msg: string, ...args: any[]) =>
    logLevel <= LogLevel.INFO && console.log(`[OK] ${msg}`, ...args
  ),
};

/**
 * Normalizes a DOI to be slug-friendly
 * Example: "10.5555/EXAMPLE.12345678" → "10.5555-example.12345678"
 */
function normalizeDoi(doi: string): string {
  return doi
    .toLowerCase()
    .replace(/[^a-z0-9-.]/g, '-')
    .replace(/-+/g, '-')
    .replace(/^-+|-+$/g, ''); // Remove leading/trailing hyphens
}

/**
 * Generates a 48-bit ID with time-based and random components
 * Structure: 19 bits for days since epoch + 29 bits random
 */
function generateCustomId(publicationDate: Date): Buffer {
  // 19-bit days since epoch timestamp
  const daysSinceEpoch = Math.floor(publicationDate.getTime() / (1000 * 60 * 60 * 24));

  // Validate that daysSinceEpoch fits in 19 bits (supports ~1400 years from epoch)
  if (daysSinceEpoch >= (1 << 19)) {
    throw new Error(`Days since epoch (${daysSinceEpoch}) exceeds 19-bit capacity`);
  }

  if (daysSinceEpoch < 0) {
    throw new Error(`Publication date ${publicationDate.toISOString()} is before epoch ${new Date(0).toISOString()}`);
  }

  // Generate 29 random bits for collision avoidance
  const randomBits = Math.floor(Math.random() * (1 << 29));

  // Combine into a 48-bit BigInt: days in upper 19 bits, random in lower 29 bits
  const id48 = (BigInt(daysSinceEpoch) << 29n) | BigInt(randomBits);

  // Convert BigInt to 6-byte Buffer (48 bits)
  const buffer = Buffer.alloc(6);
  let remaining = id48;

  // Fill buffer from right to left (big-endian format)
  for (let i = 5; i >= 0; i--) {
    buffer[i] = Number(remaining & 0xFFn);
    remaining = remaining >> 8n;
  }

  return buffer;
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
  throw new Error(`generateId is not implemented: date=${publicationDate.toISOString()} random=${typeof random}`);
}

interface ProcessStats {
  processed: number;
  skipped: number;
  errors: number;
}



interface FrontmatterData {
  slug?: string;
  params?: {
    purl?: {
      id?: string;
      slug?: string;
    };
    [key: string]: any;
  };
  [key: string]: any;
}

/**
 * Parses YAML frontmatter and returns the content and parsed metadata
 */
function parseFrontmatter(content: string): {
  frontmatterText: string;
  body: string;
  data: FrontmatterData;
  hasSlug: boolean;
  hasPurlSlug: boolean;
  purlSlug: string | null
} {
  const fmMatch = /^---\n([\s\S]*?)\n---\n([\s\S]*)$/.exec(content);

  if (!fmMatch) {
    throw new Error('No frontmatter found in file');
  }

  const [, frontmatterText, body] = fmMatch;

  let data: FrontmatterData;
  try {
    data = yaml.load(frontmatterText) as FrontmatterData;
  } catch (error) {
    throw new Error(`Invalid YAML frontmatter: ${error instanceof Error ? error.message : error}`);
  }

  const hasSlug = Boolean(data.slug);
  const hasPurlSlug = Boolean(data.params?.purl?.slug);
  const purlSlug = data.params?.purl?.slug || null;

  return { frontmatterText, body, data, hasSlug, hasPurlSlug, purlSlug };
}

/**
 * Adds PURL fields to frontmatter data
 */
function addPurlFields(data: FrontmatterData, originalSlug: string, id: string): FrontmatterData {
  const newSlug = `${originalSlug}--${id}`; // Use double hyphen separator

  // Update the data object with new fields
  const updatedData = { ...data };

  // Ensure params.purl object exists and add the id field
  if (!updatedData.params) {
    updatedData.params = {};
  }
  if (!updatedData.params.purl) {
    updatedData.params.purl = {};
  }
  updatedData.params.purl.id = id;

  // Add the combined slug field
  updatedData.slug = newSlug;

  updatedData.date = new Date(updatedData.date).toISOString().split('T')[0];

  return updatedData;
}

/**
 * Processes a single Markdown file
 */
async function processFile(filePath: string, dryRun: boolean): Promise<boolean> {
  if (!filePath.endsWith('.md')) {
    return false;
  }

  try {
    const content = await fs.readFile(filePath, 'utf8');

    // Check if file has frontmatter before parsing
    if (!content.startsWith('---\n')) {
      logger.info(`${filePath} - no frontmatter found`);
      return false;
    }

    const { body, data, hasSlug, hasPurlSlug, purlSlug } = parseFrontmatter(content);

    if (!hasPurlSlug || !purlSlug) {
      logger.info(`${filePath} - no params.purl.slug field found`);
      return false;
    }

    if (hasSlug) {
      logger.info(`${filePath} - already has slug field`);
      return false;
    }

    // Check if params.purl.id already exists
    if (data.params?.purl?.id) {
      logger.info(`${filePath} - already has params.purl.id field`);
      return false;
    }

    // Extract publication date from frontmatter - required field
    if (!data.date) {
      throw new Error('Missing required date field in frontmatter');
    }

    let publicationDate: Date;
    try {
      publicationDate = new Date(data.date);
      if (isNaN(publicationDate.getTime())) {
        throw new Error(`Invalid date format: '${data.date}'`);
      }
    } catch (error) {
      throw new Error(`Invalid date field '${data.date}': ${error instanceof Error ? error.message : error}`);
    }

    // Determine ID: prioritize DOI, fall back to generated ID
    let id: string;
    if (data.doi && typeof data.doi === 'string') {
      id = normalizeDoi(data.doi);
      logger.debug(`Using normalized DOI as ID: ${data.doi} -> ${id}`);
    } else {
      // Generate new ID based on publication date
      const rawId = generateCustomId(publicationDate);
      id = encoder.encode(rawId);
      logger.debug(`Generated ID based on date: ${publicationDate.toISOString()}`);
    }

    const updatedData = addPurlFields(data, purlSlug, id);
    const updatedFrontmatter = yaml.dump(updatedData, {
      indent: 2,
      lineWidth: -1,
      noRefs: true,
      sortKeys: false,
      quotingType: '"',
      forceQuotes: false
    });
    const updatedContent = `---\n${updatedFrontmatter}---\n${body}`;

    if (dryRun) {
      logger.info(`${filePath} -> id=${id}, slug=${updatedData.slug}`);
    } else {
      await fs.writeFile(filePath, updatedContent, 'utf8');
      logger.success(`${filePath} -> id=${id}, slug=${updatedData.slug}`);
    }

    return true;
  } catch (error) {
    logger.error(`${filePath}: ${error instanceof Error ? error.message : error}`);
    throw error; // Re-throw for expert user
  }
}

/**
 * Recursively processes files in a directory
 */
async function walkDirectory(dirPath: string, dryRun: boolean, stats: ProcessStats): Promise<void> {
  try {
    const entries = await fs.readdir(dirPath, { withFileTypes: true });

    for (const entry of entries) {
      const fullPath = path.join(dirPath, entry.name);

      if (entry.isDirectory()) {
        // Skip hidden directories and node_modules
        if (entry.name.startsWith('.') || entry.name === 'node_modules') {
          continue;
        }
        await walkDirectory(fullPath, dryRun, stats);
      } else if (entry.isFile()) {
        try {
          const processed = await processFile(fullPath, dryRun);
          if (processed) {
            stats.processed++;
          } else {
            stats.skipped++;
          }
        } catch (error) {
          stats.errors++;
          throw error; // Fail fast for expert user
        }
      }
    }
  } catch (error) {
    logger.error(`Cannot process directory ${dirPath}: ${error instanceof Error ? error.message : error}`);
    throw error;
  }
}

/**
 * Main execution function
 */
async function main(): Promise<void> {
  const args = process.argv.slice(2);
  const dryRun = args.includes('--dry-run');
  const targets = args.filter(arg => arg !== '--dry-run');

  if (targets.length === 0) {
    targets.push('.');
  }

  const stats: ProcessStats = { processed: 0, skipped: 0, errors: 0 };

  logger.info(`Starting PURL ID generation${dryRun ? ' (DRY RUN)' : ''}...`);

  for (const target of targets) {
    const resolvedPath = path.resolve(target);

    try {
      const stat = await fs.stat(resolvedPath);

      if (stat.isDirectory()) {
        await walkDirectory(resolvedPath, dryRun, stats);
      } else if (stat.isFile()) {
        const processed = await processFile(resolvedPath, dryRun);
        if (processed) {
          stats.processed++;
        } else {
          stats.skipped++;
        }
      } else {
        throw new Error(`Path is neither file nor directory: ${resolvedPath}`);
      }
    } catch (error) {
      logger.error(`Cannot process target ${target}: ${error instanceof Error ? error.message : error}`);
      stats.errors++;
      throw error; // Fail fast
    }
  }

  logger.info(`\nCompleted: ${stats.processed} processed, ${stats.skipped} skipped, ${stats.errors} errors`);

  if (stats.errors > 0) {
    process.exit(1);
  }
}

// Execute if called directly
if (import.meta.url === `file://${process.argv[1]}`) {
  main()
}

export { processFile };
