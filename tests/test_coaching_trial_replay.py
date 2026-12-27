"""Offline replay of lap archives through CoachRuntime with the exposure journal (#989)."""

from __future__ import annotations

import copy
import hashlib
import json
from pathlib import Path

import pytest

from tools.ai_sidecar import coaching_trial_replay as replay
from tools.ai_sidecar.coaching_runtime import CoachRuntime, _crossed, build_coach_runtime
from tools.ai_sidecar.coaching_trial import assemble_approaches, read_journal
from tools.ai_sidecar.lap_dynamics import lap_trace_from_archive
from tools.ai_sidecar.track_reference import sustained_brake_onsets
from tools.ai_sidecar.voice.shadow_replay import measured_frames
from tools.coaching_lake.coaching_effect import feasibility_report
from tools.lap_qualification import ATTRIBUTIONS_ENV, USES, build_qualification

REF_PATH = Path(__file__).resolve().parent / "fixtures" / "magione_gt3r_reference.json"
pytestmark = pytest.mark.skipif(not REF_PATH.exists(), reason="reference trace fixture missing")

_DEFICITS = [10.0, 12.0, 8.0, 11.0, 9.0, 13.0]  # km/h lost at T3 on successive laps


def _lap(base: dict, *, session: str, lap_n: int, deficit: float | None, refs) -> dict:
    record = copy.deepcopy(base)
    record["session_uuid"] = session
    record["lap_uuid"] = f"{session}-lap-{lap_n}"
    record["lap"]["lap_n"] = lap_n
    if deficit is not None:
        fields = record["trace"]["fields"]
        spline_i, speed_i = fields.index("spline"), fields.index("speed")
        for corner, scale in ((2, 1.0), (4, 0.6)):
            ref = refs[corner]
            for row in record["trace"]["samples"]:
                if ref.spline_lo <= row[spline_i] <= ref.spline_hi:
                    row[speed_i] = max(5.0, row[speed_i] - deficit * scale)
    return record


@pytest.fixture
def laps_dir(tmp_path) -> Path:
    base = json.loads(REF_PATH.read_text(encoding="utf-8"))
    runtime = build_coach_runtime(base, use_environment=False)
    refs = {r.index: r for r in runtime.refs}
    directory = tmp_path / "journal" / "laps"
    directory.mkdir(parents=True)

    def write(record: dict) -> None:
        (directory / f"lap_{record['lap_uuid']}.json").write_text(json.dumps(record))

    write(_lap(base, session="reference-session", lap_n=1, deficit=None, refs=refs))
    for index in range(3):
        for lap_n, deficit in enumerate(_DEFICITS, start=1):
            write(_lap(base, session=f"session-{index}", lap_n=lap_n, deficit=deficit, refs=refs))
    partial = _lap(base, session="session-0", lap_n=99, deficit=None, refs=refs)
    partial["generator"] = {"tt_reference": {"partial": True}}
    write(partial)
    (directory / "lap_broken.json").write_text("{not json")
    return directory


def _digests(directory: Path) -> dict[str, str]:
    return {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in directory.iterdir()}


def test_discovery_groups_eligible_sessions_and_names_every_rejection(laps_dir):
    sessions, eligible, rejected = replay.discover_sessions([laps_dir])
    assert [s.session_uuid for s in sessions] == ["session-0", "session-1", "session-2"]
    assert all([lap.lap_n for lap in s.laps] == [1, 2, 3, 4, 5, 6] for s in sessions)
    assert len(eligible) == 19  # 18 session laps + the lone reference lap
    reasons = {Path(r["path"]).name: r["reason"] for r in rejected}
    assert reasons["lap_broken.json"].startswith("unreadable")
    assert reasons["lap_session-0-lap-99.json"] == "analysis: partial_tt_reference"
    assert reasons["lap_reference-session-lap-1.json"] == "session_shorter_than_5_eligible_laps"
    reference = replay.choose_reference(sessions[0], eligible)
    assert reference is not None and reference.record["session_uuid"] != "session-0"


