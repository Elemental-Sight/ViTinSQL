from typer.testing import CliRunner

from vitinsql import __version__
from vitinsql.cli import app

runner = CliRunner()


def test_help_runs() -> None:
    result = runner.invoke(app, ["--help"])
    assert result.exit_code == 0
    assert "ViTinSQL" in result.output


def test_version() -> None:
    result = runner.invoke(app, ["version"])
    assert result.exit_code == 0
    assert __version__ in result.output


def test_data_custom_dbs_command(tmp_path) -> None:
    from typer.testing import CliRunner

    from vitinsql.cli import app

    result = CliRunner().invoke(app, ["data", "custom-dbs", "--out", str(tmp_path)])
    assert result.exit_code == 0, result.output
    for name in ("ban_hang", "quan_an", "nhan_su", "truong_hoc", "thu_vien"):
        assert name in result.output
        assert (tmp_path / name / f"{name}.sqlite").exists()
