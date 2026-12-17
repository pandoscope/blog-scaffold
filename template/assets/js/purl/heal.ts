/**
 * The browser adapter: the 404 page sends a stale URL on to the page it names.
 */

import { createResolver, type Move, type PurlEntry, type Resolution } from './resolve';

/** The id of the element that holds the map on the 404 page; layouts/_partials/hooks/head-end/purl-heal.html writes it. */
const MAP_ID = 'purl-map';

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
 * @returns the canonical path with the location's query and fragment when the path resolves to a redirect,
 *   or the path below the new route when it resolves to a move (#33);
 *   null when it resolves to a canonical path, which would send the browser in a loop, or to nothing.
 */
export function healTarget(location: RequestLocation, resolve: (path: string) => Resolution): string | null {
  const resolution = resolve(location.pathname);
  if (resolution.kind !== 'redirect' && resolution.kind !== 'moved') {
    return null;
  }
  return `${resolution.location}${location.search}${location.hash}`;
}

/** The element of the 404 page that holds the map, and the page's location. */
export interface HealPage {
  getElementById(id: string): { textContent: string | null } | null;
}

/**
 * Send the browser on from the 404 page, when its URL names a page.
 *
 * @param page - the 404 page's document; its element `#purl-map` holds the map as JSON, `{ "entries": [...], "moves": [...] }`.
 * @param location - window.location.
 * @returns nothing; calls location.replace with healTarget's URL when there is one.
 * @throws Error when the page has no `#purl-map` element or its text is not the map with its entries and moves lists.
 */
export function healPage(page: HealPage, location: RequestLocation & { replace(url: string): void }): void {
  const element = page.getElementById(MAP_ID);
  if (!element || !element.textContent) {
    throw new Error(`The 404 page has no #${MAP_ID} element with the map of persistent URLs: pathname=${location.pathname}`);
  }
  const map = JSON.parse(element.textContent) as { entries?: PurlEntry[]; moves?: Move[] };
  if (!Array.isArray(map.entries)) {
    throw new Error(`The #${MAP_ID} element holds no entries list: ${element.textContent.slice(0, 200)}`);
  }
  if (!Array.isArray(map.moves)) {
    throw new Error(`The #${MAP_ID} element holds no moves list: ${element.textContent.slice(0, 200)}`);
  }
  const target = healTarget(location, createResolver(map.entries, map.moves));
  if (target) {
    location.replace(target);
  }
}
