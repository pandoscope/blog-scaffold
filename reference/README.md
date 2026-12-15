# Reference output of template/

What a build of `template/` produces,
recorded as the before state that every later change is compared against.
CI builds `template/` on every pull request and fails when the build differs from this directory.
The build is of a stamp:
`template/` as Copier renders it with the answers of `scripts/reference/answers.json`,
which turn on every optional section and deploy to Netlify.

## Files

- `urls.txt`: every URL the site serves.
- `purls.json`: the persistent IDs the build lists.
- `redirects.txt`: the build's `_redirects`, the rules Netlify applies.
- `aliases.json`: each alias page, mapped to the URL it redirects to;
  the static redirect page of each persistent ID is one.
- `citations.html`: the inline citations and the bibliography of each page that has any,
  with the `<style>` blocks that style them, in the order of the page.
- `jsonld/`: the JSON-LD of every page that is not an alias page, one file per page under the page's path:
  `jsonld/index.json` for `/`, `jsonld/posts/a/index.json` for `/posts/a/`, `jsonld/404.html.json` for `/404.html`.
- `npm-scripts.json`: the files each npm script of `template/package.json` names, and whether each exists.
- `defects.json`: the known defects the reference holds on purpose, each with its ticket and the evidence that shows it.
- `docs.json`, in a build with docs pages: each page under `/docs/` with its title,
  the links of its main menu, of its docs sidebar and of its content.
- `llms.txt`, in a build that serves `/llms.txt`: the file as served.

## Two builds

The recorder builds `template/` twice.
The first build keeps the docs switch, `docs.enable` of `template/config/_default/params.yaml`, as the site sets it,
and is recorded at the top of this directory.
The second build turns the switch on and is recorded in `docs-on/`, with the same files except `npm-scripts.json` and `defects.json`.

`defects.json` is written by hand.
The recorder writes every other file.

## Updating the reference

A change to `template/` that changes the build records the new reference in the same pull request:

```bash
scripts/reference/install-hugo.sh ~/.local/hugo-pinned
HUGO=~/.local/hugo-pinned/hugo python3 scripts/reference/record.py
```

The recorder needs the extended edition of the Hugo version that `template/netlify.toml` pins, and Go for the Hugo modules.
It renders the stamp with Copier (`--copier`, `$COPIER` or the `copier` on `PATH`),
the version that `scripts/scaffold/copier-version` pins.
It installs the npm packages of `template/package-lock.json` into its copy of the site before Hugo runs,
so it also needs npm (`--npm`, `$NPM` or the `npm` on `PATH`).

A change that fixes a known defect also removes its entry from `defects.json`:
the recorder fails while an entry's evidence no longer shows in the build.
