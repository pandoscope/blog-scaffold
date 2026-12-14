/**
 * The resolver of persistent URLs: maps a request path to the page it names.
 *
 * Every adapter imports this module:
 * the Netlify function (netlify/purl-handler.ts),
 * the 404 page's script (assets/js/purl/heal.ts),
 * and the build validation (scripts/validate-build.ts).
 */

/** One page with a persistent ID, as purls.json lists it. */
export interface PurlEntry {
  /** The Hugo section, e.g. "posts". */
  section: string;
  /** The persistent ID, e.g. "72fzmb82r". */
  id: string;
  /** The page's Hugo slug: `<originalSlug>--<id>`. */
  slug: string;
  /** The human part of the slug, `params.purl.slug`. */
  originalSlug: string;
  /** The canonical path, Hugo's RelPermalink, e.g. "/posts/example--72fzmb82r/". */
  path: string;
}

/** What a request path resolves to. */
export type Resolution =
  | { kind: 'canonical'; entry: PurlEntry }
  | { kind: 'redirect'; entry: PurlEntry; location: string }
  | { kind: 'not-found' };

/**
 * Index the entries of purls.json for lookup.
 *
 * @param entries - the entries of purls.json.
 * @returns a function that resolves a request path:
 *   `canonical` when the path is the entry's canonical path, character for character;
 *   `redirect` to the entry's canonical path when the path names the entry another way;
 *   `not-found` when the path names no entry, or names more than one.
 * @throws Error naming the entry when a path does not start and end with "/",
 *   or when two entries under one parent path share an ID.
 */
export function createResolver(entries: PurlEntry[]): (path: string) => Resolution {
  throw new Error(`createResolver is not implemented: entries=${entries.length}`);
}
