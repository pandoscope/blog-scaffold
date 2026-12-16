"""Render one answer set with `copier copy`, build the stamp, and run the tests on it (#10).

The steps, each of which stops the check when it fails:

1. render the stamp of the answer set, as `copier copy` does;
2. `npm ci` in the stamp;
3. `npm test` in the stamp: the tests that the stamp carries, those of the self-healing links (#5) among them;
4. `npm run build` in the stamp with the pinned Hugo: the docs sources, Hugo, the link validation and the search index;
5. the tests of the citation shortcodes (#4), with the layouts of the stamp;
6. the tests of the link hook (#8), with the layouts of the stamp.

Usage:
    python3 scripts/scaffold/check_answer_set.py <answer-set.json> [--work <dir>]

Needs Copier ($COPIER or PATH), the pinned Hugo ($HUGO or PATH), npm ($NPM or PATH) and Go, as the reference build does.
"""


def main(argv: list[str] | None = None) -> None:
    """Check the answer set that `argv` names.

    Params:
        argv: the command line without the program; None reads sys.argv.
    Errors:
        CheckError naming the answer set, the step, its command and its exit code when a step fails;
        StampError when Copier is missing or refuses the answers;
        HugoError when the pinned Hugo is missing.
    """
    raise NotImplementedError


if __name__ == "__main__":
    main()
