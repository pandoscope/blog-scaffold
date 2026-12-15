# Fonts on Hugo Blox modules/blox v0.12.0

How the site's theme loads fonts,
recorded for [pandoscope/blog-scaffold#7](https://github.com/pandoscope/blog-scaffold/issues/7),
where the font becomes a choice made when the scaffold is stamped.
Found while porting `template/` to modules/blox v0.12.0 in
[pandoscope/blog-scaffold#3](https://github.com/pandoscope/blog-scaffold/issues/3).

## How a font is chosen

`params.hugoblox.typography.pack` names a font pack,
a YAML file in `data/fonts/` of the module or of the site.
A pack names a family for headings, body text and code.
`typography.families` in the site's parameters overrides single families.
Without a pack, the module uses its `modern` pack:
Inter for headings and body text, JetBrains Mono for code.

## How a family loads

The module's `layouts/_partials/functions/typography.html` resolves each family in this order:

1. `system-sans`, `system-serif` and `system-mono` map to the operating system's font stack.
   Nothing loads.
2. A file in `assets/dist/font/` whose name starts with the family's name without spaces,
   e.g. `assets/dist/font/Inter.var.woff2`, is published with the site and declared with `@font-face`.
   A `.var.` in the file name marks a variable font, declared for weights 100 to 900.
3. Any other family loads from Google Fonts:
   the page links a stylesheet on `fonts.googleapis.com`,
   which loads the font files from `fonts.gstatic.com`.

## Third-party requests

The default font pack makes no request to a third-party host.
The module bundles `assets/dist/font/Inter.var.woff2` and `assets/dist/font/JetBrainsMono.var.ttf`,
so both families of the `modern` pack load from the site itself.
The `system` pack loads nothing.
Every other pack that the module ships names at least one family it does not bundle,
so choosing one makes each page request Google Fonts.

A site that wants another font without a third-party request
puts the font file in its own `assets/dist/font/`
and names the family in `typography.families` or in a pack of its own.

## The site in template/

The Copier question `blog_font` names the pack in `params.hugoblox.typography.pack` of the stamp.
Its default, `modern`, and `system` make no third-party request;
its help text says so.
`template/` ships no font files of its own.
The reference build uses `modern` and lists both bundled files in `reference/urls.txt`.
