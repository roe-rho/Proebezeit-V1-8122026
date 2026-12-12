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
        {
            "stage_id": "st_1",
            "kind": "sw_development",
            "name": "Development",
            "wip_limit": 3,
            "seats": 2,
            "demo_months": 72,
        },
        {
            "stage_id": "st_2",
            "kind": "sw_testing_review",
            "name": "Testing/review",
            "wip_limit": 3,
            "seats": 2,
            "rework_pct": 20,
            "demo_months": 12,
        },
    ],
    "cards": 20,
    "seed": 7,
    "cv_stage": "st_1",
    "swarming": True,
}


@pytest.fixture()
def client() -> FlaskClient:
    c = create_app().test_client()
    assert c.get("/", base_url=BASE).status_code == 200  # sets the launch token cookie
    c.environ_base["HTTP_X_PROEBEZEIT"] = "1"  # same-origin proof the page's fetch() sends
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
    assert ja["cv"]["home"] == "st_1" and ja["cv"]["factors_milli"]["st_1"] == 850
    last = ja["frames"][-1]
    assert last["done"]["n"] == 20 and len(last["done"]["top"]) == 4
    assert last["metrics"]["d_cfd"] == pytest.approx(ja["final"]["d_cfd"])


@pytest.mark.parametrize("table", ["summary", "stages", "timeline", "workers"])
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
        {"cv_stage": "st_9"},
        {"stages": []},
        {"stages": [BODY["stages"][0]]},  # fewer than 2 stages
        {"extra": 1},
        {"stages": [{**BODY["stages"][0], "wip_limit": 7}, BODY["stages"][1]]},
        {"stages": [{**BODY["stages"][0], "seats": 5}, BODY["stages"][1]]},
        {"stages": [BODY["stages"][0], {**BODY["stages"][1], "kind": "sw_development"}]},
        {"stages": [BODY["stages"][0], {**BODY["stages"][1], "stage_id": "st_1"}]},
        {"stages": [{**BODY["stages"][0], "rework_pct": 10}, BODY["stages"][1]]},
        {"stages": [{**BODY["stages"][0], "stage_id": "Development"}, BODY["stages"][1]]},
        {"stages": [{**BODY["stages"][0], "name": "  "}, BODY["stages"][1]]},
        {"stages": [{**BODY["stages"][0], "kind": "mf_machining"}, BODY["stages"][1]]},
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
    assert p["limits"]["wip"] == [1, 6] and p["limits"]["seats"] == [1, 4]
    assert p["limits"]["stages"] == [2, 6]
    sw = p["industries"][0]["board_presets"]
    assert [b["label"] for b in sw] == ["2-stage baseline", "5-stage software", "QA bottleneck",
                                        "Upstream-heavy"]  # fmt: skip
    assert [st["kind"] for st in sw[1]["stages"]] == [
        "sw_refinement", "sw_development", "sw_testing_review", "sw_operations", "sw_support"
    ]  # fmt: skip
    assert sw[2]["stages"][1] == {"kind": "sw_testing_review", "wip": 2, "seats": 2,
                                  "rework_pct": 20}  # fmt: skip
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


def test_rename_keeps_the_seeded_run(client: FlaskClient) -> None:
    renamed = {**BODY, "stages": [{**BODY["stages"][0], "name": "Build"},
                                  {**BODY["stages"][1], "name": "Check"}]}  # fmt: skip
    a = client.post("/api/board/runs", json=BODY, base_url=BASE).get_json()
    b = client.post("/api/board/runs", json=renamed, base_url=BASE).get_json()
    assert a["frames"] == b["frames"] and a["final"] == b["final"]
    assert a["topology"] == b["topology"] and len(a["topology"]) == 8
    assert [c["label"] for c in b["columns"]] == ["Build", "Check"]
    tighter = {**BODY, "stages": [BODY["stages"][0], {**BODY["stages"][1], "wip_limit": 2}]}
    c = client.post("/api/board/runs", json=tighter, base_url=BASE).get_json()
    assert c["topology"] != a["topology"]


