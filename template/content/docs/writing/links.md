---
title: Links between pages
description: Link pages with relative Markdown links, as on the forge.
weight: 10
---

Write a link as you would on the forge: a path relative to the linking file.
The site points it to the rendered page.

## A link to a file

`[Front matter](reference/front-matter.md)` points to [Front matter](reference/front-matter.md).

## A link to a heading

A fragment after the file name points to a heading of that page,
as [Turn the section on](../getting-started.md#turn-the-section-on) does.

## A link to a folder

A link to a folder, with or without a slash,
or to the folder's `_index.md` or `README.md`,
points to the folder's page, as [the reference](reference/_index.md) does.

## A broken link

A link to a file, a folder or a heading that does not exist fails the build,
and the error names the linking file and the link.
