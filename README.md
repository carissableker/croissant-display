# croissant-display 🥐

A CLI tool that converts [Croissant](https://mlcommons.org/croissant/) JSON-LD metadata files into human-readable HTML pages.

## Features

- Visual hierarchy showing the full entity tree (`SoftwareSourceCode → sc:Dataset → cr:RecordSet → cr:Field`)
- Parent→child relation connectors with property and type labels (`hasPart → sc:Dataset`, `cr:recordSet → cr:RecordSet`, etc.)
- ⓘ info icons with tooltips linking to schema.org / Dublin Core / Croissant spec definitions
- Validation badge powered by [mlcroissant](https://github.com/mlcommons/croissant/tree/main/python/mlcroissant) — shows ✓ Valid, ⚠ warnings, or ✗ errors inline in the page
- Handles both standard `sc:Dataset` root files and `SoftwareSourceCode + hasPart` (BioCypher-style) files
- Supports FileSets (`containedIn`, `includes`), inline `data` arrays, `subField` nesting, cross-RecordSet joins, and enumeration RecordSets

## Installation

Requires [uv](https://github.com/astral-sh/uv).

```bash
uv sync
```

## Usage

```bash
uv run croissant-display path/to/croissant.jsonld
# output: path/to/croissant.html

uv run croissant-display path/to/croissant.jsonld -o output.html
```

## Run all examples

```bash
find examples -name "*.jsonld" | sort | xargs -I{} uv run croissant-display "{}"
```

## Examples

The `examples/` directory contains:

| Directory | Description |
|-----------|-------------|
| `collectri/` | [CollecTRI BioCypher adapter](https://github.com/biocypher/collectri) — `SoftwareSourceCode + hasPart` style |
| `titanic/` | Classic Titanic passenger dataset |
| `movielens/` | MovieLens ratings dataset |
| `bigcode-the-stack/` | BigCode The Stack code dataset |
| `coco2014-mini/` | COCO 2014 image dataset (mini) |
| `credit-g/` | German credit dataset |
| `huggingface-mnist/` | HuggingFace MNIST |
| `pass-mini/` | PASS image dataset (mini) |
| `simple-join/` | Cross-RecordSet join example |
| `recipes/` | MLCommons spec recipe examples (minimal, enum, FileSets, transforms, …) |
