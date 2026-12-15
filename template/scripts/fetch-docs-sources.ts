#!/usr/bin/env node
/**
 * Fetch the docs folder of each docs source into docs-sources/<name>/, which Hugo mounts as assets/extdocs/ (#9).
 * Every Netlify build runs it before Hugo.
 *
 * Usage: fetch-docs-sources [<site dir>]   (default: .)
 * Exits 1 with git's output when a fetch fails.
 */

/** What fetchDocsSources did for one source. */
export interface FetchOutcome {
  /** The source's name. */
  name: string;
  /** The folder the source's repository is in, docs-sources/<name>. */
  folder: string;
  /** "cloned" when this run cloned it; "kept" when the folder was there already. */
  action: 'cloned' | 'kept';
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
  throw new Error(`fetchDocsSources is not implemented: siteDir=${siteDir} env=${Object.keys(env).length} git=${git}`);
}
