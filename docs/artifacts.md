# Artifact blocks

Study bodies and agent answers share one block format.

## Text

Ordinary Markdown. Rendered with a tight HTML allow-list.

## Chart

````markdown
```chart
{
  "chart_type": "line",
  "title": "Retention by cohort week",
  "x": ["W0", "W1", "W2", "W3"],
  "series": [
    {"name": "Control", "data": [100, 42, 31, 26]},
    {"name": "Treatment", "data": [100, 45, 34, 29]}
  ],
  "y_label": "% retained",
  "source": "Internal demo"
}
```
````

`chart_type` may be `bar`, `line`, `pie` or `doughnut`. Series lengths must match `x`.

## Table

````markdown
```table
{
  "columns": ["Market", "Lift"],
  "rows": [["ES", "2.1%"], ["DE", "−0.3%"]],
  "caption": "New-buyer lift"
}
```
````

## Resources

Links resolved against published content (or external URLs that appeared in tool results for the agent):

````markdown
```resources
[
  {"kind": "story", "slug": "metrics-framework"},
  {"kind": "study", "slug": "retention-readout"},
  {"kind": "external", "url": "https://www.ine.es/", "title": "INE"}
]
```
````

Valid kinds: `experience`, `skill`, `tool`, `education`, `certification`, `story`, `study`, `page`, `external`.
