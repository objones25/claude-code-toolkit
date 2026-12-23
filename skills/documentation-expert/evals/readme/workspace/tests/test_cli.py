import json

from csvstat.cli import main


def test_json_output(capsys):
    assert main(["examples/sales.csv", "--format", "json", "--columns", "units"]) == 0
    assert json.loads(capsys.readouterr().out)["units"]["mean"] == 22 / 3
