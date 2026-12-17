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

/** A route that moved (#33): a path below `from`, the route the build no longer serves, stands below `to`. */
export interface Move {
  /** The old route, e.g. "/posts/". */
  from: string;
  /** The new route, e.g. "/blog/". */
  to: string;
}

/** What a request path resolves to. */
export type Resolution =
  | { kind: 'canonical'; entry: PurlEntry }
  | { kind: 'redirect'; entry: PurlEntry; location: string }
  | { kind: 'not-found' };

/** The separator between the human slug and the ID. */
const SEPARATOR = '--';

// DECISION:SCOPE — A truncated ID heals from 4 characters on, when it is the prefix of exactly one ID.
// Shorter prefixes would send a URL that never existed to an unrelated page.
// Alternative: heal a truncated ID only when the slug before it matches too.
const MIN_PREFIX = 4;

/** The entries under one parent path, indexed by lowercase ID and lowercase human slug. */
interface Group {
  byId: Map<string, PurlEntry>;
  bySlug: Map<string, PurlEntry[]>;
}

/** Split a path into its lowercase parent path and its last segment, e.g. "/posts/" and "a--b". */
function split(path: string): { parent: string; token: string } {
  const trimmed = path.endsWith('/') ? path.slice(0, -1) : path;
  const cut = trimmed.lastIndexOf('/') + 1;
  return { parent: trimmed.slice(0, cut).toLowerCase(), token: trimmed.slice(cut).toLowerCase() };
}

function index(entries: PurlEntry[]): Map<string, Group> {
  const groups = new Map<string, Group>();
  for (const entry of entries) {
    if (!entry.path.startsWith('/') || !entry.path.endsWith('/')) {
      throw new Error(`Entry id=${entry.id} has path=${entry.path}: a canonical path starts and ends with "/"`);
    }
    const { parent } = split(entry.path);
    const group = groups.get(parent) ?? { byId: new Map(), bySlug: new Map() };
    groups.set(parent, group);
    const id = entry.id.toLowerCase();
    const taken = group.byId.get(id);
    if (taken) {
      throw new Error(`Entries share id=${entry.id} under parent=${parent}: path=${taken.path} and path=${entry.path}`);
    }
    group.byId.set(id, entry);
    const slug = entry.originalSlug.toLowerCase();
    group.bySlug.set(slug, [...(group.bySlug.get(slug) ?? []), entry]);
  }
  return groups;
}

/** The one entry whose ID starts with `prefix`, or null when none or several do. */
function byPrefix(group: Group, prefix: string): PurlEntry | null {
  if (prefix.length < MIN_PREFIX) {
    return null;
  }
  const matches = [...group.byId.entries()].filter(([id]) => id.startsWith(prefix));
  return matches.length === 1 ? matches[0][1] : null;
}

/** The entry a token names within its group, or null. */
function find(group: Group, token: string): PurlEntry | null {
  const byId = group.byId.get(token);
  if (byId) {
    return byId;
  }
  const bySlug = group.bySlug.get(token) ?? [];
  if (bySlug.length === 1) {
    return bySlug[0];
  }
  // The ID follows the last separator: an ID never contains one, a human slug may.
  const cut = token.lastIndexOf(SEPARATOR);
  if (cut < 0) {
    return null;
  }
  const idPart = token.slice(cut + SEPARATOR.length);
  // A wrong ID finds nothing, even when the slug before it is right.
  return group.byId.get(idPart) ?? byPrefix(group, idPart);
}

/**
 * Index the entries of purls.json for lookup.
 *
 * @param entries - the entries of purls.json.
 * @returns a function that resolves a request path:
 *   `canonical` when the path is the entry's canonical path, character for character;
 *   `redirect` to the entry's canonical path when the path names the entry another way;
 *   `not-found` when the path names no entry, or names more than one.
 *   A path names an entry, under the entry's parent path and whatever its case,
 *   by the entry's ID, by its human slug when no other entry there shares it,
 *   or by any slug followed by `--` and the ID, or by the prefix of 4 or more characters of one ID.
 * @throws Error naming the entry when a path does not start and end with "/",
 *   or when two entries under one parent path share an ID.
 */
// eslint-disable-next-line @typescript-eslint/no-unused-vars -- a stub: the moves heal nothing yet.
export function createResolver(entries: PurlEntry[], moves: Move[] = []): (path: string) => Resolution {
  const groups = index(entries);
  return (path: string): Resolution => {
    const { parent, token } = split(path);
    const group = groups.get(parent);
    const entry = group && token ? find(group, token) : null;
    if (!entry) {
      return { kind: 'not-found' };
    }
    if (path === entry.path) {
      return { kind: 'canonical', entry };
    }
    return { kind: 'redirect', entry, location: entry.path };
  };
}
