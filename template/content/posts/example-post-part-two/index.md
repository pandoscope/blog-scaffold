---
title: Example Post, Part Two
subtitle: Citations and a bibliography
date: "2025-01-17"
draft: false
authors:
  - admin
tags:
  - example
  - information-theory
  - citations
keywords:
  - example post
  - citations
  - bibliography
summary: The second of two example posts, showing inline citations and a generated list of references.
description: The second of two example posts. It cites three public works and renders them as a list of references.
projects:
  - example-project
series:
  - example-series
series_weight: 2
params:
  purl:
    slug: example-post-part-two
    id: 72icepdm5
aliases:
  - ./example-post-part-two
slug: example-post-part-two--72icepdm5
---

{{< series-nav >}}

This is the second example post. It follows the [first post]({{% relref "/posts/example-post-part-one" %}}) of the same series.

## Citing sources

The mathematical study of communication began with {{< citation key="shannonMathematicalTheoryCommunication1948" text="a paper on the theory of communication" >}}, written by {{< article "Claude Shannon" >}}. Two years later, the question whether machines can think was put in {{< citation key="turingComputingMachineryIntelligence1950" text="an essay on computing machinery and intelligence" >}}.

A citation may also appear as a bare number {{< citation key="cyganiakRDF11Concepts2014" >}}, and a source cited twice keeps its number {{< citation key="shannonMathematicalTheoryCommunication1948" >}}.

## Linking to Wikipedia

The `wiki` shortcode links a term to its Wikipedia entry, in short form as in {{< wiki "Turing test" >}} or in full form as in {{< wiki slug="Resource_Description_Framework" text="RDF" >}}.

## Where to go from here

See the [example project]({{% relref "/projects/example-project/" %}}) and the [whole series]({{% relref "/series/example-series" %}}).

{{< bibliography >}}
