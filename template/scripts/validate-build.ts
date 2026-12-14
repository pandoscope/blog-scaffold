#!/usr/bin/env node
/**
 * Build validation script for PURL system
 *
 * This script validates that:
 * 1. purls.json exists and is valid
 * 2. All expected PURL entries are present
 * 3. PURL resolver function logic works correctly
 * 4. No duplicate IDs exist
 *
 * Called during build process - exits with code 1 if validation fails
 */

import { promises as fs } from 'fs';
import path from 'path';
import { testPurlResolver } from './test-netlify-function.js';

interface PurlEntry {
  section: string;
  id: string;
  slug: string;
  originalSlug: string;
}

interface ValidationResult {
  success: boolean;
  errors: string[];
  warnings: string[];
}

/**
 * Validates purls.json file exists and has valid structure
 */
async function validatePurlsJson(): Promise<ValidationResult> {
  const result: ValidationResult = { success: true, errors: [], warnings: [] };

  try {
    const purlsPath = path.join('public', 'purls.json');

    // Check file exists
    try {
      await fs.access(purlsPath);
    } catch {
      result.success = false;
      result.errors.push('purls.json file not found in public/ directory');
      return result;
    }

    // Parse and validate JSON
    const content = await fs.readFile(purlsPath, 'utf8');
    let data: any;

    try {
      data = JSON.parse(content);
    } catch (error) {
      result.success = false;
      result.errors.push(`purls.json contains invalid JSON: ${error instanceof Error ? error.message : error}`);
      return result;
    }

    // Validate structure
    if (!Array.isArray(data)) {
      result.success = false;
      result.errors.push('purls.json must contain an array');
      return result;
    }

    if (data.length === 0) {
      result.warnings.push('purls.json is empty - no PURL entries found');
      return result;
    }

    // Validate each entry
    const seenIds = new Set<string>();
    const seenSlugs = new Set<string>();

    for (let i = 0; i < data.length; i++) {
      const entry = data[i];
      const prefix = `Entry ${i + 1}`;

      // Required fields
      const requiredFields = ['section', 'id', 'slug', 'originalSlug'];
      for (const field of requiredFields) {
        if (!entry[field]) {
          result.errors.push(`${prefix}: Missing required field '${field}'`);
          result.success = false;
        }
      }

      if (!result.success) continue; // Skip further validation if required fields missing

      // Validate ID format (alphanumeric + underscore/hyphen/dot, warn if not lowercase)
      if (!/^[a-zA-Z0-9._-]+$/.test(entry.id)) {
        result.errors.push(`${prefix}: ID '${entry.id}' contains invalid characters (should be alphanumeric, underscore, hyphen, or dot only)`);
        result.success = false;
      } else if (!/^[a-z0-9._-]+$/.test(entry.id)) {
        // Has uppercase letters - warn but don't fail (transition period)
        result.warnings.push(`${prefix}: ID '${entry.id}' contains uppercase letters (new IDs should be lowercase-only for consistency)`);
      }

      // Check for duplicate IDs
      if (seenIds.has(entry.id)) {
        result.errors.push(`${prefix}: Duplicate ID '${entry.id}' found`);
        result.success = false;
      } else {
        seenIds.add(entry.id);
      }

      // Check slug format (should end with --<id>)
      if (!entry.slug.endsWith(`--${entry.id}`)) {
        result.errors.push(`${prefix}: Slug '${entry.slug}' should end with '--${entry.id}'`);
        result.success = false;
      }

      // Check for duplicate slugs
      const slugKey = `${entry.section}:${entry.slug}`;
      if (seenSlugs.has(slugKey)) {
        result.errors.push(`${prefix}: Duplicate slug '${entry.slug}' in section '${entry.section}'`);
        result.success = false;
      } else {
        seenSlugs.add(slugKey);
      }
    }

    console.log(`✅ Validated ${data.length} PURL entries`);

  } catch (error) {
    result.success = false;
    result.errors.push(`Unexpected error validating purls.json: ${error instanceof Error ? error.message : error}`);
  }

  return result;
}

/**
 * Validates that content files with PURL data have corresponding entries
 */
