---
title: 'Home'
date: 2025-01-01
type: landing
sections:
  - block: resume-biography-3
    content:
      # Choose a user profile to display (a folder name within `content/authors/`)
      username: admin
      text: ""
      # Show a call-to-action button under your biography? (optional)
      button:
        text: Read the blog
        url: "posts/"
    design:
      css_class: dark
      background:
        color: black
  - block: markdown
    content:
      title: 'About this site'
      subtitle: ''
      text: |-
        This is an example site. It starts with an [example post]({{% relref "/posts/example-post-part-one" %}}) that opens a short series, and a [second post]({{% relref "/posts/example-post-part-two" %}}) that shows citations and a bibliography.
    design:
      columns: '1'
  - block: collection
    id: publications
    content:
      title: Research & Publications
      text: 'Example publications'
      filters:
        folders:
          - publications
        featured_only: true
      sort_by: 'Date'
      sort_ascending: false
      archive:
        enable: true
        text: 'View All Research'
        link: 'publications/'
    design:
      view: grid
      fill_image: false
      columns: 1
---
