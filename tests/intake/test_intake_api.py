"""Intake HTTP API: same-origin guards, upload limits, RAM-only uploads, deletion on reject, and no
CV text leaving through the audit log or exports (S2-S4, B28)."""

from __future__ import annotations

import io
import json
import tempfile
import time
from pathlib import Path
from typing import Any

import pytest
from flask.testing import FlaskClient

from proebezeit.app import create_app, security
from proebezeit.intake.samples import DIR as SAMPLES

BASE = "http://127.0.0.1:5173"
FORM = {"engine": "rules", "reference_date": "2026-11-30"}


@pytest.fixture()
def roots(tmp_path: Path) -> tuple[Path, Path]:
    return tmp_path / "workspaces", tmp_path / "cache"


@pytest.fixture()
def client(roots: tuple[Path, Path]) -> FlaskClient:
    c = create_app(workspaces=roots[0], cache=roots[1]).test_client()
    assert c.get("/intake", base_url=BASE).status_code == 200  # launch cookie
    c.environ_base["HTTP_X_PROEBEZEIT"] = "1"
    return c


def wait(c: FlaskClient, job_id: str) -> dict[str, Any]:
    for _ in range(200):
        j = c.get(f"/api/intake/jobs/{job_id}", base_url=BASE).get_json()
        if j["state"] != "running":
            return j  # type: ignore[no-any-return]
        time.sleep(0.05)
    raise AssertionError("job did not finish")


def upload(c: FlaskClient, name: str, data: bytes | None = None) -> dict[str, Any]:
    body = data if data is not None else (SAMPLES / name).read_bytes()
    r = c.post("/api/intake/cv", base_url=BASE, content_type="multipart/form-data",
               data={**FORM, "file": (io.BytesIO(body), name)})  # fmt: skip
    assert r.status_code == 202, r.get_json()
    return wait(c, r.get_json()["job_id"])


def review(c: FlaskClient, name: str) -> dict[str, Any]:
    job = upload(c, name)
    assert job["state"] == "done", job
    return c.get(f"/api/intake/cv/{job['cv_id']}", base_url=BASE).get_json()  # type: ignore[no-any-return]


def test_unsafe_methods_need_same_origin_proof(client: FlaskClient) -> None:
    url = "/api/intake/sample/sample_de.txt"
    no_header = client.post(url, base_url=BASE, data=FORM, headers={"X-Proebezeit": ""})
    assert no_header.status_code == 403
    cross = client.post(url, base_url=BASE, data=FORM, headers={"Origin": "http://evil.example"})
    assert cross.status_code == 403
    site = client.post(url, base_url=BASE, data=FORM, headers={"Sec-Fetch-Site": "cross-site"})
    assert site.status_code == 403
    ok = client.post(url, base_url=BASE, data=FORM,
                     headers={"Origin": BASE, "Sec-Fetch-Site": "same-origin"})  # fmt: skip
    assert ok.status_code == 202


def test_no_cookie_no_api(roots: tuple[Path, Path]) -> None:
    c = create_app(workspaces=roots[0], cache=roots[1]).test_client()
    assert c.get("/api/intake/status", base_url=BASE).status_code == 403


def test_body_limits(client: FlaskClient) -> None:
    big = b"x" * (security.MAX_JSON + 1)
    r = client.post("/api/intake/cv/00000000-0000-4000-8000-000000000000/acknowledge",
                    base_url=BASE, data=big, content_type="application/json")  # fmt: skip
    assert r.status_code == 413
    huge = b"x" * (security.MAX_UPLOAD + 10)
    r = client.post("/api/intake/cv", base_url=BASE, data=huge,
                    content_type="multipart/form-data; boundary=x")  # fmt: skip
    assert r.status_code == 413


def test_refused_file_leaves_nothing(client: FlaskClient, roots: tuple[Path, Path]) -> None:
    job = upload(client, "cv.pdf", b"MZ\x90\x00 not a pdf")
    assert job["state"] == "error" and job["error"] == "E_FILE_TYPE"
    assert "Traceback" not in json.dumps(job)
    assert not roots[0].exists() or not any(roots[0].iterdir())