def test_replay_writes_journals_without_touching_archives(laps_dir, tmp_path, capsys):
    before = _digests(laps_dir)
    out = tmp_path / "out"
    assert replay.main(["--laps-dir", str(laps_dir), "--out", str(out)]) == 0
    assert _digests(laps_dir) == before  # archives are immutable
    assert "replayed 3 session(s)" in capsys.readouterr().out

    manifest = json.loads((out / "manifest.json").read_text())
    assert len(manifest["sessions"]) == 3 and not manifest["sessions_without_reference"]
    journals = []
    for summary in manifest["sessions"]:
        assert summary["default_output_identical"] is True
        assert summary["reference"]["sha256"] == before["lap_reference-session-lap-1.json"]
        assert [lap["sha256"] for lap in summary["laps"]] == [
            before[f"lap_{summary['session_uuid']}-lap-{n}.json"] for n in range(1, 7)
        ]
        events = read_journal(out / summary["journal"])
        assert len(events) == summary["events"]
        journals.append(events)
        approaches = assemble_approaches(events)
        assert approaches and all(a["outcome"] is not None for a in approaches)
        assert {a["corner"] for a in approaches} == {2, 4}
        assert [e["lap_n"] for e in events if e["event"] == "lap"] == [1, 2, 3, 4, 5, 6]
    # identical sessions, identical coaching
    assert len({s["advisory_stream_sha256"] for s in manifest["sessions"]}) == 1

    report = feasibility_report(journals, sims=20, perms=19, seed=1)
    assert report["sessions_replayed"] == 3
    assert report["armed_approaches"]["pooled"]["usable_approaches"] > 0
    assert report["decision"]["verdict"] in {"proceed", "inconclusive", "stop"}


def test_replay_refuses_unsafe_output_locations(laps_dir, tmp_path):
    with pytest.raises(SystemExit):
        replay.main(["--laps-dir", str(laps_dir), "--out", str(laps_dir / "out")])
    existing = tmp_path / "existing"
    existing.mkdir()
    with pytest.raises(SystemExit):
        replay.main(["--laps-dir", str(laps_dir), "--out", str(existing)])
    assert not (laps_dir / "out").exists()


def test_session_without_another_sessions_reference_is_reported(laps_dir, tmp_path):
    for path in laps_dir.glob("lap_session-[12]-*.json"):
        path.unlink()
    (laps_dir / "lap_reference-session-lap-1.json").unlink()
    out = tmp_path / "out"
    assert replay.main(["--laps-dir", str(laps_dir), "--out", str(out)]) == 0
    manifest = json.loads((out / "manifest.json").read_text())
    assert manifest["sessions"] == []
    assert manifest["sessions_without_reference"] == ["session-0"]


def _with_rollback(record: dict, *, step: float = 0.0004, count: int = 6) -> dict:
    """Mid-lap, the car stops for ``count`` samples and then rolls back by ``step`` per sample."""
    record = copy.deepcopy(record)
    fields, rows = record["trace"]["fields"], record["trace"]["samples"]
    spline_i, speed_i = fields.index("spline"), fields.index("speed")
    start = next(i for i, row in enumerate(rows) if row[spline_i] > 0.5)
    held = rows[start][spline_i]
    for offset in range(1, count + 1):
        rows[start + offset][spline_i] = held
        rows[start + offset][speed_i] = 0.0
        rows[start + count + offset][spline_i] = held - step * offset
        rows[start + count + offset][speed_i] = 4.0
    return record


