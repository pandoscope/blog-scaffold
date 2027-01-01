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

Each page with a persistent ID keeps its URL working after its slug changes:
on any static host through a static redirect page per ID and the 404 page,
and on Netlify through a 301.

A page's URL is `/<section>/<slug>--<id>/`.
The ID is the page's normalized DOI, or a date-based ID with random bits.

## Components

1. **ID generation** (`scripts/generate-ids.ts`, on `scripts/front-matter.ts`)
2. **The resolver** (`assets/js/purl/resolve.ts`): maps a request path to the page it names.
   Every adapter below imports it, and so do the tests.
3. **The map** (`purls.json`, written by `mounts/home.purlmap.json.tmpl` at the publish root)
4. **A static redirect page per ID** at `<parent path><id>/`, written by `layouts/_partials/purl/publish-id-pages.html`
5. **The 404 page** (`layouts/_partials/hooks/head-end/purl-heal.html`):
   carries the map and `assets/js/purl/heal-page.ts`, which sends a stale URL on in the browser.
   With the default language in a subdirectory, `layouts/home.notfound.html` writes that language's page to the publish root too.
6. **The Netlify function** (`netlify/functions/purl-resolver.ts`, on `netlify/purl-handler.ts`):
   answers a stale URL with a 301, from the `purls.json` of its own build.
7. **The Netlify rules** (`_redirects`, written by `layouts/index.redirects`):
   a forced 301 per ID, and a rewrite of each parent path to the function.
8. **The build validation** (`scripts/validate-build.ts`), run by every Netlify build.

## Usage

### Generate IDs for New Content

Give the page a `params.purl.slug` and no `slug`, then:

```bash
# Process all Markdown files under the current directory
npm run generate-ids

# Process specific files or directories
npm run generate-ids -- content/posts/new-post/index.md content/projects

# Dry run: log the IDs without writing them
npm run generate-ids -- --dry-run content/posts

# Log levels: DEBUG, INFO (default), WARN, ERROR
LOG_LEVEL=DEBUG npm run generate-ids
```

The script adds two lines, `params.purl.id` and `slug`, and leaves every other line as it was.
It reads YAML (`---`), TOML (`+++`) and JSON front matter, with LF or CRLF line ends.
**For publications with DOIs**, the normalized DOI is the ID.
The DOI is `hugoblox.ids.doi`, or the top-level `doi` where that key is absent or holds no DOI.
A value that normalizes to nothing, such as `""` or `-`, is no DOI:
a page with no other DOI gets a date-based ID.

```yaml
---
slug: "original-slug--10.5555-example.12345678"
title: "Research Paper Title"
hugoblox:
  ids:
    doi: "10.5555/EXAMPLE.12345678"
params:
  purl:
    id: "10.5555-example.12345678"  # Normalized DOI (dots kept, other characters a hyphen)
    slug: "original-slug"
---
```

**For content without a DOI**, the ID is 48 bits: 19 for the day since the epoch, 29 random bits from `crypto`,
spelled in a lowercase alphabet without look-alikes:

```yaml
---
slug: "original-slug--72fzmb82r"
title: "Blog Post Title"
params:
  purl:
    id: "72fzmb82r"
    slug: "original-slug"
---
```

### Build and Deploy

```bash
# Build the site, then check its self-healing links
npm run build

# The map
cat public/purls.json
```

## URL Patterns

A path names a page under the page's own parent path, so a base URL with a path and a language prefix need nothing more.
Tokens match in any case.

1. **Canonical**: `/blog/original-slug--ID/` serves the page
2. **ID only**: `/blog/ID/` redirects to the canonical URL
3. **Changed slug**: `/blog/old-slug--ID/` redirects; the ID follows the last `--`, so a slug may contain `--`
4. **Human slug**: `/blog/original-slug/` redirects, when no other page under `/blog/` has that slug
5. **Truncated ID**: `/blog/original-slug--PART/` redirects, when PART is 4 or more characters and the start of exactly one ID
6. **Old route**: a path below the route a section had before its permalink moved it,
   the path of its content folder such as `/posts/`, `/series/` or `/articles/`,
   redirects as the same path below the new route would, such as `/posts/ID/` to the canonical URL;
   a path there that names no page with an ID, such as a list, a feed or a series, moves to the same path below the new route;
   the glossary of a docs source, `/docs/<name>/glossary/`, is the old route of the one glossary at `/docs/glossary/`,
   so `/docs/<name>/glossary/pando/` moves to `/docs/glossary/pando/`

A wrong ID after `--` does not redirect, even when the slug before it is right.
The map lists each old route and its new route under `moves`.

## How a Stale URL Heals

- **Any static host**: an ID-only URL reaches its static redirect page.
  Any other stale URL gets the 404 page, whose script resolves it and replaces the location, keeping the query and the fragment.
- **Netlify**: an ID-only URL gets a forced 301.
  A path under a parent path with persistent IDs or under an old route, and without a file, reaches the function,
  which answers a 301 to the canonical URL, or a 404.
  The function imports the `purls.json` of its own build when Netlify bundles it after the build command,
  so it fetches nothing, and a deploy preview answers from its own map.

## Testing

```bash
# The tests of the resolver, its adapters, generate-ids and the validation
npm test

# Check a build's self-healing links (default: public content)
npm run validate-build
```

The validation fails the build when a content file's ID is missing from `purls.json`
(unless the page is a draft, scheduled or expired, and the build left it out),
when an entry lacks its canonical page or its ID page,
when the resolver does not heal an entry's stale paths or an old route,
when a 404 page lacks the map, or when `_redirects` lacks a rule.
It reads which pages the build left out from `HUGO_BUILDDRAFTS`, `HUGO_BUILDFUTURE` and `HUGO_BUILDEXPIRED`, as Hugo does,
so a build that includes drafts, future or expired pages sets the variable, not the flag:
the deploy preview of `netlify.toml` sets `HUGO_BUILDFUTURE`.
