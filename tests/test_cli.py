from pathlib import Path

from budget_scenarios.cli import main

EXAMPLES = Path(__file__).resolve().parents[1] / "examples" / "scenarios.toml"


def test_compare_example_file(capsys) -> None:
    exit_code = main(["compare", str(EXAMPLES)])
    captured = capsys.readouterr()

    assert exit_code == 0
    assert captured.err == ""
    output = captured.out
    assert "Monthly comparison (EUR)" in output
    assert "Shared flat, no car" in output
    assert "Own flat, no car" in output
    assert "Own flat, Tesla Model 3" in output
    assert "Required net income" in output
    assert "955.00" in output
    assert "1488.89" in output
    assert "2417.86" in output
    assert "836.07" in output
    assert "Estimated gross salary" not in output


def test_compare_gross_flag_estimates_salary(capsys) -> None:
    exit_code = main(["compare", "--gross", str(EXAMPLES)])
    captured = capsys.readouterr()

    assert exit_code == 0
    assert captured.err == ""
    output = captured.out
    assert "Required net income" in output
    assert "Estimated gross salary" in output
    assert "monthly Slovenia approximation" in output
    assert "general allowance only" in output
    # Required nets from the example file, inverted with the 2027 tax table.
    assert "955.00" in output
    assert "1488.89" in output
    assert "2417.86" in output
    assert "1340.40" in output
    assert "2291.82" in output
    assert "3924.26" in output


def test_compare_missing_file(capsys, tmp_path: Path) -> None:
    missing = tmp_path / "nope.toml"
    exit_code = main(["compare", str(missing)])
    captured = capsys.readouterr()

    assert exit_code == 1
    assert "not found" in captured.err
    assert captured.out == ""
