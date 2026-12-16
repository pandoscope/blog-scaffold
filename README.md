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
