/**
 * The browser adapter: the 404 page sends a stale URL on to the page it names.
 */

import type { Resolution } from './resolve';

/** The parts of window.location the adapter reads. */
export interface RequestLocation {
  pathname: string;
  search: string;
  hash: string;
}

/**
 * Return the URL the 404 page sends the browser on to.
 *
 * @param location - the URL the 404 page was served for.
 * @param resolve - a resolver from createResolver.
 * @returns the canonical path with the location's query and fragment when the path resolves to a redirect;
 *   null when it resolves to a canonical path, which would send the browser in a loop, or to nothing.
 */
export function healTarget(location: RequestLocation, resolve: (path: string) => Resolution): string | null {
  throw new Error(`healTarget is not implemented: pathname=${location.pathname} resolve=${typeof resolve}`);
}

/** The element of the 404 page that holds the map, and the page's location. */
export interface HealPage {
  getElementById(id: string): { textContent: string | null } | null;
}

/**
 * Send the browser on from the 404 page, when its URL names a page.
 *
 * @param page - the 404 page's document; its element `#purl-map` holds the map as JSON, `{ "entries": [...] }`.
 * @param location - window.location.
 * @returns nothing; calls location.replace with healTarget's URL when there is one.
 * @throws Error when the page has no `#purl-map` element or its text is not the map.
 */
export function healPage(page: HealPage, location: RequestLocation & { replace(url: string): void }): void {
  throw new Error(`healPage is not implemented: page=${typeof page} pathname=${location.pathname}`);
}
