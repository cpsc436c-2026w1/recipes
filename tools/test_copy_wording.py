"""Where copied files go: one rule, the same in every place that speaks of copying.

A recipe runs unchanged only in its own folder of a clone. What a team takes goes into the team's existing repository
structure (`src/`, `scripts/`, `sim/`, `features/`, `tests/`), not into a copy of the recipe's folders. The rule is
written once, in the root README section "Where recipe parts go in your repository"; every "Copy and test in your
project" section points to it.
"""
import pathlib
import re

ROOT = pathlib.Path(__file__).resolve().parent.parent
ANCHOR = "#where-recipe-parts-go-in-your-repository"
TEXT_FILES = [p for pat in ("*.md", "*.txt", "*.toml") for p in ROOT.rglob(pat)
              if not {".git", ".venv", "node_modules", "tools"} & set(p.relative_to(ROOT).parts)]
OLD = re.compile(r"keeping (the|their) relative paths|keep the full recipe folder|copied recipe folder|copy the complete\s+folder"
                 r"|as a folder into your team repo|each copied recipe folder|together with their relative paths|recipe you copied",
                 re.IGNORECASE)
TEAM_FOLDERS = ["`src/`", "`scripts/`", "`sim/`", "`features/`", "`tests/`"]


def section(text: str, heading: str) -> str:
    m = re.search(rf"(?m)^(#+) {re.escape(heading)}\n", text)
    assert m, heading
    rest = text[m.end():]
    end = re.search(rf"(?m)^#{{1,{len(m.group(1))}}} ", rest)
    return rest[: end.start() if end else len(rest)]


def test_no_text_says_to_keep_the_recipe_layout_in_a_team_repository():
    hits = [f"{p.relative_to(ROOT)}: {m.group(0)}" for p in TEXT_FILES for m in OLD.finditer(p.read_text(errors="replace"))]
    assert not hits, hits


def test_root_readme_has_the_rule_and_the_table():
    sec = section((ROOT / "README.md").read_text(), "Where recipe parts go in your repository")
    assert "Try the recipe where it is" in sec and "not into a copy of the recipe's folders" in sec
    rows = [l for l in sec.splitlines() if l.startswith("| ")]
    assert len(rows) >= 10, len(rows)
    for folder in TEAM_FOLDERS + ["`evidence/`", "`docs/requirements.md`", "`scripts/teardown.sh`", "`tools/check_trace.py`"]:
        assert folder in sec, folder


def test_every_copy_section_points_to_the_rule():
    files = [p for p in ROOT.glob("*/**/README.md") if "## Copy and test in your project" in p.read_text()
             and not {".venv", "node_modules"} & set(p.parts)]
    assert len(files) >= 40, len(files)
    for p in files:
        sec = " ".join(section(p.read_text(), "Copy and test in your project").split())
        where = p.relative_to(ROOT)
        assert "not into a copy of" in sec, where
        assert all(f in sec for f in TEAM_FOLDERS), where
        up = "../" * (len(where.parts) - 1)
        assert f"]({up}README.md{ANCHOR})" in sec, where


def test_using_more_than_one_recipe_names_the_team_structure():
    sec = " ".join(section((ROOT / "README.md").read_text(), "Using more than one recipe").split())
    assert "not into a copy of the recipe's folders" in sec and all(f in sec for f in TEAM_FOLDERS)
    assert '"Where recipe parts go in your repository"' in sec


def test_agents_and_llms_name_the_section():
    for name in ("AGENTS.md", "llms.txt"):
        text = " ".join((ROOT / name).read_text().split())
        assert '"Where recipe parts go in your repository"' in text, name
        assert "not into a copy of the recipe's folders" in text, name
