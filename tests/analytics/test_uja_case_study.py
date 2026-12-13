"""The UJA case study: extraction, accounting identities and the figures its text quotes."""

import importlib.util
import sys
from pathlib import Path

import pytest

FOLDER = Path(__file__).resolve().parents[2] / "case-studies" / "uja"


def load(name: str):
    spec = importlib.util.spec_from_file_location(f"uja_{name}", FOLDER / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


analyze, extract = load("analyze"), load("extract")


@pytest.fixture(scope="module")
def connection():
    return analyze.connect()


def test_accounting_identities(connection):
    assert len(analyze.check(connection)) == 5


def test_check_catches_a_wrong_number(connection):
    broken = analyze.connect()
    broken.execute(
        "UPDATE audited_lines SET amount_usd = amount_usd + 5000000 "
        "WHERE fiscal_year = 2024 AND line_key = 'contributions_restricted' AND scope = 'UJA-Federation'"
    )
    with pytest.raises(AssertionError, match="Contributions match Form 990"):
        analyze.check(broken)


def test_figures_quoted_in_the_case_study(connection):
    def column(query, name):
        return analyze.run(connection, query).set_index("fiscal_year")[name].to_dict()

    assert column("long_run", "contributions_m")[2024] == 424.2
    assert column("underlying_giving", "underlying_m") == {2022: 194.7, 2023: 178.4, 2024: 172.6, 2025: 215.5}
    assert column("cost_to_raise", "cents_per_dollar")[2024] == 10.6
    assert column("cost_to_raise", "cents_without_emergency")[2024] == 21.7
    assert column("spending", "program_pct")[2025] == 82.5
    assert column("consolidation", "overstated_times")[2025] == 4.6


def test_statement_line_parser():
    page = "Annual giving contributions, including event and mission revenue of $3,481 in 2025 $ 162,019 — (9) 162,010"
    assert extract.read_line(page, "Annual giving", ["a", "b", "c", "d"]) == {
        "a": 162019, "b": 0, "c": -9, "d": 162010,
    }  # fmt: skip
    with pytest.raises(ValueError, match="line not found"):
        extract.read_line(page, "Legacies", ["a"])


def test_goteo_and_uja_stay_apart():
    """The case study must not read the Goteo warehouse or its settings."""
    for path in FOLDER.glob("*.py"):
        source = path.read_text("utf-8")
        assert "etl.config" not in source
        assert "postgresql" not in source.lower()
