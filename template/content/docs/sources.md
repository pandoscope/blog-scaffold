---
title: Docs from other repositories
description: Show the docs folder of another repository as a section of these docs, without a copy in this one.
weight: 30
---

The docs section can show the `docs/` folder of another repository,
each as a section of its own below `/docs/<name>/`.
The files stay in that repository:
each build fetches them, and nothing of them is committed here.

## Name a source

List the source under `docs.sources` in `config/_default/params.yaml`,
with the docs section turned on:

```yaml
docs:
  enable: true
  sources:
    - name: tool                                # the URL segment, /docs/tool/
      title: Tool                               # the section's title in the sidebar
      weight: 10                                # its place in the sidebar
      repo_url: https://github.com/acme/tool
      branch: main
      dir: docs                                 # the docs folder in the repository
```

Each key but `weight` is required, and a build without one fails.

The Copier question `blog_docs_sources` writes this list when the blog is stamped;
its default is no source.

## How a build gets the files

`npm run fetch-docs-sources` clones the branch of each source into `docs-sources/<name>/`,
with its docs folder alone checked out.
Every Netlify build runs it before Hugo,
and Hugo mounts `docs-sources/` as `assets/extdocs/`.
Git ignores `docs-sources/`.

A folder that is there already is kept,
so a clone of your own in `docs-sources/<name>/` stands in for the fetch while you write.
It has to be a folder: Hugo does not follow a symbolic link inside a mount.

A private repository needs git credentials in the build's environment.

A source whose docs folder holds no Markdown file fails the build,
since a wrong `dir`, or a fetch that did not run, would leave its section empty.

## What becomes a page

- Each Markdown file becomes a page.
- A folder's `README.md` becomes the folder's section page;
  a folder without one becomes a section titled after the folder.
- The title comes from the file's front matter;
  a file without one takes its first heading,
  and a heading that opens the file leaves the body, since the page prints its title.
  A file without a heading is titled after its name.
- Images, PDF, text, CSV and JSON files become files of the pages of their folder,
  so a relative image path works as it does on the forge.
  The images are PNG, JPEG, GIF, SVG, WebP, AVIF, BMP, TIFF, HEIC, HEIF and ICO files.
  An image in another folder of the docs folder, such as `../img/plot.png`,
  becomes a file of each page that shows it.
  An image path that leaves the docs folder, or names no such file, fails the build.
- Each page's edit link points to its file on the forge.

## The glossary

The `glossary` folder at the top of each docs folder goes into one glossary for every source,
below `/docs/glossary/`, and no source has a glossary of its own:
`glossary/pando.md` of any source becomes `/docs/glossary/pando/`.
A term that two sources hold with the same text is one page,
with the edit link and the files of the first source in `docs.sources` that holds it.
A term that two sources hold with differing texts fails the build, which names both files.
A link to a term, or from a term to another, points into the one glossary,
and a source cannot take the name `glossary`.
A file `glossary.md` beside the folder is a page of its source, `/docs/<name>/glossary/`, as any other file is.
A blog stamped before the one glossary served each source's terms at `/docs/<name>/glossary/<term>/`;
its self-healing links redirect each such path to `/docs/glossary/<term>/`.

## Links

A relative link resolves as it does in this site's own pages; see [links between pages](writing/links.md).
A link that leaves the docs folder points to the file on the forge,
`<repo_url>/blob/<branch>/<path>`,
and so does a link to a file of another type, such as a script.
A link that leaves the repository fails the build.
