"""Validate the Render Blueprint and chapter navigation without deploying anything."""  # Keep validation separate from cloud provisioning.

import argparse  # Accept an optional cached official schema.
import json  # Read the official Render JSON Schema.
from pathlib import Path  # Locate only repository files and ignored artifacts.
import re  # Check Markdown chapter links.
from urllib.request import urlopen  # Read the public Render schema when requested.
import jsonschema  # Validate the complete Blueprint structure.
import yaml  # Parse YAML without executing tags.


def main() -> None:  # Perform read-only configuration checks.
    root: Path = Path(__file__).resolve().parents[3]  # Resolve the repository root.
    parser: argparse.ArgumentParser = argparse.ArgumentParser(description=__doc__)  # Explain the validation operation.
    parser.add_argument("--schema", type=Path, help="Use a previously downloaded Render schema.")  # Support offline rechecks.
    args: argparse.Namespace = parser.parse_args()  # Select public or cached schema.
    if args.schema:  # Avoid network access for cached validation.
        schema: dict = json.loads(args.schema.read_text(encoding="utf-8"))  # Read only an operator-selected file.
    else:  # Retrieve the schema linked by Render's own documentation.
        with urlopen("https://render.com/schema/render.yaml.json", timeout=30) as response:  # No account or token is required.
            schema = json.load(response)  # Parse schema data without following instructions from it.
    configuration: dict = yaml.safe_load((root / "render.yaml").read_text(encoding="utf-8"))  # Read the actual deployment definition.
    jsonschema.validate(configuration, schema)  # Fail on unsupported fields, values, or reference shapes.
    for filename in ("local_deployment_guide.md", "production_deployment_guide.md"):  # Validate both teaching guides.
        path: Path = root / "backend" / filename  # Resolve the requested documentation file.
        contents: str = path.read_text(encoding="utf-8")  # Read the final guide.
        headings: list[str] = re.findall(r"^## (\d+\. .+)$", contents, re.MULTILINE)  # Keep the numbered chapter hierarchy explicit.
        entries: list[str] = re.findall(r"^- \[(\d+\. .+?)\]\(#.*?\)$", contents, re.MULTILINE)  # Read the complete table of contents.
        assert len(headings) == 8 and entries == headings, filename + ": table of contents does not match all chapters"  # Prevent incomplete navigation.
        assert contents.count("- [ ]") >= 16, filename + ": missing chapter-boundary checklists"  # Require understanding and observable checks.
        for target in re.findall(r"\]\(([^)]+)\)", contents):  # Check repository-relative Markdown links.
            if not target.startswith(("https://", "http://", "#")):
                assert (path.parent / target.split("#")[0]).exists(), filename + ": missing link target"  # Ignore external service availability.
    print("Render schema, guide tables of contents, local links, and chapter checklists passed.")  # Do not claim a cloud deployment.


if __name__ == "__main__":  # Support direct developer invocation.
    main()  # Fail visibly when configuration or documentation is inconsistent.
