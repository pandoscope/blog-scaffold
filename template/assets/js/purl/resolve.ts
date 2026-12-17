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
  | { kind: 'moved'; location: string }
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

/** The moves, checked, the longest old route first, so that it wins over an old route above it. */
function checkMoves(moves: Move[]): Move[] {
  if (!Array.isArray(moves)) {
    throw new Error(`The moves are no list: moves=${JSON.stringify(moves)}`);
  }
  for (const move of moves) {
    const wellFormed = [move.from, move.to].every((route) => route.startsWith('/') && route.endsWith('/'));
    if (!wellFormed || move.from.toLowerCase() === move.to.toLowerCase()) {
      throw new Error(`Move from=${move.from} to=${move.to}: an old and a new route differ, and each starts and ends with "/"`);
    }
  }
  return [...moves].sort((a, b) => b.from.length - a.from.length);
}

/** The path that `path` names below the new route of the longest old route it lies below, or null when it lies below none. */
function moveOf(moves: Move[], path: string): string | null {
  const lower = path.toLowerCase();
  for (const move of moves) {
    const from = move.from.toLowerCase();
    if (lower.startsWith(from)) {
      return `${move.to}${path.slice(from.length)}`;
    }
    if (`${lower}/` === from) {
      return move.to;
    }
  }
  return null;
}

/**
 * Index the entries and the moves of purls.json for lookup.
 *
 * @param entries - the entries of purls.json.
 * @param moves - the moves of purls.json (#33): each old route a section's route replaced, and that route.
 * @returns a function that resolves a request path:
 *   `canonical` when the path is the entry's canonical path, character for character;
 *   `redirect` to the entry's canonical path when the path names the entry another way,
 *   at its parent path or at the old route that its parent path replaced;
 *   `moved` to the same path below the new route when the path lies below an old route and names no entry there,
 *   such as a list, a feed or a page without an ID;
 *   `not-found` when the path names no entry, or names more than one, and lies below no old route.
 *   A path names an entry, under the entry's parent path and whatever its case,
 *   by the entry's ID, by its human slug when no other entry there shares it,
 *   or by any slug followed by `--` and the ID, or by the prefix of 4 or more characters of one ID.
 *   A path below two old routes moves by the longer one.
 * @throws Error naming the entry when a path does not start and end with "/",
 *   or when two entries under one parent path share an ID;
 *   when the moves are no list; naming the move when a route does not start and end with "/", or its old and new route are one.
 */
export function createResolver(entries: PurlEntry[], moves: Move[]): (path: string) => Resolution {
  const groups = index(entries);
  const checked = checkMoves(moves);
  const lookup = (path: string): Resolution => {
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
  return (path: string): Resolution => {
    const found = lookup(path);
    const moved = found.kind === 'not-found' ? moveOf(checked, path) : null;
    if (moved === null) {
      return found;
    }
    const atNewRoute = lookup(moved);
    if (atNewRoute.kind === 'not-found') {
      return { kind: 'moved', location: moved };
    }
    return { kind: 'redirect', entry: atNewRoute.entry, location: atNewRoute.entry.path };
  };
}
