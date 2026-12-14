---
title: PURL System Documentation
date: "2025-07-25"
params:
  purl:
    slug: permanent-url-system-documentation
    id: 7a2b3c4d5
draft: true
slug: permanent-url-system-documentation--7a2b3c4d5
---

This implementation provides permanent, self-healing URLs for Hugo posts and projects using DOI normalization or date-based IDs + random bits encoded with NanoID alphabet.

## Components

1. **ID Generation Script** (`scripts/generate-ids.ts`)
2. **Hugo Configuration** (output formats in `config/_default/hugo.yaml`)
3. **Hugo Template** (`mounts/index.purlmap.json.tmpl`, mounted as `layouts/index.purlmap.json`)
4. **Netlify Function** (`netlify/functions/purl-resolver.ts`)
5. **Netlify Configuration** (`netlify.toml`)

## Usage

### Generate IDs for New Content

```bash
# Process all markdown files without existing slug fields
npm run generate-ids .

# Process specific files or directories
npm run generate-ids content/posts/new-post/index.md
npm run generate-ids content/posts

# Dry run to see what would be changed
npm run generate-ids -- --dry-run content/posts

# Quiet mode (errors only)
LOG_LEVEL=ERROR npm run generate-ids

# Debug mode (everything)
LOG_LEVEL=DEBUG npm run generate-ids

# Default (info and above)
npm run generate-ids
```

### Content Structure

The script adds PURL fields to frontmatter. **For publications with DOIs**, the normalized DOI is used as the ID:

```yaml
---
title: "Research Paper Title"
doi: "10.5555/EXAMPLE.12345678"
params:
  purl:
    id: "10.5555-example.12345678"  # Normalized DOI (dots preserved, slashes→hyphens)
    slug: "original-slug"
slug: "original-slug--10.5555-example.12345678"  # Double hyphen separator
# ... other frontmatter
---
```

**For content without DOIs**, a generated ID is used:

```yaml
---
title: "Blog Post Title"
params:
  purl:
    id: "5XaBcDeFgHj"
    slug: "original-slug"
slug: "original-slug--5XaBcDeFgHj"
# ... other frontmatter
---
```

### Build and Deploy

```bash
# Build site with PURL mappings
hugo --gc --minify

# Check generated mappings
cat public/purls.json

# Deploy to Netlify (purls.json and function will be deployed)
```

## URL Patterns

The system supports these URL patterns:

1. **Canonical**: `/posts/original-slug--ID/` → serves directly
2. **Broken slug**: `/posts/wrong-slug--ID/` → redirects to canonical
3. **ID only**: `/posts/ID/` → redirects to canonical
4. **Human slug**: `/posts/original-slug/` → redirects to canonical (if unique)
5. **Partial ID**: `/posts/original-slug--PARTIAL/` → redirects to canonical (cut-off URLs)

## Testing

```bash
# Run validation tests
npx tsx scripts/test-purl-system.ts

# Test Netlify function logic locally (includes partial ID tests)
npx tsx scripts/test-netlify-function.ts

# Test ID generation in dry-run mode
npm run generate-ids -- --dry-run .

# Validate entire PURL system (fails build if broken)
npm run validate-build

# Full build with validation
npm run build
```

## File Processing Rules

- Only processes `.md` files
- Only processes files WITH existing `params.purl.slug:` field
- Only processes files WITHOUT existing `slug:` field
- Uses manually specified `params.purl.slug` value (no path derivation)
- Generates lowercase-only IDs to avoid case-sensitivity issues
- Idempotent: safe to run multiple times
- Fails fast on errors (designed for expert users)
- Uses proper YAML library for frontmatter manipulation

## Deployment Notes

- Netlify function uses optimized Map-based lookups (O(1) performance)
- Static files (canonical URLs) are served directly
- Function only executes for non-canonical URLs
- 5-minute cache TTL for PURL mappings
- Graceful error handling with proper logging
- Multiple lookup strategies: ID extraction, direct ID, original slug, partial ID matching
- **Build validation ensures deployments fail if PURL system is broken**
- Automatic validation runs during Netlify builds

## Architecture

1. Static site generator creates content with PURL IDs
2. Hugo build generates JSON mapping file
3. Netlify function loads mappings and resolves URLs
4. Users can access content via any supported URL pattern
5. All non-canonical URLs redirect to canonical form

This ensures permanent URLs that survive content reorganization and slug changes.
