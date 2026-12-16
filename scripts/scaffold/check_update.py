"""Update a stamped fixture from the previous release to this checkout with `copier update`, and fail on a conflict file (#10).

The fixture is a stamp of the previous release, with the edits a blog makes to the pages the scaffold seeds:
text added to the home page and to the author profile, the imprint deleted, and a page of its own.
The update goes to the HEAD of the repository with --conflict rej, and the check fails on each
file it leaves with a .rej beside it or a conflict marker in it.

Usage:
    python3 scripts/scaffold/check_update.py [--from <ref>] [--fallback-ref <ref>] [--answers <file>] [--repo <dir>] [--work <dir>]

Needs Copier ($COPIER or PATH) and a clone of the repository with its tags.
"""


def main(argv: list[str] | None = None) -> None:
    """Check the update that `argv` describes.

    Params:
        argv: the command line without the program; None reads sys.argv.
    Errors:
        UpdateError naming each conflict file, or naming the missing release when there is no previous release and no fallback ref;
        StampError when Copier is missing; CalledProcessError when Copier or git fails.
    """
    raise NotImplementedError


if __name__ == "__main__":
    main()