def test_rename_endpoint_updates_csv_only(client: FlaskClient) -> None:
    run_id = client.post("/api/board/runs", json=BODY, base_url=BASE).get_json()["run_id"]
    url = f"/api/board/runs/{run_id}/names"
    r = client.patch(url, json={"names": {"st_2": "=QA  gate"}}, base_url=BASE)
    assert r.status_code == 200 and r.get_json()["names"]["st_2"] == "=QA gate"
    assert client.patch(url, json={"names": {"st_9": "x"}}, base_url=BASE).status_code == 400
    assert client.patch(url, json={"names": {"st_1": ""}}, base_url=BASE).status_code == 400
    body = client.get(f"/api/board/runs/{run_id}/csv?table=stages", base_url=BASE).data.decode()
    rows = list(csv.DictReader(io.StringIO(body)))
    assert [r["stageId"] for r in rows] == ["st_1", "st_2"]
    assert rows[1]["stageName"] == "'=QA gate"  # formula cells are neutralised
    assert rows[1]["wipLimit"] == "3" and rows[1]["seatCount"] == "2"


def test_editor_reproduces_the_industry_board() -> None:
    """Per-stage rework on the editor path gives the same run as the scenario's rework rule."""
    from proebezeit.app.api import build_board
    from proebezeit.app.schemas import BoardRunRequest
    from proebezeit.sim.engine import run_board
    from proebezeit.sim.scenarios import industry_board

    req = BoardRunRequest.model_validate({**BODY, "cv_stage": None, "swarming": False})
    for seed in (1, 7, 42):
        new = run_board(build_board(req), seed=seed).metrics
        old = run_board(industry_board("software", cards=20), seed=seed).metrics
        assert new.model_dump(exclude={"stage_util", "stage_s_up"}) == old.model_dump(
            exclude={"stage_util", "stage_s_up"}
        )
        assert new.rework_count > 0 or seed != 7


