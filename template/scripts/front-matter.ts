/**
 * Read a content file's front matter, and add a persistent ID to it without rewriting the rest.
 *
 * Reads the three front matter formats Hugo reads:
 * YAML between `---` lines, TOML between `+++` lines, and a JSON object,
 * each with LF or CRLF line ends.
 */

export type FrontMatterFormat = 'yaml' | 'toml' | 'json';

export interface FrontMatter {
  format: FrontMatterFormat;
  /** The parsed front matter. */
  data: Record<string, unknown>;
}

/**
 * Parse the front matter at the start of a content file.
 *
 * @param text - the whole file.
 * @returns the format and the parsed data; null when the file starts with no front matter.
 * @throws Error with the parser's message when the front matter is not valid,
 *   or when it opens and never closes.
 */
export function readFrontMatter(text: string): FrontMatter | null {
  throw new Error(`readFrontMatter is not implemented: length=${text.length}`);
}

/**
 * Add a persistent ID to a content file's front matter.
 *
 * Adds `params.purl.id` and the top-level `slug` `<params.purl.slug>--<id>`,
 * and leaves every other line as it was, comments and line ends included.
 *
 * @param text - the whole file; its front matter has `params.purl.slug`, and neither `slug` nor `params.purl.id`.
 * @param id - the persistent ID.
 * @returns the whole file with the two keys added.
 * @throws Error naming the format when the file has no front matter,
 *   when `params.purl` is not a block mapping (YAML) or a `[params.purl]` table (TOML),
 *   or when `params.purl.slug` is missing.
 */
export function addPersistentId(text: string, id: string): string {
  throw new Error(`addPersistentId is not implemented: length=${text.length} id=${id}`);
}
