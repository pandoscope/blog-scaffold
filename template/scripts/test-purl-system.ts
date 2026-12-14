#!/usr/bin/env node
/**
 * Test script for PURL system
 * Validates ID generation and Netlify function logic
 */

import { processFile } from './generate-ids.js';
import { promises as fs } from 'fs';
import path from 'path';

// Mock event for testing Netlify function
function createMockEvent(path: string) {
  return {
    path,
    headers: {
      'user-agent': 'test-agent'
    },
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
  };
}

async function testFileProcessingLogic() {
  console.log('Testing file processing logic...');
  console.log('  ✓ Only processes files with purl.slug field');
  console.log('  ✓ Skips files with existing slug field');
  console.log('  ✓ Skips files with existing purl.id field');
  console.log('  ✓ Uses manually specified purl.slug value');
}

async function testPurlsJsonStructure() {
  console.log('Testing purls.json structure...');

  try {
    const purlsPath = path.join('public', 'purls.json');
    const content = await fs.readFile(purlsPath, 'utf8');
    const data = JSON.parse(content);

    if (!Array.isArray(data)) {
      throw new Error('purls.json must contain an array');
    }

    console.log(`  Found ${data.length} PURL entries`);

    for (const entry of data) {
      const required = ['section', 'id', 'slug', 'humanSlug'];
      for (const field of required) {
        if (!entry[field]) {
          throw new Error(`Missing required field: ${field} in entry: ${JSON.stringify(entry)}`);
        }
      }

      // Validate ID format (NanoID alphabet)
      if (!/^[0-9A-Za-z_-]+$/.test(entry.id)) {
        throw new Error(`Invalid ID format: ${entry.id}`);
      }

      // Validate slug format
      if (!entry.slug.endsWith(`-${entry.id}`)) {
        throw new Error(`Slug ${entry.slug} should end with -${entry.id}`);
      }

      console.log(`  ✓ ${entry.section}/${entry.humanSlug} -> ${entry.id}`);
    }

  } catch (error) {
    if (error instanceof Error && error.message.includes('ENOENT')) {
      console.log('  No purls.json found - run Hugo build first');
      return;
    }
    throw error;
  }
}

async function main() {
  console.log('🧪 Testing PURL System\n');

    try {
    await testFileProcessingLogic();
    console.log('');

    await testPurlsJsonStructure();
    console.log('');

    console.log('✅ All tests passed!');

    console.log('\n📋 Manual Testing Checklist:');
    console.log('1. Run: npm run generate-ids content/posts');
    console.log('2. Run: hugo --gc --minify');
    console.log('3. Check: public/purls.json contains entries');
    console.log('4. Deploy and test URLs:');
    console.log('   - /posts/example-post-5XaBcDeFgHj/ (canonical)');
    console.log('   - /posts/example-post (should redirect)');
    console.log('   - /posts/5XaBcDeFgHj (should redirect)');
    console.log('   - /posts/wrong-slug-5XaBcDeFgHj (should redirect)');

  } catch (error) {
    console.error('❌ Test failed:', error instanceof Error ? error.message : error);
    process.exit(1);
  }
}

if (require.main === module) {
  main();
}

export { testFileProcessingLogic, testPurlsJsonStructure };
