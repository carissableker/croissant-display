"""Parse a Croissant JSON-LD file into a template-ready data structure."""

import json
from pathlib import Path
from urllib.parse import urlparse


def _as_list(value):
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
    if not value:
        return ""
    s = str(value)
    if _is_url(s):
        return f'<a href="{s}" target="_blank">{s}</a>'
    return s


def _strip_prefix(value):
    """Remove namespace prefix from a string, list, or URI."""
    if isinstance(value, list):
        return " | ".join(_strip_prefix(v) for v in value)
    if not isinstance(value, str) or not value:
        return str(value) if value else ""
    # Full URI — return last path segment or fragment
    if value.startswith("http"):
        fragment = value.split("#")[-1] if "#" in value else ""
        return fragment or value.rstrip("/").split("/")[-1]
    # Prefixed name like "sc:Text" or "cr:FileObject"
    if ":" in value:
        return value.split(":", 1)[1]
    return value


def _parse_person(obj):
    if isinstance(obj, str):
        return {"name": obj, "affiliation": "", "identifier": ""}
    return {
        "name": obj.get("name", ""),
        "affiliation": obj.get("affiliation", ""),
        "identifier": obj.get("identifier", ""),
    }


def _id_of(obj):
    """Return @id string from a dict or the string itself."""
    if isinstance(obj, dict):
        return obj.get("@id", "")
    return str(obj) if obj else ""


def _parse_distribution(dist):
    contained_raw = dist.get("containedIn")
    if isinstance(contained_raw, list):
        contained_in = ", ".join(_id_of(c) for c in contained_raw)
    else:
        contained_in = _id_of(contained_raw) if contained_raw else ""

    return {
        "id": dist.get("@id", ""),
        "name": dist.get("name", ""),
        "type": _strip_prefix(dist.get("@type", "")),
        "content_url": dist.get("contentUrl", ""),
        "content_url_html": _linkify(dist.get("contentUrl", "")),
        "encoding_format": dist.get("encodingFormat", ""),
        "sha256": dist.get("sha256", ""),
        "includes": dist.get("includes", ""),      # FileSet glob pattern
        "contained_in": contained_in,              # parent archive / directory
        "content_size": dist.get("contentSize", ""),
    }


_SCHEMA_ORG_TYPES = {
    "Text", "Integer", "Float", "Boolean", "Date", "DateTime",
    "Time", "URL", "Number",
}


def _data_type_url(data_type_str):
    """Return schema.org URL for the first recognisable type in the string."""
    first = data_type_str.split("|")[0].strip()
    if first in _SCHEMA_ORG_TYPES:
        return f"https://schema.org/{first}"
    return ""


def _parse_field(field):
    source = field.get("source") or field.get("references") or {}
    file_ref = ""
    column = ""
    source_kind = ""

    if isinstance(source, dict):
        # File-based extraction: fileObject or fileSet
        fo = source.get("fileObject") or source.get("fileSet")
        if fo:
            file_ref = _id_of(fo)
            source_kind = "file"

        # Cross-RecordSet field reference (join)
        src_field = source.get("field")
        if src_field:
            file_ref = _id_of(src_field)
            source_kind = "field"

        # Extractor: column, jsonPath, or fileProperty
        extract = source.get("extract") or {}
        if isinstance(extract, dict):
            column = (
                extract.get("column")
                or extract.get("jsonPath")
                or extract.get("fileProperty")
                or ""
            )
    elif isinstance(source, str):
        file_ref = source
        source_kind = "field"

    raw_data_type = field.get("dataType", "")
    data_type = _strip_prefix(raw_data_type)

    examples = _as_list(field.get("examples"))

    # Recurse into subFields if present
    sub_fields = [_parse_field(sf) for sf in _as_list(field.get("subField"))]

    return {
        "id": field.get("@id", ""),
        "name": field.get("name", ""),
        "description": field.get("description", ""),
        "data_type": data_type,
        "data_type_url": _data_type_url(data_type),
        "examples": ", ".join(str(e) for e in examples),
        "source_file": file_ref,
        "source_column": column,
        "source_kind": source_kind,  # "file", "field", or ""
        "sub_fields": sub_fields,
        "repeated": field.get("repeated", False),
    }


def _parse_record_set(rs):
    fields = [_parse_field(f) for f in _as_list(rs.get("field"))]
    data = _as_list(rs.get("data"))
    return {
        "id": rs.get("@id", ""),
        "name": rs.get("name", ""),
        "description": rs.get("description", ""),
        "key": _strip_prefix(rs.get("key", "")),
        "data_type": _strip_prefix(rs.get("dataType", "")),
        "fields": fields,
        "data_sample": data[:5],    # first 5 inline rows for display
        "data_total": len(data),
    }


def _parse_dataset(raw):
    return {
        "id": raw.get("@id", ""),
        "name": raw.get("name", ""),
        "description": raw.get("description", ""),
        "type": _strip_prefix(raw.get("@type", "")),
        "version": raw.get("version", ""),
        "license": _linkify(raw.get("license", "")),
        "url": _linkify(raw.get("url", "")),
        "date_published": raw.get("datePublished", ""),
        "cite_as": _linkify(raw.get("citeAs", "")),
        "keywords": _as_list(raw.get("keywords")),
        # "conformsTo" is the short alias used in all standard Croissant files;
        # fall back to the fully-prefixed key used in some older files.
        "conforms_to": _linkify(
            raw.get("conformsTo", raw.get("dct:conformsTo", ""))
        ),
        "is_live": raw.get("isLiveDataset", False),
        "creators": [_parse_person(p) for p in _as_list(raw.get("creator"))],
        "distributions": [
            _parse_distribution(d) for d in _as_list(raw.get("distribution"))
        ],
        "record_sets": [
            _parse_record_set(rs) for rs in _as_list(raw.get("recordSet"))
        ],
    }


def parse(path: Path) -> dict:
    """Parse a Croissant JSON-LD file and return a template context dict."""
    with open(path, encoding="utf-8") as fh:
        raw = json.load(fh)

    raw_json_pretty = json.dumps(raw, indent=2, ensure_ascii=False)

    root_type = raw.get("@type", "")
    root_type_str = " ".join(root_type) if isinstance(root_type, list) else root_type
    is_tool = "SoftwareSourceCode" in root_type_str

    if is_tool:
        # BioCypher-style: root is SoftwareSourceCode, datasets live in hasPart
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
            "type": _strip_prefix(root_type),
            "conforms_to": _linkify(
                raw.get("conformsTo", raw.get("dct:conformsTo", ""))
            ),
            "creators": [_parse_person(p) for p in _as_list(raw.get("creator"))],
        }
        datasets = [_parse_dataset(d) for d in _as_list(raw.get("hasPart"))]
        mode = "tool"
    else:
        # Standard Croissant: root IS the dataset
        tool = None
        datasets = [_parse_dataset(raw)]
        mode = "dataset"

    hero_name = tool["name"] if tool else (datasets[0]["name"] if datasets else "")
    hero_description = tool["description"] if tool else (datasets[0]["description"] if datasets else "")

    return {
        "tool": tool,
        "datasets": datasets,
        "mode": mode,
        "hero_name": hero_name,
        "hero_description": hero_description,
        "raw_json": raw_json_pretty,
        "source_file": path.name,
    }
