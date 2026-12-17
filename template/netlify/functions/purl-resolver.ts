/**
 * The Netlify function of the self-healing links.
 *
 * Netlify bundles functions after the build command, so the import below
 * puts the purls.json of the same build into the function:
 * a deploy preview answers from its own map, and no request fetches one.
 * Requests reach the function through the rewrites the build writes to _redirects,
 * only when no file matches.
 */

import map from '../../public/purls.json';
import { createHandler } from '../purl-handler';

export const handler = createHandler(map.entries, map.moves);
