# croissant-display

A CLI tool that converts [Croissant](https://mlcommons.org/croissant/) JSON-LD metadata files into human-readable HTML pages.

## Features

- Visual hierarchy showing the full entity tree (e.g. `SoftwareSourceCode → sc:Dataset → cr:RecordSet → cr:Field`)
- Parent→child relation connectors with property and type labels (`hasPart → sc:Dataset`, `cr:recordSet → cr:RecordSet`, etc.)
- ⓘ info icons with tooltips linking to schema.org / Dublin Core / Croissant spec definitions
- Clickable dataset name links that scroll to the relevant section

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

## Example

The `examples/collectri/` directory contains the [CollecTRI BioCypher adapter](https://github.com/biocypher/collectri) Croissant metadata as a worked example.

```bash
uv run croissant-display examples/collectri/croissant.jsonld
```
