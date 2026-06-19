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


def _linkify_multi(value):
    """Linkify a value that may be a single item or a list (e.g. conformsTo)."""
    if isinstance(value, list):
        return "<br>".join(_linkify(v) for v in value)
    return _linkify(value)


def _strip_prefix(value):
    """Remove namespace prefix from a string, list, or URI."""
    if isinstance(value, list):
        return " | ".join(_strip_prefix(v) for v in value)
    if not isinstance(value, str) or not value:
        return str(value) if value else ""
    if value.startswith("http"):
        fragment = value.split("#")[-1] if "#" in value else ""
        return fragment or value.rstrip("/").split("/")[-1]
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
        "description": dist.get("description", ""),
        "type": _strip_prefix(dist.get("@type", "")),
        "content_url": dist.get("contentUrl", ""),
        "content_url_html": _linkify(dist.get("contentUrl", "")),
        "encoding_format": dist.get("encodingFormat", ""),
        "sha256": dist.get("sha256", ""),
        "md5": dist.get("md5", ""),
        "includes": dist.get("includes", ""),
        "contained_in": contained_in,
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


def _parse_transform(raw_transform):
    """Extract separator from a transform spec (dict or list of dicts)."""
    if not raw_transform:
        return ""
    items = raw_transform if isinstance(raw_transform, list) else [raw_transform]
    for item in items:
        if isinstance(item, dict):
            sep = item.get("separator", "")
            if sep:
                return sep
    return ""


def _parse_field(field):
    source = field.get("source") or field.get("references") or {}
    file_ref = ""
    column = ""
    source_kind = ""

    if isinstance(source, dict):
        fo = source.get("fileObject") or source.get("fileSet")
        if fo:
            file_ref = _id_of(fo)
            source_kind = "file"

        src_field = source.get("field")
        if src_field:
            file_ref = _id_of(src_field)
            source_kind = "field"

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

    sub_fields = [_parse_field(sf) for sf in _as_list(field.get("subField"))]

    # Constant value — mutually exclusive with source
    value = field.get("value", "")

    # Separator from transform (e.g. CSV multi-value splitting)
    separator = _parse_transform(field.get("transform"))

    # Semantic alignment
    equivalent_property = _strip_prefix(field.get("equivalentProperty", ""))

    return {
        "id": field.get("@id", ""),
        "name": field.get("name", ""),
        "description": field.get("description", ""),
        "data_type": data_type,
        "data_type_url": _data_type_url(data_type),
        "equivalent_property": equivalent_property,
        "examples": ", ".join(str(e) for e in examples),
        "source_file": file_ref,
        "source_column": column,
        "source_kind": source_kind,
        "value": str(value) if value else "",
        "separator": separator,
        "sub_fields": sub_fields,
        "repeated": field.get("repeated", False),
        "is_array": field.get("isArray", False),
    }


def _parse_record_set(rs):
    fields = [_parse_field(f) for f in _as_list(rs.get("field"))]
    data = _as_list(rs.get("data"))
    data_type = _strip_prefix(rs.get("dataType", ""))
    # An enumeration RecordSet carries sc:Enumeration as its dataType
    is_enumeration = "Enumeration" in data_type
    return {
        "id": rs.get("@id", ""),
        "name": rs.get("name", ""),
        "description": rs.get("description", ""),
        "key": _strip_prefix(rs.get("key", "")),
        "data_type": data_type,
        "is_enumeration": is_enumeration,
        "fields": fields,
        "data_sample": data[:5],
        "data_total": len(data),
    }


def _parse_publisher(pub):
    if not pub:
        return ""
    if isinstance(pub, str):
        return pub
    name = pub.get("name", "")
    url = pub.get("url", "")
    if url and _is_url(url):
        return f'<a href="{url}" target="_blank">{name or url}</a>'
    return name


def _parse_dataset(raw):
    conforms_raw = raw.get("conformsTo", raw.get("dct:conformsTo", ""))
    return {
        "id": raw.get("@id", ""),
        "name": raw.get("name", ""),
        "description": raw.get("description", ""),
        "type": _strip_prefix(raw.get("@type", "")),
        "version": raw.get("version", ""),
        "license": _linkify(raw.get("license", "")),
        "url": _linkify(raw.get("url", "")),
        "date_published": raw.get("datePublished", ""),
        "date_created": raw.get("dateCreated", ""),
        "date_modified": raw.get("dateModified", ""),
        "in_language": ", ".join(_as_list(raw.get("inLanguage", []))),
        "publisher": _parse_publisher(raw.get("publisher")),
        "cite_as": _linkify(raw.get("citeAs", "")),
        "keywords": _as_list(raw.get("keywords")),
        "conforms_to": _linkify_multi(conforms_raw),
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
        conforms_raw = raw.get("conformsTo", raw.get("dct:conformsTo", ""))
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
            "conforms_to": _linkify_multi(conforms_raw),
            "creators": [_parse_person(p) for p in _as_list(raw.get("creator"))],
        }
        datasets = [_parse_dataset(d) for d in _as_list(raw.get("hasPart"))]
        mode = "tool"
    else:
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
