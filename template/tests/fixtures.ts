import type { PurlEntry } from '../assets/js/purl/resolve';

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
