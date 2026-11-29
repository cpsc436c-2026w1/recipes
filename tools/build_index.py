#!/usr/bin/env python3
"""Build index.json from every recipe.toml, for tools and coding assistants (for example an MCP tool `find_recipe`).

    python3 tools/build_index.py          # writes index.json at the repo root

Each entry carries the fields an assistant needs to choose a recipe and point a student at it: name, summary, task,
format, project shapes and extensions it serves, lectures, the practices it teaches (each with its source), the
reusable files, how to validate it, the commands and the cost of one run. The README of the folder is the recipe;
`readme` links to it.
"""
import json
import pathlib
import tomllib

ROOT = pathlib.Path(__file__).resolve().parent.parent
KEEP = ["name", "summary", "task", "format", "shapes", "extensions", "lectures", "core", "secondary",
        "practices", "instruments", "validates", "commands", "cost_one_run", "region", "constraints"]


def table_from_readme(root: pathlib.Path, heading: str, key: str) -> list[dict]:
    """Rows of a README table that maps something to recipe folders: `key` is the first column's name in index.json."""
    import re
    lines = (root / "README.md").read_text().splitlines()
    try:
        start = lines.index(heading)
    except ValueError:
        return []
    out = []
    for line in lines[start + 1:]:
        if line.startswith("## "):
            break
        if not line.startswith("| ") or line.startswith("|---"):
            continue
        first, where = [c.strip() for c in line.strip().strip("|").split("|")[:2]]
        folders = []
        for m in re.finditer(r"\[([a-z0-9-]+)\]\([a-z0-9-]+/\)(?: `([a-z0-9-]+)/`)?", where):
            folders.append(m.group(1) + ("/" + m.group(2) if m.group(2) and m.group(2) != "main" else ""))
        if folders:  # the header row names no folder
            out.append({key: first, "folders": folders})
    return out


def problems_from_readme(root: pathlib.Path) -> list[dict]:
    """Rows of the README's "Recipes by problem" table: the problem and the recipe folders it points to."""
    return table_from_readme(root, "## Recipes by problem", "problem")


def design_items_from_readme(root: pathlib.Path) -> list[dict]:
    """Rows of the README's "Recipes by design item" table: the part a design names and the folders that show it."""
    return table_from_readme(root, "## Recipes by design item", "item")


def build_entries(root: pathlib.Path) -> list[dict]:
    entries = []
    problems = []
    for manifest in sorted(root.glob("*/recipe.toml")):
        folder = manifest.parent.name
        if folder.startswith("_"):
            continue  # the template is not a recipe
        data = tomllib.loads(manifest.read_text())
        recipe_dir = manifest.parent.resolve()
        paths = list(data["instruments"]["files"])
        paths.extend(data.get("representatives", {}).values())
        paths.extend(extension["folder"] for extension in data.get("extension", {}).values()
                     if "folder" in extension)
        for name in paths:
            relative = pathlib.Path(name)
            path = recipe_dir / relative
            if relative.is_absolute() or not path.resolve().is_relative_to(recipe_dir):
                problems.append(f"{folder}/recipe.toml: {name!r} must stay inside the recipe")
            elif not path.exists():
                problems.append(f"{folder}/recipe.toml: {name!r} does not exist")
        entry = {key: data[key] for key in KEEP if key in data}
        entry["folder"] = folder
        entry["readme"] = f"{folder}/README.md"
        entries.append(entry)
    if problems:
        raise ValueError("\n".join(problems))
    return entries


if __name__ == "__main__":
    try:
        entries = build_entries(ROOT)
    except ValueError as exc:
        raise SystemExit(str(exc)) from exc
    (ROOT / "index.json").write_text(json.dumps({"recipes": entries, "problems": problems_from_readme(ROOT),
                                               "design_items": design_items_from_readme(ROOT)}, indent=2, ensure_ascii=False) + "\n")
    print(f"index.json: {len(entries)} recipes")
