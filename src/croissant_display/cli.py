"""Command-line interface for croissant-display."""

import argparse
import logging
import sys
from pathlib import Path

from jinja2 import Environment, FileSystemLoader

from . import __version__
from .parser import parse

_TEMPLATES_DIR = Path(__file__).parent / "templates"


def _validate(path: Path) -> dict:
    """Run mlcroissant validation. Returns a dict for the template."""
    try:
        import mlcroissant as mlc
    except ImportError:
        return {"available": False, "valid": None, "errors": [], "warnings": []}

    # Suppress the library's verbose INFO logging during validation
    logging.disable(logging.WARNING)
    try:
        ds = mlc.Dataset(path)
        errors = sorted(ds.metadata.issues.errors)
        warnings = sorted(ds.metadata.issues.warnings)
        return {
            "available": True,
            "valid": len(errors) == 0,
            "errors": errors,
            "warnings": warnings,
        }
    except Exception as exc:
        msg = str(exc)
        # ValidationError message: "ValidationError Found the following N error(s):\n  -  err"
        lines = [ln.strip().lstrip("- ") for ln in msg.splitlines() if ln.strip().startswith("-")]
        return {
            "available": True,
            "valid": False,
            "errors": lines or [msg],
            "warnings": [],
        }
    finally:
        logging.disable(logging.NOTSET)


def convert(input_path: Path, output_path: Path) -> None:
    ctx = parse(input_path)
    ctx["validation"] = _validate(input_path)

    env = Environment(
        loader=FileSystemLoader(str(_TEMPLATES_DIR)),
        autoescape=False,
    )
    template = env.get_template("croissant.html.j2")

    output_path.write_text(template.render(**ctx, version=__version__), encoding="utf-8")
    print(f"Written: {output_path}")


def main(argv=None):
    parser = argparse.ArgumentParser(
        description="Convert a Croissant JSON-LD file to human-readable HTML.",
        formatter_class=argparse.ArgumentDefaultsHelpFormatter,
    )
    parser.add_argument("input", type=Path, help="Path to croissant.jsonld")
    parser.add_argument(
        "-o", "--output", type=Path, default=None,
        help="Output HTML file (default: <input stem>.html beside the input file)",
    )
    args = parser.parse_args(argv)

    if not args.input.exists():
        sys.exit(f"Error: file not found: {args.input}")

    output = args.output or args.input.with_suffix(".html")
    convert(args.input, output)


if __name__ == "__main__":
    main()
