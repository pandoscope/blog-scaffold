/**
 * The Netlify adapter: a function that answers a stale URL with a 301 to the page it names.
 *
 * It lives outside netlify/functions/ so Netlify does not deploy it as a function of its own;
 * netlify/functions/purl-resolver.ts binds it to the map of the same build.
 */

import type { Handler, HandlerResponse } from '@netlify/functions';
import { createResolver, type Move, type PurlEntry } from '../assets/js/purl/resolve';

/**
 * Build the function handler for a map.
 *
 * @param entries - the entries of the purls.json that the same build wrote.
 * @param moves - its moves: the old routes of the sections whose route the route plan changed (#33).
 * @returns a handler that answers
 *   301 with the canonical path as Location (and the request's query) when the path names a page another way,
 *   or with the path below the new route when the path lies below an old route;
 *   404 when the path names no page;
 *   404 when the path is a canonical path, since a canonical path reaches the function only when the deploy lacks its file.
 * @throws Error from createResolver when the entries or the moves are malformed.
 */
export function createHandler(entries: PurlEntry[], moves: Move[]): Handler {
  const resolve = createResolver(entries, moves);
  return async (event): Promise<HandlerResponse> => {
    const resolution = resolve(event.path);
    if (resolution.kind === 'redirect' || resolution.kind === 'moved') {
      const query = event.rawQuery ? `?${event.rawQuery}` : '';
      return {
        statusCode: 301,
        headers: { Location: `${resolution.location}${query}`, 'Cache-Control': 'public, max-age=3600' },
      };
    }
    if (resolution.kind === 'canonical') {
      return {
        statusCode: 404,
        headers: { 'Content-Type': 'text/plain', 'Cache-Control': 'no-cache' },
        body: `Not found: ${event.path} is the canonical path of id=${resolution.entry.id}, and the deploy has no file for it`,
      };
    }
    return {
      statusCode: 404,
      headers: { 'Content-Type': 'text/plain', 'Cache-Control': 'no-cache' },
      body: 'Not found',
    };
  };
}
