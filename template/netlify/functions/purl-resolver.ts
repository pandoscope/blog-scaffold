import type { Handler, HandlerEvent, HandlerContext } from '@netlify/functions';

interface PurlEntry {
  section: string;
  id: string;
  slug: string;
  originalSlug: string;
}

interface PurlMaps {
  byId: Map<string, PurlEntry>;           // Global ID lookup
  bySectionId: Map<string, PurlEntry>;    // Section + ID lookup
  byOriginalSlug: Map<string, PurlEntry[]>; // Original slug lookup (can have duplicates)
  entries: PurlEntry[];                    // Original array for reference
}

// Module-level cache for PURL mappings
let purlMaps: PurlMaps | null = null;
let cacheTimestamp: number = 0;
const CACHE_TTL = 5 * 60 * 1000; // 5 minutes

/**
 * Builds optimized lookup maps from PURL entries
 */
function buildPurlMaps(entries: PurlEntry[]): PurlMaps {
  const byId = new Map<string, PurlEntry>();
  const bySectionId = new Map<string, PurlEntry>();
  const byOriginalSlug = new Map<string, PurlEntry[]>();

  console.log(`Building maps for ${entries.length} entries`);

  for (const entry of entries) {
    // Global ID lookup
    byId.set(entry.id, entry);

    // Section + ID lookup for faster section-specific searches
    bySectionId.set(`${entry.section}:${entry.id}`, entry);

    // Original slug lookup (can have multiple entries per slug)
    const sectionSlugKey = `${entry.section}:${entry.originalSlug}`;
    const existing = byOriginalSlug.get(sectionSlugKey) || [];
    existing.push(entry);
    byOriginalSlug.set(sectionSlugKey, existing);

    console.log(`Added entry: ${entry.section}/${entry.originalSlug} -> ${entry.id}`);
  }

  console.log(`Built maps: byId=${byId.size}, bySectionId=${bySectionId.size}, byOriginalSlug=${byOriginalSlug.size}`);

  return { byId, bySectionId, byOriginalSlug, entries };
}

/**
 * Loads PURL mappings from the generated JSON file
 */
async function loadPurlMappings(): Promise<PurlMaps> {
  const now = Date.now();

  // Return cached data if still fresh
  if (purlMaps && (now - cacheTimestamp) < CACHE_TTL) {
    return purlMaps;
  }

  const baseUrl = process.env.URL || 'https://example.org';
  const purlMapUrl = process.env.PURL_MAP_URL || `${baseUrl}/purls.json`;

  console.log(`Loading PURL mappings from: ${purlMapUrl}`);

  const response = await fetch(purlMapUrl);

  if (!response.ok) {
    throw new Error(`Failed to fetch PURL mappings: ${response.status} ${response.statusText}`);
  }

  const data = await response.json();

  if (!Array.isArray(data)) {
    throw new Error('PURL mappings must be an array');
  }

  // Validate data structure
  for (const entry of data) {
    if (!entry.section || !entry.id || !entry.slug || !entry.originalSlug) {
      console.warn('Invalid PURL entry found:', entry);
    }
  }

  purlMaps = buildPurlMaps(data);

  // Fallback: Search through entries array if maps are somehow empty
  if (purlMaps.byId.size === 0 || purlMaps.entries.length === 0) {
      throw new Error(`PURL mappings are empty`);
  }

  cacheTimestamp = now;

  console.log(`Loaded ${data.length} PURL mappings with optimized lookup maps`);
  return purlMaps;
}

/**
 * Finds a PURL entry by section and token using optimized maps
 * Token can be an ID, originalSlug, or full slug with ID (separated by --)
 */