def test_a_lap_with_a_stop_and_a_rollback_is_replayed_as_driven():
    base = json.loads(REF_PATH.read_text(encoding="utf-8"))
    clean, reason, basis, held = replay._driven_frames(base)
    assert clean and (reason, basis, any(held)) == (None, "monotonic", False)
    assert clean == measured_frames(base)[0]  # a clean lap is untouched by the option

    stopped = _with_rollback(base)
    assert measured_frames(stopped)[1] == "nonmonotonic_trace"  # the strict rule still rejects
    frames, reason, basis, held = replay._driven_frames(stopped)
    assert reason is None and basis == "as_driven" and sum(held) >= 6
    fields, rows = stopped["trace"]["fields"], stopped["trace"]["samples"][: len(frames)]
    assert len(stopped["trace"]["samples"]) - len(frames) <= 1
    # Track position is held at the furthest point reached; everything else is as measured, so
    # how slow a spin got and what the driver did with the pedals are not hidden.
    measured = [row[fields.index("spline")] for row in rows]
    assert [f["spline"] for f in frames] == [max(measured[: i + 1]) for i in range(len(rows))]
    for name in ("speed", "eMs", "brake", "throttle", "steer"):
        assert [f[name] for f in frames] == [row[fields.index(name)] for row in rows]


@pytest.mark.parametrize(
    ("change", "expected"),
    [
        ("reset", "backward_position_jump"),
        ("invalid", "lap_validity_or_completion_unproved"),
        ("late_start", "incomplete_lap_coverage"),
        ("late_start_past_finish", "incomplete_lap_coverage"),
        ("early_end", "incomplete_lap_coverage"),
        ("duration", "elapsed_lap_duration_mismatch"),
        ("time_gap", "trace_time_gap"),
        ("brake", "control_value_out_of_range"),
        ("speed", "trace_value_out_of_range"),
        ("clock", "nonmonotonic_elapsed_time"),
    ],
)
def test_as_driven_replay_keeps_every_other_check(change, expected):
    record = _with_rollback(json.loads(REF_PATH.read_text(encoding="utf-8")))
    fields, rows = record["trace"]["fields"], record["trace"]["samples"]
    column = {name: fields.index(name) for name in ("spline", "eMs", "speed", "brake")}
    middle = len(rows) // 3
    if change == "reset":
        record = _with_rollback(record, step=0.05, count=3)
    elif change == "invalid":
        record["lap"]["is_valid"] = False
    elif change == "late_start":
        record["trace"]["samples"] = [r for r in rows if r[column["spline"]] > 0.05]
    elif change == "late_start_past_finish":
        # An out-lap: recording begins after the line and its last sample is the next lap's.
        kept = [r for r in rows if r[column["spline"]] > 0.05]
        after = list(kept[-1])
        after[column["spline"]] = 0.0005
        after[column["eMs"]] += 50.0
        record["trace"]["samples"] = [*kept, after]
    elif change == "early_end":
        record["trace"]["samples"] = [r for r in rows if r[column["spline"]] < 0.9]
    elif change == "duration":
        record["lap"]["lap_ms"] *= 1.2
    elif change == "time_gap":
        # A hole in the recording while total duration still agrees.
        cut = next(i for i in range(middle, len(rows)) if _gap(rows, column, middle, i) > 1000)
        del rows[middle + 1 : cut]
    elif change == "brake":
        rows[middle][column["brake"]] = 1.5
    elif change == "speed":
        stop = next(i for i, r in enumerate(rows) if r[column["speed"]] == 0.0)
        rows[stop][column["speed"]] = -3.0
    elif change == "clock":
        rows[middle][column["eMs"]] = rows[middle - 1][column["eMs"]]
    assert replay._driven_frames(record) == ([], expected, None, [])


def _gap(rows, column, start, end) -> float:
    return rows[end][column["eMs"]] - rows[start][column["eMs"]]


