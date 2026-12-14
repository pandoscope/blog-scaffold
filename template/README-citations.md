# Academic Citation System for Hugo Blox

This repository includes a complete academic citation system for proper scholarly publishing with numbered citations and automated bibliography generation.

## Features

- **CSL JSON Bibliography Management**: Industry-standard citation format
- **Numbered Citations**: Clean superscript numbering with {{< citation >}} shortcodes
- **Automated Bibliography Generation**: Dynamic reference lists with proper formatting
- **Page-Level Bibliography Files**: Bibliography stored as page resources
- **Academic-Quality Formatting**: Professional reference formatting with built-in styling

## Quick Start

### 1. Adding Inline Citations

Use the `citation` shortcode with the `key` parameter:

```markdown
This claim needs a source{{< citation key="study_id_2024" >}}.
You can add custom text {{< citation key="book_id_2023" text="Smith et al." >}}.
```

Output like:
> This claim needs a source[¹](<references[1]>). You can add custom text [Smith et al.](<source URL>)[²](<references[2]>)

### 2. Creating a Bibliography File

Create a `bibliography.json` file in your post directory:

```text
content/posts/my-post/
├── index.md
├── bibliography.json
└── featured.jpg
```

This can be done with Zotero and export CSL JSON. Use the Better BibTex plugin for compatible ID generation.

### 3. Generating Bibliography

Add this shortcode at the end of your post:

```markdown
{{< bibliography >}}
```

The shortcode automatically loads `bibliography.json` from the same directory.

## File Structure

```text
content/posts/my-post/
├── index.md              # Your post content
├── bibliography.json     # CSL JSON bibliography
└── featured.jpg          # Optional featured image

layouts/_shortcodes/       # Citation system (already included)
├── citation.html             # Numbered citation shortcode
└── bibliography.html     # Bibliography generation with styling
```

## Citation Formats

### Basic Numbered Citation

```markdown
{{< citation key="paper_id_2024" >}}
```

Output: `¹` (superscript number linking to bibliography)

### Citation with Custom Text

```markdown
{{< citation key="book_id_2023" text="Smith et al." >}}
```

Output: `Smith et al.¹` (hyperlink to source with custom text and superscript number for bibliography anchor)

## CSL JSON Format

Each reference in your `bibliography.json` follows CSL JSON standard:

```json
[
  {
    "id": "renze2024",
    "type": "article",
    "title": "The Effect of Sampling Temperature on Problem Solving in Large Language Models",
    "author": [
      {
        "family": "Renze",
        "given": "Matthew"
      },
      {
        "family": "Guven",
        "given": "Erhan"
      }
    ],
    "issued": {
      "date-parts": [[2024]]
    },
    "URL": "http://arxiv.org/abs/2402.05201"
  }
]
```

## Testing Your Setup

1. **Build locally**:

   ```bash
   hugo server -D
   ```

2. **Check citations render**: Visit your post and verify:
   - Inline citations show superscript numbers
   - Numbers link to bibliography entries
   - Bibliography appears with proper formatting
   - No broken citation links

3. **Validate JSON**:

   ```bash
   jq empty content/posts/*/bibliography.json
   ```

## Advanced Usage

### Working Example

See the implementation in `content/posts/example-post-part-two/`:

```markdown
The mathematical study of communication began with
{{< citation key="shannonMathematicalTheoryCommunication1948" text="a paper on the theory of communication" >}}.

A citation may also appear as a bare number {{< citation key="cyganiakRDF11Concepts2014" >}}.

{{< bibliography >}}
```

### Entry Types and Formatting

The system handles different CSL JSON entry types:

- **Articles**: `"type": "article-journal"` - italicized titles
- **Papers**: `"type": "paper-conference"` - regular titles
- **Webpages**: `"type": "webpage"` - includes access dates
- **Books**: `"type": "book"` - proper container handling

### Built-in Styling

The bibliography includes professional CSS styling:

- Clean reference formatting
- Proper spacing and typography
- Numbered reference list
- Hover effects for links
- Responsive design

## Converting Existing References

Transform manual references to academic citations:

**Before**:

```markdown
Recent studies show AI hallucination rates of 27%.¹

## References
1. Renze, M., & Guven, E. (2024). The effect of sampling temperature...
```

**After**:

```markdown
Recent studies show AI hallucination rates of 27%{{< citation key="renze2024" >}}.

{{< bibliography >}}
```

## Troubleshooting

### Common Issues

**Citation not linking to bibliography**:

- Verify `id` in JSON matches `key` in the `citation` shortcode
- Check that `bibliography.json` exists in post directory
- Ensure JSON is valid with `jq empty bibliography.json`

**Bibliography not rendering**:

- Confirm `{{< bibliography >}}` shortcode is present
- Check `bibliography.json` is in same directory as `index.md`
- Validate JSON syntax

**Numbers not appearing**:

- Verify the `citation` shortcode syntax: `{{< citation key="id" >}}`
- Check that bibliography entry has valid `id` field

### Debug Commands

```bash
# Validate bibliography files
find content -name "bibliography.json" -exec jq empty {} \;

# Check Hugo shortcodes
hugo server --verbose

# Find all citations in content
grep -r "citation key=" content/
```

## Related Documentation

- [Hugo Shortcodes Documentation](https://gohugo.io/content-management/shortcodes/)
- [CSL JSON Schema](https://citeproc-js.readthedocs.io/en/latest/csl-json/markup.html)
- [Page Resources in Hugo](https://gohugo.io/content-management/page-resources/)

---

**Transform your blog into a scholarly publication platform with professional numbered citations and automated bibliography management.**
