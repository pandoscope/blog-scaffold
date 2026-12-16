#!/usr/bin/env node
/**
 * Fetch the docs folder of each docs source into docs-sources/<name>/, which Hugo mounts as assets/extdocs/ (#9).
 * Every Netlify build runs it before Hugo.
 *
 * Usage: fetch-docs-sources [<site dir>]   (default: .)
 * Exits 1 with git's output when a fetch fails.
 */

import { spawnSync } from 'node:child_process';
import { existsSync, readFileSync, rmSync, statSync } from 'node:fs';
import path from 'node:path';
import { parse } from 'yaml';

/** What fetchDocsSources did for one source. */
export interface FetchOutcome {
  /** The source's name. */
  name: string;
  /** The folder the source's repository is in, docs-sources/<name>. */
  folder: string;
  /** "cloned" when this run cloned it; "kept" when the folder was there already. */
  action: 'cloned' | 'kept';
}

interface DocsSource {
  name: string;
  repo_url: string;
  branch: string;
  dir: string;
}

// The keys an entry of params.docs.sources needs, and the shape of its name.
// Mirrored pair: layouts/_partials/docs-sources/check.html is the authority, which Hugo runs on every build;
// this copy checks the keys the fetch uses, before git runs. Change both together.
const KEYS = ['name', 'title', 'repo_url', 'branch', 'dir'] as const;
const NAME = /^[a-z0-9][a-z0-9-]*$/;

function readDocs(siteDir: string): { enable?: unknown; sources?: unknown } {
  const file = path.join(siteDir, 'config', '_default', 'params.yaml');
  const params = parse(readFileSync(file, 'utf8')) as { docs?: { enable?: unknown; sources?: unknown } } | null;
  return params?.docs ?? {};
}

function enabled(configured: unknown, env: NodeJS.ProcessEnv): boolean {
  const variable = env.HUGO_PARAMS_DOCS_ENABLE;
  if (variable !== undefined) {
    return variable === 'true';
  }
  return configured === true;
}

function checkSource(entry: unknown): DocsSource {
  const source = (entry ?? {}) as Record<string, unknown>;
  const name = String(source.name ?? '');
  for (const key of KEYS) {
    if (!source[key]) {
      throw new Error(`The docs source "${name}" of params.docs.sources lacks the key ${key}: ${JSON.stringify(source)}`);
    }
  }
  if (!NAME.test(name)) {
    throw new Error(
      `The docs source "${name}" of params.docs.sources has a name that is no URL segment: use lower-case letters, digits and hyphens`,
    );
  }
  return { name, repo_url: String(source.repo_url), branch: String(source.branch), dir: String(source.dir) };
}

function run(git: string, args: string[], source: DocsSource): void {
  const result = spawnSync(git, args, { encoding: 'utf8', stdio: ['ignore', 'pipe', 'pipe'] });
  if (result.error || result.status !== 0) {
    throw new Error(
      `Fetching the docs source "${source.name}" failed: ${git} ${args.join(' ')} exited ${result.status}\n` +
        `${result.stdout ?? ''}${result.stderr ?? ''}${result.error ?? ''}`,
    );
  }
}

function clone(source: DocsSource, folder: string, git: string): void {
  const docsOnly = path.posix.normalize(source.dir) !== '.';
  const cloneArgs = ['clone', '--quiet', '--depth', '1', '--filter=blob:none', '--no-checkout'];
  run(git, [...cloneArgs, '--branch', source.branch, source.repo_url, folder], source);
  if (docsOnly) {
    run(git, ['-C', folder, 'sparse-checkout', 'set', '--no-cone', `/${path.posix.normalize(source.dir)}/`], source);
  }
  run(git, ['-C', folder, 'checkout', '--quiet', source.branch], source);
  const docs = path.join(folder, source.dir);
  if (!existsSync(docs) || !statSync(docs).isDirectory()) {
    throw new Error(`The docs source "${source.name}": the branch ${source.branch} of ${source.repo_url} has no folder ${source.dir}`);
  }
}

/**
 * Fetch the docs folder of each source in params.docs.sources.
 *
 * @param siteDir - the site's root, holding config/_default/params.yaml.
 * @param env - the environment; HUGO_PARAMS_DOCS_ENABLE overrides docs.enable, as it does for Hugo.
 * @param git - the git binary.
 * @returns one outcome per source, in the order of the configuration; none while the docs section is off.
 * @throws Error naming the source when an entry lacks a key, or its name is no URL segment;
 *   with git's output when the clone fails; when the branch has no such docs folder.
 */
export function fetchDocsSources(siteDir: string, env: NodeJS.ProcessEnv = process.env, git = 'git'): FetchOutcome[] {
  const docs = readDocs(siteDir);
  if (!enabled(docs.enable, env) || !Array.isArray(docs.sources)) {
    return [];
  }
  const sources = docs.sources.map(checkSource);
  return sources.map((source) => {
    const folder = path.join(siteDir, 'docs-sources', source.name);
    // DECISION:SCOPE — A folder that is there already is kept: a clone the author works in, or an earlier fetch.
    // A Netlify build starts from a fresh checkout, where docs-sources/ is absent, so it always clones.
    // Alternative: delete the folder and clone afresh, which loses changes made in a local clone.
    if (existsSync(folder)) {
      return { name: source.name, folder, action: 'kept' };
    }
    try {
      clone(source, folder, git);
    } catch (error) {
      rmSync(folder, { recursive: true, force: true });
      throw error;
    }
    return { name: source.name, folder, action: 'cloned' };
  });
}

if (import.meta.url === `file://${process.argv[1]}`) {
  const [siteDir = '.'] = process.argv.slice(2);
  try {
    for (const outcome of fetchDocsSources(siteDir)) {
      console.log(`Docs source "${outcome.name}": ${outcome.action} ${outcome.folder}`);
    }
  } catch (error) {
    console.error(error instanceof Error ? error.message : error);
    process.exit(1);
  }
}