def test_a_session_of_laps_with_stops_is_journaled_not_skipped(laps_dir, tmp_path):
    for path in laps_dir.glob("lap_session-*.json"):
        path.write_text(json.dumps(_with_rollback(json.loads(path.read_text()))))
    out = tmp_path / "out"
    assert replay.main(["--laps-dir", str(laps_dir), "--out", str(out)]) == 0
    manifest = json.loads((out / "manifest.json").read_text())
    assert len(manifest["sessions"]) == 3
    journals, held = [], 0
    for summary in manifest["sessions"]:
        assert summary["default_output_identical"] is True
        events = read_journal(out / summary["journal"])
        for notes in (summary["laps"], [e for e in events if e["event"] == "lap"]):
            assert [(n["replayed"], n["trace_basis"]) for n in notes] == [(True, "as_driven")] * 6
            assert all(n["rollback_samples_held"] >= 6 for n in notes)
        held += sum(n["rollback_samples_held"] for n in summary["laps"])
        assert any(a["emitted"] for a in assemble_approaches(events))
        journals.append(events)
    # The report reads the same fields from the journals the replay wrote.
    pooled = feasibility_report(journals, sims=5, perms=19, seed=1)["armed_approaches"]["pooled"]
    assert (pooled["laps_as_driven"], pooled["rollback_samples_held"]) == (18, held)


def test_a_rollback_never_commits_a_cue_away_from_its_corner(laps_dir):
    """The runtime reads any backward step as a start/finish wrap (``_crossed``), so a rollback
    fed to it would count corners all round the track as reached.
    """
    assert _crossed(0.5, 0.4996, 0.9)  # the behaviour the replay must not trigger
    clean_sessions, eligible, _ = replay.discover_sessions([laps_dir])
    for path in laps_dir.glob("lap_session-*.json"):
        path.write_text(json.dumps(_with_rollback(json.loads(path.read_text()))))
    sessions, _, _ = replay.discover_sessions([laps_dir])
    reference = replay.choose_reference(sessions[0], eligible)

    def commits(session):
        events = replay.replay_session(session, reference, journal_path=None)["journal_events"]
        return [
            (e["event"], e["lap"], e["corner"], e["spline"])
            for e in events
            if e["event"] in {"commit", "emitted"}
        ]

    expected = commits(clean_sessions[0])
    assert expected and commits(sessions[0]) == expected


def test_a_stop_in_the_last_samples_counts_towards_the_lap_time():
    record = json.loads(REF_PATH.read_text(encoding="utf-8"))
    fields = record["trace"]["fields"]
    spline_i, speed_i, time_i = (fields.index(name) for name in ("spline", "speed", "eMs"))
    rows = [row for row in record["trace"]["samples"] if row[spline_i] < 0.995]
    for _ in range(6):  # three seconds at a standstill just before the line
        held = list(rows[-1])
        held[speed_i], held[time_i] = 0.0, held[time_i] + 500.0
        rows.append(held)
    record["trace"]["samples"] = rows
    record["lap"]["lap_ms"] = rows[-1][time_i] - rows[0][time_i]
    frames, reason, basis, held = replay._driven_frames(record)
    assert (len(frames), reason, basis, sum(held)) == (len(rows), None, "as_driven", 0)


def test_rollback_samples_do_not_reach_brake_calibration(laps_dir, monkeypatch):
    path = laps_dir / "lap_session-0-lap-3.json"
    rolled = _with_rollback(json.loads(path.read_text()))
    path.write_text(json.dumps(rolled))
    sessions, eligible, _ = replay.discover_sessions([laps_dir])
    learned = []
    stock = CoachRuntime.calibrate_from_driver_lap

    def spy(self, lap, **kwargs):
        learned.append(lap)
        return stock(self, lap, **kwargs)

    monkeypatch.setattr(CoachRuntime, "calibrate_from_driver_lap", spy)
    reference = replay.choose_reference(sessions[0], eligible)
    replay.replay_session(sessions[0], reference, journal_path=None)
    assert len(learned) == 12  # six laps, once per arm of the identity check
    raw = lap_trace_from_archive(rolled)
    assert list(raw.spline) != sorted(raw.spline)
    position = list(learned[2].spline)
    assert position == sorted(position)
    # A clean lap is still calibrated from its archive, exactly as the live server does it.
    assert learned[0] == lap_trace_from_archive(sessions[0].laps[0].record)