function findPurlEntry(section: string, token: string, maps: PurlMaps): PurlEntry | null {
  // Strategy 1: Check if token contains double hyphen and ends with a known ID
  if (token.includes('--')) {
    const parts = token.split('--');
    if (parts.length === 2) {
      const [possibleSlug, possibleId] = parts;

      // Fast lookup by section + ID
      const entry = maps.bySectionId.get(`${section}:${possibleId}`);
      if (entry) {
        console.log(`Found entry by double hyphen ID extraction: ${possibleId} from ${token}`);
        return entry;
      }
    }
  }

  // Strategy 2: Check if entire token is an ID
  const byDirectId = maps.bySectionId.get(`${section}:${token}`);
  if (byDirectId) {
    console.log(`Found entry by direct ID: ${token}`);
    return byDirectId;
  }

  // Strategy 3: Check if token matches an originalSlug exactly
  const sectionSlugKey = `${section}:${token}`;
  const byOriginalSlug = maps.byOriginalSlug.get(sectionSlugKey);
  if (byOriginalSlug) {
    if (byOriginalSlug.length === 1) {
      console.log(`Found entry by original slug: ${token}`);
      return byOriginalSlug[0];
    } else {
      console.warn(`Ambiguous original slug: ${token} matches ${byOriginalSlug.length} entries`);
      return null;
    }
  }

  // Strategy 4: Check if token is a partial/cut-off ID with double hyphen
  if (token.includes('--')) {
    const parts = token.split('--');
    if (parts.length === 2) {
      const [potentialSlug, partialId] = parts;

      // Only try this if the last part looks like it could be a partial ID
      if (partialId.length <= 12 && /^[a-z0-9.-]+$/i.test(partialId)) {
        const slugKey = `${section}:${potentialSlug}`;
        const bySlug = maps.byOriginalSlug.get(slugKey);
        if (bySlug && bySlug.length === 1) {
          console.log(`Found entry by partial ID match: slug="${potentialSlug}", partial="${partialId}"`);
          return bySlug[0];
        }
      }
    }
  }

  console.log(`No entry found for token: ${token} in section: ${section}, in`, JSON.stringify({
    byId: Object.fromEntries(maps.byId),
    bySectionId: Object.fromEntries(maps.bySectionId),
    byOriginalSlug: Object.fromEntries(maps.byOriginalSlug),
    entries: maps.entries
  }));
  return null;
}

/**
 * Builds the canonical URL for a PURL entry
 */
function buildCanonicalUrl(entry: PurlEntry): string {
  return `/${entry.section}/${entry.originalSlug}--${entry.id}/`;
}

/**
 * Checks if the current path is already canonical
 */
function isCanonicalPath(path: string, canonicalPath: string): boolean {
  // Handle both with and without trailing slash
  const normalizedPath = path.endsWith('/') ? path : path + '/';
  return normalizedPath === canonicalPath;
}

/**
 * Main Netlify function handler
 */
export const handler: Handler = async (event: HandlerEvent, context: HandlerContext) => {
  const startTime = Date.now();

  try {
    // Load PURL mappings
    const maps = await loadPurlMappings();

    const path = event.path;
    console.log(`Processing request: ${path}`);

    // Parse the path to extract section and token
    const pathMatch = /^\/([^\/]+)\/([^\/]+)\/?$/.exec(path);

    if (!pathMatch) {
      console.log(`Invalid path format: ${path}`);
      return {
        statusCode: 404,
        headers: {
          'Content-Type': 'text/plain'
        },
        body: 'Not found'
      };
    }

    const [, section, token] = pathMatch;

    // Find the corresponding PURL entry
    const entry = findPurlEntry(section, token, maps);

    if (!entry) {
      console.log(`No PURL entry found for section: ${section}, token: ${token}`);
      return {
        statusCode: 404,
        headers: {
          'Content-Type': 'text/plain'
        },
        body: 'Not found'
      };
    }

    const canonicalUrl = buildCanonicalUrl(entry);

    // If already canonical, return 200 to let static files serve
    if (isCanonicalPath(path, canonicalUrl)) {
      console.log(`Canonical path accessed: ${path}`);
      return {
        statusCode: 200,
        headers: {
          'Cache-Control': 'public, max-age=3600'
        }
      };
    }

    // Redirect to canonical URL
    console.log(`Redirecting ${path} -> ${canonicalUrl}`);

    const processingTime = Date.now() - startTime;
    console.log(`Request processed in ${processingTime}ms`);

    return {
      statusCode: 301,
      headers: {
        'Location': canonicalUrl,
        'Cache-Control': 'public, max-age=3600',
        'X-Processing-Time': `${processingTime}ms`
      }
    };

  } catch (error) {
    const processingTime = Date.now() - startTime;

    console.error('PURL resolver error:', {
      error: error instanceof Error ? error.message : error,
      path: event.path,
      processingTime: `${processingTime}ms`,
      userAgent: event.headers['user-agent'],
      timestamp: new Date().toISOString()
    });

    return {
      statusCode: 500,
      headers: {
        'Content-Type': 'text/plain',
        'Cache-Control': 'no-cache'
      },
      body: 'Internal server error'
    };
  }
};
