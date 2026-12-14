#!/usr/bin/env node
/**
 * Test script for Netlify PURL resolver function
 * Simulates the function locally to debug issues
 */

import { promises as fs } from 'fs';
import path from 'path';

// Import the function handler (we'll need to mock the environment)
const mockEvent = (path: string) => ({
  path,
  headers: { 'user-agent': 'test-agent' },
  httpMethod: 'GET',
  isBase64Encoded: false,
  body: null,
  queryStringParameters: null,
  multiValueQueryStringParameters: null,
  pathParameters: null,
  stageVariables: null,
  requestContext: {
    requestId: 'test',
    stage: 'test',
    resourcePath: path,
    httpMethod: 'GET'
  }
});

// Copy the essential function logic for local testing
interface PurlEntry {
  section: string;
  id: string;
  slug: string;
  originalSlug: string;
}

interface PurlMaps {
  byId: Map<string, PurlEntry>;
  bySectionId: Map<string, PurlEntry>;
  byOriginalSlug: Map<string, PurlEntry[]>;
  entries: PurlEntry[];
}

function buildPurlMaps(entries: PurlEntry[]): PurlMaps {
  const byId = new Map<string, PurlEntry>();
  const bySectionId = new Map<string, PurlEntry>();
  const byOriginalSlug = new Map<string, PurlEntry[]>();

  for (const entry of entries) {
    byId.set(entry.id, entry);
    bySectionId.set(`${entry.section}:${entry.id}`, entry);

    const sectionSlugKey = `${entry.section}:${entry.originalSlug}`;
    const existing = byOriginalSlug.get(sectionSlugKey) || [];
    existing.push(entry);
    byOriginalSlug.set(sectionSlugKey, existing);
  }

  return { byId, bySectionId, byOriginalSlug, entries };
}

function findPurlEntry(section: string, token: string, maps: PurlMaps): PurlEntry | null {
  // Strategy 1: Check if token contains double hyphen and ends with a known ID
  if (token.includes('--')) {
    const parts = token.split('--');
    if (parts.length === 2) {
      const [possibleSlug, possibleId] = parts;

      const entry = maps.bySectionId.get(`${section}:${possibleId}`);
      if (entry) {
        console.log(`✓ Found entry by double hyphen ID extraction: ${possibleId} from ${token}`);
        return entry;
      }
    }
  }

  // Strategy 2: Check if entire token is an ID
  const byDirectId = maps.bySectionId.get(`${section}:${token}`);
  if (byDirectId) {
    console.log(`✓ Found entry by direct ID: ${token}`);
    return byDirectId;
  }

  // Strategy 3: Check if token matches an originalSlug exactly
  const sectionSlugKey = `${section}:${token}`;
  const byOriginalSlug = maps.byOriginalSlug.get(sectionSlugKey);
  if (byOriginalSlug) {
    if (byOriginalSlug.length === 1) {
      console.log(`✓ Found entry by original slug: ${token}`);
      return byOriginalSlug[0];
    } else {
      console.warn(`⚠️ Ambiguous original slug: ${token} matches ${byOriginalSlug.length} entries`);
      return null;
    }
  }

  // Strategy 4: Check if token is a partial/cut-off ID with double hyphen
  if (token.includes('--')) {
    const parts = token.split('--');
    if (parts.length === 2) {
      const [potentialSlug, partialId] = parts;

      if (partialId.length <= 12 && /^[a-z0-9.-]+$/i.test(partialId)) {
        const slugKey = `${section}:${potentialSlug}`;
        const bySlug = maps.byOriginalSlug.get(slugKey);
        if (bySlug && bySlug.length === 1) {
          console.log(`✓ Found entry by partial ID match: slug="${potentialSlug}", partial="${partialId}"`);
          return bySlug[0];
        }
      }
    }
  }

  console.log(`❌ No entry found for token: ${token} in section: ${section}`);
  return null;
}