@pytest.mark.parametrize(
    ("pressed", "onsets"),
    [
        (lambda i: i in (0, 13, 14), 0),  # one sample, released while rolling back, then two
        (lambda i: 7 <= i <= 16, 0),  # pressed while rolling back, held into the drive away
        (lambda i: -3 <= i <= 16, 1),  # pressed on the way in and held throughout
        (lambda i: 7 <= i <= 10 or 14 <= i <= 18, 1),  # released, then a new application
    ],
)
def test_calibration_neither_joins_nor_learns_brake_applications_from_a_rollback(pressed, onsets):
    record = _with_rollback(json.loads(REF_PATH.read_text(encoding="utf-8")))
    fields, rows = record["trace"]["fields"], record["trace"]["samples"]
    spline_i, brake_i = fields.index("spline"), fields.index("brake")
    # The stop is samples 1-6 after this one and the rollback samples 7-12.
    start = next(i for i, row in enumerate(rows) if row[spline_i] > 0.5)
    assert rows[start + 13][spline_i] > rows[start][spline_i]  # driving on again
    for offset in range(-30, 31):
        rows[start + offset][brake_i] = 1.0 if pressed(offset) else 0.0
    frames, _, basis, held = replay._driven_frames(record)
    trace = replay._calibration_trace(record, frames, basis, held)
    window = (rows[start - 30][spline_i], rows[start + 30][spline_i])
    assert len(sustained_brake_onsets(trace, *window)) == onsets


def test_a_managed_lap_with_a_stop_stays_ineligible_and_is_named(tmp_path, monkeypatch):
    """Eligibility is the shared ``analysis`` policy; the replay does not override it."""
    ledger = tmp_path / "attributions.json"
    ledger.write_text(json.dumps({"schema_version": 1, "entries": []}), encoding="utf-8")
    monkeypatch.setenv(ATTRIBUTIONS_ENV, str(ledger))
    units = {
        "spline": "normalized",
        "speed": "km/h",
        "eMs": "ms",
        "throttle": "ratio",
        "brake": "ratio",
        "steer": "steering_wheel_deg",
        "gear": "gear",
        "px": "m",
        "py": "m",
        "pz": "m",
    }
    base = json.loads(REF_PATH.read_text(encoding="utf-8"))
    base.update(schema_version=1, source="in_game", session_uuid="managed")
    base["track"]["layout"] = None
    laps = tmp_path / "laps"
    laps.mkdir()
    for lap_n, record in enumerate((copy.deepcopy(base), _with_rollback(base)), start=1):
        record["lap_uuid"] = f"managed-{lap_n}"
        record["lap"].update(lap_n=lap_n, complete=True)
        record["qualification"] = build_qualification(
            record,
            authority="shared",
            origin="synthetic_contract_test",
            supported_uses={use: use == "analysis" for use in USES},
            channels={k: {"unit": v, "basis": "measured"} for k, v in units.items()},
            evidence=[{"kind": "synthetic_intervention", "sha256": "f" * 64}],
        )
        (laps / f"lap_{lap_n}.json").write_text(json.dumps(record))
    _, eligible, rejected = replay.discover_sessions([laps], min_laps=1)
    assert [lap.lap_uuid for lap in eligible] == ["managed-1"]
    assert [(Path(r["path"]).name, r["reason"]) for r in rejected] == [
        ("lap_2.json", "analysis: nonmonotonic_trace")
    ]


def test_a_journal_that_changes_coaching_is_an_error(laps_dir, monkeypatch):
    sessions, eligible, _ = replay.discover_sessions([laps_dir])
    reference = replay.choose_reference(sessions[0], eligible)
    stock = replay.TrialRecorder.observe

    def meddling(self, frame, *, t_ms=None):
        return stock(self, frame, t_ms=t_ms)[:0]  # a recorder that swallows cues

    monkeypatch.setattr(replay.TrialRecorder, "observe", meddling)
    with pytest.raises(replay.ReplayError, match="coaching_output_changed_by_journal"):
        replay.replay_session(sessions[0], reference, journal_path=None)
