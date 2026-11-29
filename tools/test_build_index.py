"""A generated index must never advertise a missing or out-of-recipe file."""
import pathlib
import sys

import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from build_index import build_entries  # noqa: E402


def test_instrument_paths_must_resolve_inside_the_recipe(tmp_path):
    recipe = tmp_path / "example"
    recipe.mkdir()
    manifest = recipe / "recipe.toml"
    (recipe / "handler.py").touch()
    (recipe / "support").mkdir()
    (tmp_path / "outside.py").touch()
    manifest.write_text('[instruments]\nfiles = ["handler.py", "support/"]\n')
    assert build_entries(tmp_path)[0]["instruments"]["files"] == ["handler.py", "support/"]

    manifest.write_text('[instruments]\nfiles = ["missing.py", "../outside.py"]\n')
    with pytest.raises(ValueError) as exc:
        build_entries(tmp_path)
    assert str(exc.value).splitlines() == [
        "example/recipe.toml: 'missing.py' does not exist",
        "example/recipe.toml: '../outside.py' must stay inside the recipe",
    ]



def test_representative_and_extension_paths_are_checked(tmp_path):
    recipe = tmp_path / "example"
    recipe.mkdir()
    manifest = recipe / "recipe.toml"
    manifest.write_text("""[instruments]
files = []
[representatives]
lakehouse = "rep-lakehouse/"
[extension.backfill]
folder = "../backfill/"
""")
    with pytest.raises(ValueError) as exc:
        build_entries(tmp_path)
    assert str(exc.value).splitlines() == [
        "example/recipe.toml: 'rep-lakehouse/' does not exist",
        "example/recipe.toml: '../backfill/' must stay inside the recipe",
    ]


def test_problems_from_readme(tmp_path):
    """The README's "Recipes by problem" rows become index.json problems with their folders."""
    from build_index import problems_from_readme
    (tmp_path / "README.md").write_text(
        "## Recipes by problem\n\n| Problem | Recipe and folder |\n|---|---|\n"
        "| Late events | [cdc-to-lake](cdc-to-lake/) `ext-scheduled-merge/` |\n"
        "| Two writers | [concurrency-correctness](concurrency-correctness/) `main/` |\n\n## Before you start\n")
    assert problems_from_readme(tmp_path) == [
        {"problem": "Late events", "folders": ["cdc-to-lake/ext-scheduled-merge"]},
        {"problem": "Two writers", "folders": ["concurrency-correctness"]},
    ]


def test_design_items_from_readme(tmp_path):
    """The README's "Recipes by design item" rows become index.json design_items; `main/` means the recipe folder."""
    from build_index import design_items_from_readme
    (tmp_path / "README.md").write_text(
        "## Recipes by design item\n\n| Design item | Recipe and folder |\n|---|---|\n"
        "| Compaction job | [cdc-to-lake](cdc-to-lake/) `ext-maintenance/` |\n"
        "| Kinesis stream | [streaming-ingestion](streaming-ingestion/) `main/` |\n\n## Before you start\n")
    assert design_items_from_readme(tmp_path) == [
        {"item": "Compaction job", "folders": ["cdc-to-lake/ext-maintenance"]},
        {"item": "Kinesis stream", "folders": ["streaming-ingestion"]},
    ]
