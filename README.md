# blog-scaffold

Scaffold for a Hugo blog with semantic citations and self-healing links. A Copier template, not a GitHub template repository.

## Stamping a blog

Copier asks for the site's title, URL, owner and the other answers of [`copier.yml`](copier.yml),
renders `template/` into the new blog, and keeps the answers in `.copier-answers.blog.yml`:

```bash
copier copy gh:pandoscope/blog-scaffold my-blog
```

A later version of the scaffold reaches the blog with an update.
The example content was seeded once and belongs to the blog, so an update leaves it alone:

```bash
copier update --answers-file .copier-answers.blog.yml
```

The answers file is the scaffold's own,
so a repository stamped by the agentic template takes the blog on top, each stamp with its own updates.

### Routes

A stamp serves one route plan, set by the permalinks of [`config/_default/hugo.yaml`](template/config/_default/hugo.yaml.jinja):
the posts at `/blog/`, the series at `/blog/series/`, the knowledge base at `/kb/articles/`,
the docs at `/docs/` with one glossary of all docs sources at `/docs/glossary/`,
and the projects and publications at `/projects/` and `/publications/`.
The content keeps its folders, `content/posts/` among them, so an update moves a blog stamped before the plan,
and its self-healing links redirect the routes it served before ([`docs/README-PURL.md`](template/docs/README-PURL.md)).
[`scripts/reference/routes.py`](scripts/reference/routes.py) holds the plan that the test of each built stamp checks.

### Releases

Each merge to `main` that brings a feature or a fix is a release:
the job "release (semantic-release)" of [`release.yml`](.github/workflows/release.yml) reads the conventional commits since the last tag,
and tags the next version as `v<version>` with a GitHub Release.

A stamp carries the workflow `.github/workflows/blog-scaffold-update.yml`,
which updates the blog to the newest release with `copier update`
and opens a pull request from the branch `chore/blog-scaffold-update-<version>`.
It runs when the release job tells the repository of a release, weekly, and by hand.
The release job tells each repository of the scaffold's owner that carries `.copier-answers.blog.yml`,
through the release bot; a blog of another owner gets the update on the weekly run.
The workflow opens the pull request with `GITHUB_TOKEN`,
so the repository needs the setting "Allow GitHub Actions to create and approve pull requests".
A conflict of the update stays in its file as Copier's markers, for the pull request to resolve.

A stamp carries the workflow `.github/workflows/blog-ci.yml`,
whose check "blog tests, build and link check" runs on each pull request and each push to `main`:
`npm ci`, `npm test`, and `npm run build` with the Hugo, Go and Node versions of `netlify.toml`,
which fails on a failing Hugo build and on a self-healing link that `validate-build` refuses.
Last come the tests in the folders of `tests/`, such as `tests/site/*.test.ts`, which read the build in `public/`.
The workflow needs no secret and publishes nothing.
The tests of `tests/scaffold/` run its steps on stamps with [`scripts/scaffold/stamp_ci.py`](scripts/scaffold/stamp_ci.py),
which runs each `run` step as a GitHub runner does and leaves each action to the job that calls it:

```bash
python3 scripts/scaffold/stamp_ci.py <stamp>
```

Every workflow of a stamp runs on the runner that the question `blog_actions_runner` names, `ubuntu-latest` by default.
A private repository answers its self-hosted runners as a YAML flow list, such as `[self-hosted, linux]`,
since a hosted runner of a private repository costs Actions minutes.

## The answer sets

CI renders each answer set of [`scripts/scaffold/answer-sets/`](scripts/scaffold/answer-sets) in a job of its own
with [`scripts/scaffold/check_answer_set.py`](scripts/scaffold/check_answer_set.py):
`copier copy`, then `npm test` and `npm run build` in the stamp,
and the tests of the citation shortcodes and of the link hook with the layouts of the stamp.
`npm run build` runs Hugo, the link validation and the search index.
On the built stamp of the Netlify host, the tests of the self-healing links and of the aliases follow,
and with the docs section on, the tests of the docs section, its `llms.txt` and its feeds;
those tests read the stamp that `$STAMP` names, and the reference and `template/` without it.
Last, on every built stamp, the test of the route plan fails on a link to a route outside the plan
([`scripts/reference/routes.py`](scripts/reference/routes.py)).
Together the answer sets take every hosting target, comments on and off, the docs section on and off,
each section on in one set and off in another,
and the default answers in one set; a test of `tests/scaffold/` keeps them so.
To check an answer set by hand:

```bash
python3 scripts/scaffold/check_answer_set.py scripts/scaffold/answer-sets/static-publications.json
```

