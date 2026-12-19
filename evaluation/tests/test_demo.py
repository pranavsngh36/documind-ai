import json
import shutil

import pytest

from scripts import build_demo


def test_demo_reproducible_and_minimal(tmp_path):
    a = tmp_path / "a"
    b = tmp_path / "b"
    build_demo.build(a)
    build_demo.build(b)
    assert {p.name for p in a.iterdir()} == {
        "index.html",
        "styles.css",
        "app.js",
        "data.json",
        ".nojekyll",
    }
    assert all(p.read_bytes() == (b / p.name).read_bytes() for p in a.iterdir())
    raw = (a / "data.json").read_text()
    data = json.loads(raw)
    assert len(data["questions"]) == 20
    assert len(data["results"]) == 20
    assert len(data["pages"]) == 4
    assert sum(len(v) for v in data["results"].values()) == 40
    assert '"document_id"' not in raw and '"question_id"' not in raw


def test_demo_refuses_corrupt_historical_artifact(tmp_path, monkeypatch):
    archive = tmp_path / "archive"
    shutil.copytree(build_demo.REPORT, archive)
    with (archive / "report.json").open("a") as file:
        file.write(" ")
    monkeypatch.setattr(build_demo, "REPORT", archive)
    with pytest.raises(ValueError, match="checksum mismatch"):
        build_demo.build(tmp_path / "output")


def test_demo_refuses_unrelated_output(tmp_path):
    (tmp_path / "private.txt").write_text("not a demo asset")
    with pytest.raises(ValueError, match="unrelated files"):
        build_demo.build(tmp_path)
    assert (tmp_path / "private.txt").read_text() == "not a demo asset"
