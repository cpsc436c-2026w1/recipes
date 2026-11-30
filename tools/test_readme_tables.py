"""The README's tables and the two indexes (index.json, llms.txt) name every recipe folder and every extension folder.
When a recipe or an extension is added, renamed or removed, this fails until every table and index follows."""
import json
import pathlib
import re

ROOT = pathlib.Path(__file__).resolve().parent.parent
README = (ROOT / "README.md").read_text()
RECIPES = sorted(p.parent.name for p in ROOT.glob("*/recipe.toml") if not p.parent.name.startswith("_"))
EXTENSIONS = sorted(f"{p.parent.parent.name}/{p.parent.name}" for p in ROOT.glob("*/ext-*/README.md"))


def rows(heading: str) -> list[list[str]]:
    start = README.index(f"## {heading}")
    end = README.find("\n## ", start + 4)
    lines = [ln for ln in README[start:end if end != -1 else None].splitlines() if ln.startswith("|")]
    cells = [[c.strip() for c in ln.strip().strip("|").split("|")] for ln in lines if not set(ln) <= set("|-: ")]
    return cells[1:]


def named(cell: str) -> set[tuple[str, str]]:
    """(recipe, subfolder) pairs in a cell written as [recipe](recipe/) `a/`, `b/`; [other](other/) ..."""
    out = set()
    for part in cell.split(";"):
        m = re.search(r"\[([a-z0-9-]+)\]\(([a-z0-9-]+)/\)", part)
        if not m:
            continue
        subs = re.findall(r"`([a-z0-9-]+)/`", part[m.end():])
        out |= {(m.group(1), s) for s in subs} or {(m.group(1), "")}
    return out


def test_there_are_recipes_and_extensions_to_check():
    assert len(RECIPES) >= 20 and len(EXTENSIONS) >= 40


def test_shape_table_has_a_row_for_every_recipe():
    in_table = {r for row in rows("Recipes by project shape") for r, _ in named(row[0])}
    assert sorted(set(RECIPES) - in_table) == []


def test_extension_table_names_every_extension_folder_and_every_recipe():
    pairs = set().union(*[named(row[-1]) for row in rows("Recipes by project extension")])
    assert sorted(set(EXTENSIONS) - {f"{r}/{s}" for r, s in pairs if s.startswith("ext-")}) == []
    assert sorted(set(RECIPES) - {r for r, _ in pairs}) == []


def test_tables_name_only_folders_that_exist():
    for heading in ("Recipes by project shape", "Recipes by project extension", "Recipes by problem", "Recipes by design item"):
        for row in rows(heading):
            for cell in row:
                for recipe, sub in named(cell):
                    assert (ROOT / recipe / sub).is_dir(), f"{heading}: {recipe}/{sub}"


def test_problem_and_design_item_tables_are_the_rows_of_index_json():
    index = json.loads((ROOT / "index.json").read_text())
    for heading, key in (("Recipes by problem", "problems"), ("Recipes by design item", "design_items")):
        table = rows(heading)
        assert len(table) == len(index[key])
        for row, entry in zip(table, index[key]):
            folders = {f"{r}/{s}" if s.startswith("ext-") else r for r, s in named(row[-1])}
            assert folders == set(entry["folders"]), row[0]


def test_every_folder_is_in_a_problem_or_design_item_row_of_index_json():
    index = json.loads((ROOT / "index.json").read_text())
    covered = {f for key in ("problems", "design_items") for entry in index[key] for f in entry["folders"]}
    assert sorted((set(RECIPES) | set(EXTENSIONS)) - covered) == []
    assert sorted(r["folder"] for r in index["recipes"]) == RECIPES


def test_llms_txt_names_every_recipe_and_every_extension():
    llms = (ROOT / "llms.txt").read_text()
    assert [f for f in RECIPES + EXTENSIONS if f"/main/{f}/README.md" not in llms] == []


def test_every_recipe_readme_names_its_own_extensions():
    for ext in EXTENSIONS:
        recipe, folder = ext.split("/")
        assert folder in (ROOT / recipe / "README.md").read_text(), ext


# Package names as the recipes' pyproject.toml files declare them, and the name the Packages table gives each.
PACKAGE_LABELS = {
    "boto3": "boto3", "moto": "moto", "pytest": "pytest", "behave": "behave", "pydantic": "Pydantic", "httpx": "HTTPX",
    "duckdb": "DuckDB", "dspy": "DSPy", "gepa": "GEPA", "scipy": "SciPy", "numpy": "NumPy", "mcp": "MCP Python SDK",
    "querychat": "querychat", "shiny": "Shiny for Python", "chatlas": "chatlas", "pandas": "pandas",
    "opensearch-py": "opensearch-py", "pyiceberg": "PyIceberg", "pyarrow": "PyArrow", "sqlglot": "sqlglot",
    "openai": "OpenAI Python library", "strands-agents": "Strands Agents", "pydantic-ai-slim": "Pydantic AI",
    "inspect-ai": "Inspect", "agent-client-protocol": "agent-client-protocol", "logfire": "Logfire",
    "pydantic-settings": "pydantic-settings", "playwright": "Playwright", "marimo": "marimo", "pyyaml": "PyYAML",
    "uvicorn": "uvicorn", "tzdata": "tzdata",
}
LOCAL_PACKAGES = {"gateway"}      # llm-gateway's own ext-deploy code, installed for its offline tests


def declared_packages() -> dict[str, set[str]]:
    import tomllib
    out: dict[str, set[str]] = {}
    for f in ROOT.glob("*/pyproject.toml"):
        if f.parent.name.startswith("_"):
            continue
        project = tomllib.loads(f.read_text())
        wanted = project["project"].get("dependencies", []) + [
            x for group in project.get("dependency-groups", {}).values() for x in group if isinstance(x, str)]
        for req in wanted:
            out.setdefault(re.match(r"[A-Za-z0-9_.\-]+", req).group(0).lower(), set()).add(f.parent.name)
    return out


def test_packages_table_names_every_package_a_recipe_declares():
    start = README.index("## Packages")
    used, unused = README[start:README.index("### Worth looking into")], README[README.index("### Worth looking into"):]
    declared = declared_packages()
    assert sorted(set(declared) - set(PACKAGE_LABELS) - LOCAL_PACKAGES) == [], "add the package to the table and to PACKAGE_LABELS"
    for package, label in PACKAGE_LABELS.items():
        if package in declared:
            assert label in used, f"{package} is declared by {sorted(declared[package])} and missing from the Packages table"
            assert f"[{label}]" not in unused, f"{label} is used by a recipe and still listed as not used"


def test_packages_table_names_the_recipes_that_declare_each_package():
    rows_ = [r for r in rows("Packages") if len(r) == 3]
    declared = declared_packages()
    for package in ("pydantic", "httpx", "duckdb", "mcp", "sqlglot", "pyarrow", "pydantic-settings", "playwright", "pyyaml", "uvicorn", "tzdata", "opensearch-py"):
        row = next(r for r in rows_ if f"[{PACKAGE_LABELS[package]}]" in r[0])
        named_recipes = {x for x in re.findall(r"[a-z0-9]+(?:-[a-z0-9]+)*", row[2]) if x in RECIPES}
        assert named_recipes == declared[package], package
