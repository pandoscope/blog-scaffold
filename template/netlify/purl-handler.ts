/**
 * The Netlify adapter: a function that answers a stale URL with a 301 to the page it names.
 *
 * It lives outside netlify/functions/ so Netlify does not deploy it as a function of its own;
 * netlify/functions/purl-resolver.ts binds it to the map of the same build.
 */

import type { Handler } from '@netlify/functions';
import type { PurlEntry } from '../assets/js/purl/resolve';

/**
 * Build the function handler for a map.
 *
 * @param entries - the entries of the purls.json that the same build wrote.
 * @returns a handler that answers
 *   301 with the canonical path as Location (and the request's query) when the path names a page another way;
 *   404 when the path names no page;
 *   404 when the path is a canonical path, since a canonical path reaches the function only when the deploy lacks its file.
 * @throws Error from createResolver when the entries are malformed.
 */
export function createHandler(entries: PurlEntry[]): Handler {
  throw new Error(`createHandler is not implemented: entries=${entries.length}`);
}
