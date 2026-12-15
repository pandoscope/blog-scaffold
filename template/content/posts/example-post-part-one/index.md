---
title: Example Post, Part One
subtitle: Opening an example series
date: "2025-01-10"
draft: false
authors:
  - admin
tags:
  - example
  - information-theory
keywords:
  - example post
  - example series
description: The first of two example posts. It shows the series navigation and an internal link to the next part.
summary: The first of two example posts, showing the series navigation and an internal link.
projects:
  - example-project
series:
  - example-series
series_weight: 1
params:
  purl:
    slug: example-post-part-one
    id: 72fzmb82r
  entities:
    - name: Claude Shannon
      wikipedia: Claude_Shannon
    - name: Information theory
      wikipedia: Information_theory
aliases:
  - ./example-post-part-one
slug: example-post-part-one--72fzmb82r
---

{{< series-nav >}}

This is the first of two example posts. It belongs to a series, so the box above shows its position in that series.

## What this post shows

A post can link to a knowledge-base article, such as the one on {{< article "Claude Shannon" >}}, and to Wikipedia, for example to the entry on {{< wiki "Information theory" >}}.

## What comes next

The [next post]({{% relref "/posts/example-post-part-two" %}}) in this series shows inline citations and a generated list of references. Both posts belong to the [example project]({{% relref "/projects/example-project" %}}).