[`scripts/scaffold/check_update.py`](scripts/scaffold/check_update.py) stamps the release before `HEAD`,
edits the stamp as a blog edits the pages the scaffold seeds,
and fails when `copier update` to `HEAD` leaves a `.rej` file or a conflict marker.
Before the first release, CI stamps the base of the pull request in its place, and says so in a warning.

## Authors

A page names its authors by slug, in the `authors` list of its front matter.
The owner's slug comes from the answers, and `data/authors/<slug>.yaml` holds the owner's profile.
An author with a profile has a page at `/authors/<slug>/`,
and the byline and the author card of a page link each of its authors to that page.

The build checks each slug: when a page names a slug with no profile,
the build fails with an error that names the page and the slug,
so a misspelled author cannot pass.
Add the profile, or correct the slug.

## The layouts generated from modules/blox

Some layouts of `template/` are layouts of Hugo Blox modules/blox with a change of the scaffold,
since a Hugo template can only be replaced, not extended.
The scaffold holds only the change, as a patch:
`scripts/scaffold/blox-patches/<path>.patch` makes `template/<path>` of `<path>` of the module.
Each patch says what it changes, in the lines above its diff.

[`scripts/scaffold/blox_layouts.py`](scripts/scaffold/blox_layouts.py) fetches the module
at the version `template/go.mod.jinja` pins, applies each patch, and writes the layout
with a header that names its patch and says that the file is generated.
The layouts stay committed, so a stamp carries them.
Never edit one by hand: edit its patch and run the script.
The CI job "theme layouts match modules/blox and their patches" generates them again with `--check`,
and fails on a layout that differs from its generation or on a patch that no longer applies.
The script needs Go and GNU patch.

### Upgrading modules/blox

1. Set the new version in each `require` of `template/go.mod.jinja`.
2. Run `python3 scripts/scaffold/blox_layouts.py`.
3. Commit the layouts it writes, and record the reference again when the build changes,
   as [`reference/README.md`](reference/README.md) says.

When a patch no longer applies, the script stops with the patch's name and the path of the module's file.
Write the patch again from that file:

1. Copy the module's file to a scratch file, and make the change the patch describes in it.
2. Write the new diff under the patch's description:

   ```bash
   diff -u --label a/<path> --label b/<path> <module's file> <scratch file>
   ```

3. Run the script again.

## The leak scan

The CI job "no identity string in the scaffold or its stamp" runs [`scripts/scaffold/leaks.py`](scripts/scaffold/leaks.py).
It fails when `copier.yml`, `template/` or a stamp holds an entry of either of two repository secrets,
each a `|`-separated list in one format:

- `PUSH_BLOCKLIST`, which the agentic gates read on every pull request.
- `SCAFFOLD_BLOCKLIST`, the scan's own, with the identity strings of the blog the scaffold came from.
  With it unset, the scan says so and looks for the entries of `PUSH_BLOCKLIST` alone.

A hit names its file and line and the entry's name, never the string.

## Glossary

Terms this repository uses, defined in [`docs/glossary/`](docs/glossary/).
The shared set arrives with every
[template stamp](docs/glossary/template-stamp.md) and is pruned to what
this repository links; the first entry is this project's own term.

- [blog-scaffold](docs/glossary/blog-scaffold.md)
- [Agent session](docs/glossary/agent-session.md)
- [Decision-memory](docs/glossary/decision-memory.md)
- [Decision record](docs/glossary/decision-record.md)
- [Disposition file](docs/glossary/disposition-file.md)
- [Evidence-memory](docs/glossary/evidence-memory.md)
- [Grilling](docs/glossary/grilling.md)
- [Large language model](docs/glossary/large-language-model.md)
- [LLM agent](docs/glossary/llm-agent.md)
- [LLM harness](docs/glossary/llm-harness.md)
- [Memory repo](docs/glossary/memory-repo.md)
- [Org](docs/glossary/org.md)
- [Org genome](docs/glossary/org-genome.md)
- [Pando](docs/glossary/pando.md)
- [Pando driver](docs/glossary/pando-driver.md)
- [Pando worker](docs/glossary/pando-worker.md)
- [Pandoscope](docs/glossary/pandoscope.md)
- [Pandoscope template](docs/glossary/pandoscope-template.md)
- [Pandoscope tool](docs/glossary/pandoscope-tool.md)
- [Preference set](docs/glossary/preference-set.md)
- [Principal](docs/glossary/principal.md)
- [Record contract](docs/glossary/record-contract.md)
- [Reinset](docs/glossary/reinset.md)
- [Session-memory](docs/glossary/session-memory.md)
- [Template stamp](docs/glossary/template-stamp.md)
