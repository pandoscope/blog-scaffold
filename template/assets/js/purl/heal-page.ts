/**
 * The script of the 404 page: Hugo bundles it with js.Build and inlines it after the map.
 */

import { healPage } from './heal';

healPage(document, window.location);
