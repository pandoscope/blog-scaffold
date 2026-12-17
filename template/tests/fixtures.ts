import type { Move, PurlEntry } from '../assets/js/purl/resolve';

/**
 * Build a purls.json entry the way the Hugo build writes it.
 *
 * @param section - the Hugo section.
 * @param originalSlug - params.purl.slug.
 * @param id - params.purl.id.
 * @param prefix - the base path and language prefix before the section, "/" for none.
 * @returns the entry, its path `<prefix><section>/<originalSlug>--<id>/`.
 */
export function entry(section: string, originalSlug: string, id: string, prefix = '/'): PurlEntry {
  const slug = `${originalSlug}--${id}`;
  return { section, id, slug, originalSlug, path: `${prefix}${section}/${slug}/` };
}

/**
 * Move an entry to another parent path, as a permalink moves a section's route.
 *
 * @param e - the entry.
 * @param parent - the parent path of its route, e.g. "/blog/".
 * @returns the entry with its path `<parent><slug>/`.
 */
export function under(e: PurlEntry, parent: string): PurlEntry {
  return { ...e, path: `${parent}${e.slug}/` };
}

/** The old routes of the route plan (#33), as purls.json lists them for a stamp with the posts, the series and the articles. */
export const MOVES: Move[] = [
  { from: '/posts/', to: '/blog/' },
  { from: '/series/', to: '/blog/series/' },
  { from: '/articles/', to: '/kb/articles/' },
];