def test_worker_frames_carry_last_action(client: FlaskClient) -> None:
    j = client.post("/api/board/runs", json=BODY, base_url=BASE).get_json()
    mid = j["frames"][len(j["frames"]) // 2]["workers"]
    assert {"card", "factor_milli", "last"} <= set(mid[0])
    acts = {w["last"]["act"] for f in j["frames"] for w in f["workers"] if w["last"]}
    assert {"started", "finished", "handed_off"} <= acts
    cv = next(w for w in mid if w["cv"])
    assert cv["factor_milli"] in (850, 1000) or cv["state"] == "swarming"


def test_readable_summary_and_kanban_metrics(client: FlaskClient) -> None:
    j = client.post("/api/board/runs", json=BODY, base_url=BASE).get_json()
    body = client.get(f"/api/board/runs/{j['run_id']}/csv?table=summary", base_url=BASE).data
    rows = {r["metric"]: r for r in csv.DictReader(io.StringIO(body.decode()))}
    assert rows["topology"]["value"] == j["topology"]
    assert rows["flow efficiency"]["unit"] == "%"
    assert float(rows["flow efficiency"]["value"]) == pytest.approx(
        round(j["final"]["flow_eff"] * 100, 1)
    )
    assert "utilisation Development" in rows and "S_up Testing/review" in rows
    m = j["frames"][-1]["metrics"]
    assert m["age_avg"] is None and m["wip"] == 0  # drained: nothing left in progress
    cycles = [c["cycle"] for c in j["card_records"]]
    assert m["cycle_mean"] == pytest.approx(sum(cycles) / len(cycles))
    # time in column: card-hours of a stage / cards that reached it
    st = m["stage_state_h"]["st_1"]
    reached = j["frames"][-1]["cfd"]["reached"][0]
    assert m["stage_avg_h"]["st_1"] == pytest.approx(sum(st.values()) / reached, abs=1e-2)
    timeline = client.get(f"/api/board/runs/{j['run_id']}/csv?table=timeline", base_url=BASE)
    head = next(csv.reader(io.StringIO(timeline.data.decode())))
    assert "WIP Development (st_1)" in head and "flow efficiency (%)" in head


def test_launcher_opens_existing_server(monkeypatch: pytest.MonkeyPatch) -> None:
    import proebezeit.__main__ as entry

    opened: list[str] = []
    monkeypatch.setattr(entry, "port_in_use", lambda port: True)
    monkeypatch.setattr(entry.webbrowser, "open", opened.append)
    entry.main(["--port", "5999"])
    assert opened == ["http://127.0.0.1:5999/"]
    entry.main(["--port", "5999", "--no-browser"])
    assert len(opened) == 1


def test_custom_stage(client: FlaskClient) -> None:
    custom = {"stage_id": "st_3", "kind": "custom_1", "name": "Security review", "pen": "qa",
              "wip_limit": 2, "seats": 1, "rework_pct": 10, "demo_months": 99}  # fmt: skip
    body = {**BODY, "stages": [*BODY["stages"], custom]}
    j = client.post("/api/board/runs", json=body, base_url=BASE).get_json()
    assert j["final"]["outcome"] == "drained"
    col = j["columns"][2]
    assert col["pen"] == "qa" and col["label"] == "Security review"
    # no stage type -> the CV seat works there at novice speed and never swarms into it
    assert j["cv"]["factors_milli"]["st_3"] == 1250 and "st_3" not in j["cv"]["swarm_to"]
    renamed = {**custom, "kind": "custom_7", "name": "Other", "pen": "ops", "demo_months": 0}
    k = client.post("/api/board/runs", json={**body, "stages": [*BODY["stages"], renamed]},
                    base_url=BASE).get_json()  # fmt: skip
    assert k["topology"] == j["topology"] and k["final"] == j["final"]
    for bad in ({**custom, "pen": None}, {**custom, "pen": "plum"},
                {**BODY["stages"][1], "pen": "qa"}):  # fmt: skip
        stages = (
            [BODY["stages"][0], bad] if bad.get("kind") != "custom_1" else [*BODY["stages"], bad]
        )
        r = client.post("/api/board/runs", json={**BODY, "stages": stages}, base_url=BASE)
        assert r.status_code == 400


def test_forecast_endpoint(client: FlaskClient) -> None:
    j = client.post("/api/board/runs", json=BODY, base_url=BASE).get_json()
    url = f"/api/board/runs/{j['run_id']}/forecast"
    mid = len(j["frames"]) // 2
    w = client.get(url, query_string={"frame": mid, "mode": "when", "items": 5}, base_url=BASE)
    assert w.status_code == 200
    wj = w.get_json()
    assert wj["ok"] and wj["block_h"] == 8.0 and set(wj["values"]) == {"50", "70", "85", "95"}
    assert wj["actual"] is not None and wj["actual"] > 0  # what really happened afterwards
    again = client.get(url, query_string={"frame": mid, "mode": "when", "items": 5}, base_url=BASE)
    assert again.get_json() == wj  # same run + frame -> same forecast
    m = client.get(url, query_string={"frame": mid, "mode": "how_many", "blocks": 2},
                   base_url=BASE).get_json()  # fmt: skip
    assert m["ok"] and m["actual"] >= 0
    early = client.get(url, query_string={"frame": 0, "mode": "how_many", "blocks": 2},
                       base_url=BASE).get_json()  # fmt: skip
    assert not early["ok"] and "history" in early["reason"]
    for bad in ({"frame": mid, "mode": "when"}, {"frame": mid, "mode": "x", "items": 1},
                {"frame": 10**6, "mode": "when", "items": 1}, {"frame": mid, "mode": "when", "items": 1, "evil": 1}):  # fmt: skip
        assert client.get(url, query_string=bad, base_url=BASE).status_code == 400


def test_backlog_ranges_list_every_waiting_card(client: FlaskClient) -> None:
    j = client.post("/api/board/runs", json=BODY, base_url=BASE).get_json()
    first = j["frames"][0]["backlog"]
    assert first["n"] == j["cards"] and first["ranges"] == [[1, j["cards"]]]
    for f in j["frames"]:
        ids = [i for a, b in f["backlog"]["ranges"] for i in range(a, b + 1)]
        assert len(ids) == f["backlog"]["n"]


def test_default_demo_months_allow_swarming(client: FlaskClient) -> None:
    stages = [{**s, "demo_months": 12} for s in BODY["stages"]]
    body = {**BODY, "stages": stages, "cv_stage": "st_1", "swarming": True}
    swarmed = 0
    for seed in range(5):
        j = client.post("/api/board/runs", json={**body, "seed": seed}, base_url=BASE).get_json()
        assert j["cv"]["swarm_to"] == ["st_2"]
        swarmed += any(w["state"] == "swarming" for f in j["frames"] for w in f["workers"])
    assert swarmed >= 1
