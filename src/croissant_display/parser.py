"""Parse a Croissant JSON-LD file into a template-ready data structure."""

import json
from pathlib import Path
from urllib.parse import urlparse


def _as_list(value):
    """Normalise a value that may be a single item or a list."""
    if value is None:
        return []
    return value if isinstance(value, list) else [value]


def _is_url(text):
    try:
        result = urlparse(str(text))
        return result.scheme in ("http", "https")
    except Exception:
        return False


def _linkify(value):
    """Return an HTML anchor if value looks like a URL, otherwise plain text."""
    s = str(value)
    if _is_url(s):
        return f'<a href="{s}" target="_blank">{s}</a>'
    return s


def _strip_prefix(value):
    """Remove a namespace prefix like 'sc:' or 'cr:' from a type string."""
    if isinstance(value, str) and ":" in value:
        return value.split(":", 1)[1]
    return value


def _parse_person(obj):
    return {
        "name": obj.get("name", ""),
        "affiliation": obj.get("affiliation", ""),
        "identifier": obj.get("identifier", ""),
        "identifier_url": _linkify(obj.get("identifier", "")),
    }


def _parse_distribution(dist):
    return {
        "id": dist.get("@id", ""),
        "name": dist.get("name", ""),
        "content_url": dist.get("contentUrl", ""),
        "content_url_html": _linkify(dist.get("contentUrl", "")),
        "encoding_format": dist.get("encodingFormat", ""),
        "sha256": dist.get("sha256", ""),
        "type": _strip_prefix(dist.get("@type", "")),
    }


_SCHEMA_ORG_BASE = "https://schema.org/"
_SCHEMA_ORG_TYPES = {
    "Text", "Integer", "Float", "Boolean", "Date", "DateTime",
    "Time", "URL", "Number",
}

def _data_type_url(data_type):
    if data_type in _SCHEMA_ORG_TYPES:
        return f"{_SCHEMA_ORG_BASE}{data_type}"
    return ""


def _parse_field(field):
    source = field.get("source", {})
    file_ref = ""
    column = ""
    if isinstance(source, dict):
        fo = source.get("fileObject", source.get("fileSet", {}))
        if isinstance(fo, dict):
            file_ref = fo.get("@id", "")
        extract = source.get("extract", {})
        if isinstance(extract, dict):
            column = extract.get("column", extract.get("jsonPath", ""))

    examples = _as_list(field.get("examples"))
    return {
        "id": field.get("@id", ""),
        "name": field.get("name", ""),
        "description": field.get("description", ""),
        "data_type": _strip_prefix(field.get("dataType", "")),
        "data_type_url": _data_type_url(_strip_prefix(field.get("dataType", ""))),
        "examples": ", ".join(str(e) for e in examples),
        "source_file": file_ref,
        "source_column": column,
        "repeated": field.get("repeated", False),
    }


def _parse_record_set(rs):
    fields = [_parse_field(f) for f in _as_list(rs.get("field"))]
    return {
        "id": rs.get("@id", ""),
        "name": rs.get("name", ""),
        "description": rs.get("description", ""),
        "fields": fields,
    }


def parse(path: Path) -> dict:
    """Parse a Croissant JSON-LD file and return a template context dict."""
    with open(path, encoding="utf-8") as fh:
        raw = json.load(fh)

    raw_json_pretty = json.dumps(raw, indent=2, ensure_ascii=False)

    # --- Top-level tool metadata ---
    tool = {
        "name": raw.get("name", ""),
        "description": raw.get("description", ""),
        "version": raw.get("version", raw.get("softwareVersion", "")),
        "license": _linkify(raw.get("license", "")),
        "code_repository": _linkify(raw.get("codeRepository", "")),
        "programming_language": raw.get("programmingLanguage", ""),
        "target_product": raw.get("targetProduct", ""),
        "cite_as": raw.get("citeAs", ""),
        "keywords": _as_list(raw.get("keywords")),
        "type": _strip_prefix(raw.get("@type", "")),
        "conforms_to": _linkify(raw.get("dct:conformsTo", "")),
        "creators": [_parse_person(p) for p in _as_list(raw.get("creator"))],
    }

    # --- Embedded datasets (hasPart — single object or list) ---
    def _parse_dataset(dataset_raw):
        return {
            "name": dataset_raw.get("name", ""),
            "description": dataset_raw.get("description", ""),
            "version": dataset_raw.get("version", ""),
            "license": _linkify(dataset_raw.get("license", "")),
            "url": _linkify(dataset_raw.get("url", "")),
            "date_published": dataset_raw.get("datePublished", ""),
            "cite_as": _linkify(dataset_raw.get("citeAs", "")),
            "keywords": _as_list(dataset_raw.get("keywords")),
            "conforms_to": _linkify(dataset_raw.get("dct:conformsTo", "")),
            "creators": [_parse_person(p) for p in _as_list(dataset_raw.get("creator"))],
            "distributions": [_parse_distribution(d) for d in _as_list(dataset_raw.get("distribution"))],
            "record_sets": [_parse_record_set(rs) for rs in _as_list(dataset_raw.get("recordSet"))],
        }

    datasets = [_parse_dataset(d) for d in _as_list(raw.get("hasPart"))]

    return {
        "tool": tool,
        "datasets": datasets,
        "raw_json": raw_json_pretty,
        "source_file": path.name,
    }