async function validateContentMappings(): Promise<ValidationResult> {
  const result: ValidationResult = { success: true, errors: [], warnings: [] };

  try {
    // Load purls.json
    const purlsPath = path.join('public', 'purls.json');
    const content = await fs.readFile(purlsPath, 'utf8');
    const purlData: PurlEntry[] = JSON.parse(content);

    // Find all markdown files with PURL data
    const contentFiles = await findMarkdownFilesWithPurls('content');

    console.log(`Found ${contentFiles.length} content files with PURL data`);
    console.log(`Found ${purlData.length} entries in purls.json`);

    // Check that each content file has a corresponding PURL entry
    for (const file of contentFiles) {
      const fileContent = await fs.readFile(file, 'utf8');
      // Get frontmatter
      const frontmatter = fileContent.split('---')[1];
      const match = /purl:\s*\n\s+id:\s*['"]*([^'"]*)['"]*\s*\n\s+slug:\s*['"]*([^'"]*)['"]*/.exec(frontmatter);

      if (match) {
        const [, id, originalSlug] = match;
        const found = purlData.find(entry => entry.id === id && entry.originalSlug === originalSlug);

        if (!found) {
          result.errors.push(`Content file ${file} has PURL data (id: ${id}, slug: ${originalSlug}) but no corresponding entry in purls.json`);
          result.success = false;
        }
      }
    }

    // Check that each PURL entry has a corresponding content file
    // This is less critical as some entries might be from deleted content
    const orphanedEntries = purlData.filter(entry => {
      return !contentFiles.some(file => {
        try {
          const fileContent = require('fs').readFileSync(file, 'utf8');
          return fileContent.includes(`id: "${entry.id}"`) || fileContent.includes(`id: ${entry.id}`);
        } catch {
          return false;
        }
      });
    });

    if (orphanedEntries.length > 0) {
      result.warnings.push(`Found ${orphanedEntries.length} PURL entries without corresponding content files (this may be normal for deleted content)`);
    }

  } catch (error) {
    result.success = false;
    result.errors.push(`Error validating content mappings: ${error instanceof Error ? error.message : error}`);
  }

  return result;
}

/**
 * Finds all markdown files that contain PURL data
 */
async function findMarkdownFilesWithPurls(dir: string): Promise<string[]> {
  const files: string[] = [];

  try {
    const entries = await fs.readdir(dir, { withFileTypes: true });

    for (const entry of entries) {
      const fullPath = path.join(dir, entry.name);

      if (entry.isDirectory()) {
        if (!entry.name.startsWith('.')) {
          files.push(...await findMarkdownFilesWithPurls(fullPath));
        }
      } else if (entry.isFile() && entry.name.endsWith('.md')) {
        try {
          const content = await fs.readFile(fullPath, 'utf8');
          if (/purl:\s*\n\s+id:\s*/.test(content)) {
            files.push(fullPath);
          }
        } catch {
          // Skip files that can't be read
        }
      }
    }
  } catch {
    // Skip directories that can't be read
  }

  return files;
}

/**
 * Check a build of the site for the self-healing links.
 *
 * @param publicDir - the build, Hugo's publish directory.
 * @param contentDir - the content the build was made from.
 * @returns one message per problem found, each naming the file or entry and the values involved; empty when the build is sound.
 * @throws Error when purls.json is missing or is not JSON.
 */
export async function findBuildErrors(publicDir: string, contentDir: string): Promise<string[]> {
  throw new Error(`findBuildErrors is not implemented: publicDir=${publicDir} contentDir=${contentDir}`);
}

/**
 * Main validation function
 */
async function validateBuild(): Promise<void> {
  console.log('🔍 Starting PURL system build validation...\n');

  let allSuccess = true;
  const allErrors: string[] = [];
  const allWarnings: string[] = [];

  // 1. Validate purls.json
  console.log('1. Validating purls.json...');
  const purlsResult = await validatePurlsJson();
  if (!purlsResult.success) {
    allSuccess = false;
    allErrors.push(...purlsResult.errors);
  }
  allWarnings.push(...purlsResult.warnings);

  // 2. Validate content mappings
  if (purlsResult.success) {
    console.log('\n2. Validating content mappings...');
    const mappingsResult = await validateContentMappings();
    if (!mappingsResult.success) {
      allSuccess = false;
      allErrors.push(...mappingsResult.errors);
    }
    allWarnings.push(...mappingsResult.warnings);
  }

  // 3. Test resolver function logic
  if (allSuccess) {
    console.log('\n3. Testing PURL resolver logic...');
    try {
      // Import and run the test function (it throws on errors)
      await testPurlResolver();
    } catch (error) {
      allSuccess = false;
      allErrors.push(`PURL resolver test failed: ${error instanceof Error ? error.message : error}`);
    }
  }

  // Report results
  console.log('\n' + '='.repeat(50));

  if (allWarnings.length > 0) {
    console.log('⚠️  Warnings:');
    allWarnings.forEach(warning => console.log(`   - ${warning}`));
    console.log('');
  }

  if (allSuccess) {
    console.log('✅ Build validation passed! PURL system is ready for deployment.');
    process.exit(0);
  } else {
    console.log('❌ Build validation failed! The following errors must be fixed:');
    allErrors.forEach(error => console.log(`   - ${error}`));
    console.log('\n💡 Fix these issues and rebuild before deploying.');
    process.exit(1);
  }
}

// Run validation if called directly
if (require.main === module) {
  validateBuild().catch(error => {
    console.error('💥 Validation script crashed:', error);
    process.exit(1);
  });
}

export { validateBuild, validatePurlsJson, validateContentMappings };
