"""Board lab API: local-only guards, token cookie, CSP, run payload, CSV export, validation."""

import csv
import io
import json
import math

import pytest
from flask.testing import FlaskClient

from proebezeit.app import create_app

BASE = "http://127.0.0.1:5173"
BODY = {
    "industry_id": "software",
    "stages": [
        {"stage_id": "sw_development", "wip_limit": 3, "workers": 2, "demo_months": 72},
        {"stage_id": "sw_testing_review", "wip_limit": 3, "workers": 2, "demo_months": 12},
    ],
    "cards": 20,
    "seed": 7,
    "cv_stage": "sw_development",
    "swarming": True,
}


@pytest.fixture()
def client() -> FlaskClient:
    c = create_app().test_client()
    assert c.get("/", base_url=BASE).status_code == 200  # sets the launch token cookie
    return c


def test_api_needs_token_cookie() -> None:
    c = create_app().test_client()
    assert c.get("/api/health", base_url=BASE).status_code == 403


def test_foreign_host_rejected(client: FlaskClient) -> None:
    assert client.get("/api/health", base_url="http://attacker.example:5173").status_code == 421
    assert client.get("/", base_url="http://127.0.0.1:9999").status_code == 421


def test_security_headers(client: FlaskClient) -> None:
    r = client.get("/", base_url=BASE)
    csp = r.headers["Content-Security-Policy"]
    assert "default-src 'self'" in csp and "unsafe-inline" not in csp
    assert r.headers["X-Frame-Options"] == "DENY"
    cookie = r.headers["Set-Cookie"]
    assert "HttpOnly" in cookie and "SameSite=Strict" in cookie


def test_run_payload_is_strict_json_and_deterministic(client: FlaskClient) -> None:
    a = client.post("/api/board/runs", json=BODY, base_url=BASE)
    b = client.post("/api/board/runs", json=BODY, base_url=BASE)
    assert a.status_code == 200
    ja = json.loads(a.data, parse_constant=lambda c: pytest.fail(f"non-JSON constant {c}"))
    jb = b.get_json()
    assert ja["frames"] == jb["frames"] and ja["final"] == jb["final"]
    assert ja["final"]["outcome"] == "drained"
    assert (
        ja["cv"]["home"] == "sw_development" and ja["cv"]["factors_milli"]["sw_development"] == 850
    )
    last = ja["frames"][-1]
    assert last["done"]["n"] == 20 and len(last["done"]["top"]) == 4
    assert last["metrics"]["d_cfd"] == pytest.approx(ja["final"]["d_cfd"])


@pytest.mark.parametrize("table", ["summary", "timeline", "workers"])
def test_csv_exports(client: FlaskClient, table: str) -> None:
    run_id = client.post("/api/board/runs", json=BODY, base_url=BASE).get_json()["run_id"]
    r = client.get(f"/api/board/runs/{run_id}/csv?table={table}", base_url=BASE)
    assert r.status_code == 200 and r.mimetype == "text/csv"
    assert "attachment" in r.headers["Content-Disposition"]
    rows = list(csv.reader(io.StringIO(r.data.decode())))
    assert len(rows) >= 2 and all(len(x) == len(rows[0]) for x in rows)


def test_csv_unknown_run_and_table(client: FlaskClient) -> None:
    assert client.get("/api/board/runs/../../etc/csv", base_url=BASE).status_code == 404
    assert (
        client.get(
            "/api/board/runs/00000000-0000-4000-8000-000000000000/csv", base_url=BASE
        ).status_code
        == 404
    )
    run_id = client.post("/api/board/runs", json=BODY, base_url=BASE).get_json()["run_id"]
    assert client.get(f"/api/board/runs/{run_id}/csv?table=x", base_url=BASE).status_code == 400


@pytest.mark.parametrize(
    "patch",
    [
        {"cards": 0},
        {"cards": 201},
        {"industry_id": "nope"},
        {"cv_stage": "sw_release"},
        {"stages": []},
        {"extra": 1},
        {"stages": [{"stage_id": "sw_development", "wip_limit": 21, "workers": 2}]},
        {"stages": [{"stage_id": "sw_development", "wip_limit": 3, "workers": 2}] * 2},
    ],
)
def test_validation_errors(client: FlaskClient, patch: dict[str, object]) -> None:
    r = client.post("/api/board/runs", json={**BODY, **patch}, base_url=BASE)
    assert r.status_code == 400 and r.get_json()["error"] == "E_VALIDATION"


def test_malformed_json(client: FlaskClient) -> None:
    r = client.post(
        "/api/board/runs", data="{not json", content_type="application/json", base_url=BASE
    )
    assert r.status_code == 400


def test_presets(client: FlaskClient) -> None:
    p = client.get("/api/board/presets", base_url=BASE).get_json()
    assert [i["id"] for i in p["industries"]] == ["software", "manufacturing", "education"]
    assert all(len(i["stages"]) == 6 for i in p["industries"])
    assert p["limits"]["wip"] == [1, 20]
    assert not any(isinstance(v, float) and math.isnan(v) for v in p["defaults"].values())


def test_live_analytics_payload(client: FlaskClient) -> None:
    j = client.post("/api/board/runs", json=BODY, base_url=BASE).get_json()
    S = j["series"]
    assert S["t"][0] == 0.0 and S["t"][-1] == pytest.approx(j["frames"][-1]["t"])
    assert all(a <= b for a, b in zip(S["t"], S["t"][1:], strict=False))
    assert S["d_cfd"][-1] == pytest.approx(j["final"]["d_cfd"])
    m = j["frames"][-1]["metrics"]
    assert m["lead_p85"] == pytest.approx(j["final"]["lead_p85"])
    assert m["cycle_p95"] == pytest.approx(j["final"]["cycle_p95"])
    freeze = sum(v["freeze"] for v in m["stage_state_h"].values())
    assert freeze == pytest.approx(j["final"]["freeze_h"], abs=1e-2)
    makespan = j["final"]["makespan_h"]
    for w in m["worker_state_h"].values():
        assert sum(w.values()) == pytest.approx(makespan, abs=1e-2)
    recs = j["card_records"]
    assert len(recs) == 20 and all(r["cycle"] <= r["lead"] for r in recs)
