---
type: regex
target:
  source: file
  path: sllmwiki/narratives/manifest.yaml
pattern: 'template: tag_overview\n(?:  [^\n]*\n)*?  tags:\n    primary: \[caching'
---

The run starts a tag overview on the caching tag, where the repeated terms meet, not on a root or a leaf. Other keys, such as `owns`, may come between `template` and `tags`.