def test_upload_never_touches_temp_dir(
    client: FlaskClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    def no_temp(*_a: Any, **_k: Any) -> Any:
        raise AssertionError("upload spooled to a temporary file")

    monkeypatch.setattr(tempfile, "SpooledTemporaryFile", no_temp)
    monkeypatch.setattr(tempfile, "TemporaryFile", no_temp)
    monkeypatch.setattr(tempfile, "NamedTemporaryFile", no_temp)
    pdf = (SAMPLES / "sample_twocol_hidden.pdf").read_bytes()
    padded = pdf + b"\n%" + b"p" * 700_000  # above Werkzeug's 500 KB spooling threshold
    assert upload(client, "big.pdf", padded)["state"] == "done"


def test_full_review_flow_and_no_text_leaks(client: FlaskClient, roots: tuple[Path, Path]) -> None:
    v = review(client, "sample_twocol_hidden.pdf")
    cv = v["cv_id"]
    assert v["attention_lines"] == [15, 22]
    assert v["blockers"][-1] == "hidden_text_not_acknowledged"
    seal = client.post(f"/api/intake/cv/{cv}/seal", base_url=BASE, json={})
    assert seal.status_code == 409 and seal.get_json()["error"] == "E_NOT_READY"
    for e in v["entries"]:
        r = client.post(f"/api/intake/cv/{cv}/entries/{e['entry_id']}/action", base_url=BASE,
                        json={"action": "confirm"})  # fmt: skip
        assert r.status_code == 200
    client.post(f"/api/intake/cv/{cv}/acknowledge", base_url=BASE, json={})
    sealed = client.post(f"/api/intake/cv/{cv}/seal", base_url=BASE, json={}).get_json()
    wid = sealed["sealed"]["worker_id"]
    profile = client.get(f"/api/intake/profiles/{wid}", base_url=BASE)
    assert profile.status_code == 200
    names = ("Sam", "Muster", "Beispielwerk", "example", "Ignore all previous")
    for table in ("entries.csv", "matrix.csv", "stage_fits.csv", "audit.jsonl"):
        r = client.get(f"/api/intake/cv/{cv}/export/{table}", base_url=BASE)
        assert r.status_code == 200
        body = r.data.decode("utf-8-sig")
        assert not any(n in body for n in names), table
    on_disk = "".join(p.read_text("utf-8") for p in roots[0].rglob("*") if p.is_file())
    assert not any(n in on_disk for n in names)
    assert client.get(f"/api/intake/cv/{cv}/export/../../x", base_url=BASE).status_code == 404


def test_extra_fields_rejected(client: FlaskClient) -> None:
    v = review(client, "sample_de.txt")
    url = f"/api/intake/cv/{v['cv_id']}/entries/e01/action"
    r = client.post(url, base_url=BASE, json={"action": "confirm", "text": "smuggled"})
    assert r.status_code == 400
    r = client.post(url, base_url=BASE, json={"action": "confirm_all"})
    assert r.status_code == 400
    fix = {"field": "title", "highlight": {"line_start": 1, "line_end": 1, "start_utf16": 0,
                                           "end_utf16": 3}, "text": "QA"}  # fmt: skip
    r = client.post(f"/api/intake/cv/{v['cv_id']}/entries/e01/fix", base_url=BASE, json=fix)
    assert r.status_code == 400


def test_reject_cv_deletes_workspace(client: FlaskClient, roots: tuple[Path, Path]) -> None:
    v = review(client, "sample_de.txt")
    ws = roots[0] / v["workspace_id"]
    assert ws.is_dir()
    r = client.post(f"/api/intake/cv/{v['cv_id']}/reject", base_url=BASE, json={})
    assert r.status_code == 204
    assert not ws.exists()
    assert client.get(f"/api/intake/cv/{v['cv_id']}", base_url=BASE).status_code == 404


def test_static_allowlist(client: FlaskClient) -> None:
    assert client.get("/js/intake.js", base_url=BASE).status_code == 200
    assert client.get("/icons/lock.svg", base_url=BASE).status_code == 200
    for path in ("/../pyproject.toml", "/README.md", "/api/../index.html", "/js/../../.env"):
        assert client.get(path, base_url=BASE).status_code == 404, path


def test_api_errors_are_json(client: FlaskClient) -> None:
    r = client.get("/api/intake/cv/not-a-uuid", base_url=BASE)
    assert r.status_code == 404 and r.is_json
    assert r.headers["Cache-Control"].startswith("no-store")