function buildCanonicalUrl(entry: PurlEntry): string {
  return `/${entry.section}/${entry.originalSlug}--${entry.id}/`;
}

async function testPurlResolver() {
  console.log('🧪 Testing PURL Resolver Function\n');

  try {
    // Load purls.json
    const purlsPath = path.join('public', 'purls.json');
    const content = await fs.readFile(purlsPath, 'utf8');
    const entries: PurlEntry[] = JSON.parse(content);

    console.log(`Loaded ${entries.length} PURL entries:`);
    entries.forEach(entry => {
      console.log(`  - ${entry.section}/${entry.originalSlug} -> ${entry.id}`);
    });
    console.log('');

    // Build optimized maps
    const maps = buildPurlMaps(entries);
    console.log('Built optimized lookup maps:');
    console.log(`  - byId: ${maps.byId.size} entries`);
    console.log(`  - bySectionId: ${maps.bySectionId.size} entries`);
    console.log(`  - byOriginalSlug: ${maps.byOriginalSlug.size} entries`);
    console.log('');

    // Test various URL patterns
    const testCases = [
      // Canonical URLs with double hyphen (should return 200)
      '/posts/example-post--5XaBcDeFgHj/',
      '/posts/test-post-manual-slug--5XkMnPqRsTu/',
      '/posts/second-example-post--bcdfghj0kmnp/',
      '/publications/example-thesis-2013--10.5555-example.12345678/',

      // ID only (should redirect)
      '/posts/5XaBcDeFgHj/',
      '/posts/5XkMnPqRsTu/',
      '/posts/bcdfghj0kmnp/',
      '/publications/10.5555-example.12345678/',

      // Original slug only (should redirect)
      '/posts/example-post/',
      '/posts/test-post-manual-slug/',
      '/posts/second-example-post/',
      '/publications/example-thesis-2013/',

      // Wrong slug with correct ID (should redirect)
      '/posts/wrong-slug--5XaBcDeFgHj/',
      '/posts/another-wrong-slug--5XkMnPqRsTu/',
      '/posts/wrong--bcdfghj0kmnp/',
      '/publications/wrong-title--10.5555-example.12345678/',

      // Partial/cut-off IDs with double hyphen (should redirect)
      '/posts/example-post--5XaB/',
      '/posts/example-post--5XaBcDeF/',
      '/posts/second-example-post--bcdf/',
      '/posts/test-post-manual-slug--5XkM/',
      '/publications/example-thesis-2013--10.5555/',

      // Non-existent (should 404)
      '/posts/nonexistent/',
      '/posts/invalid-id-123/',
      '/posts/example-post--wrongid/',
      '/publications/fake-paper--invalid-doi/',

      // Invalid path format
      '/posts/',
      '/invalid/path/structure/',
    ];

    console.log('Testing URL patterns:\n');

    for (const testPath of testCases) {
      console.log(`Testing: ${testPath}`);

      // Parse path
      const pathMatch = /^\/([^\/]+)\/([^\/]+)\/?$/.exec(testPath);

      if (!pathMatch) {
        console.log(`  ❌ Invalid path format\n`);
        continue;
      }

      const [, section, token] = pathMatch;

      // Find entry
      const entry = findPurlEntry(section, token, maps);

      if (!entry) {
        console.log(`  → 404 Not Found\n`);
        continue;
      }

      const canonicalUrl = buildCanonicalUrl(entry);
      const normalizedPath = testPath.endsWith('/') ? testPath : testPath + '/';

      if (normalizedPath === canonicalUrl) {
        console.log(`  → 200 OK (canonical path)\n`);
      } else {
        console.log(`  → 301 Redirect to ${canonicalUrl}\n`);
      }
    }

    console.log('✅ All tests completed successfully!');

  } catch (error) {
    console.error('❌ Test failed:', error);
    process.exit(1);
  }
}

// Execute if this file is run directly
if (import.meta.url === `file://${process.argv[1]}`) {
  testPurlResolver();
}

export { testPurlResolver };
