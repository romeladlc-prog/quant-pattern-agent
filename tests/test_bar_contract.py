"""Point-in-time contract: calendar, availability, completeness, revisions and leakage."""
from dataclasses import replace

import pandas as pd
import pytest

from src.data import market_calendar as mc
from src.data.bar_contract import (BAR_COLUMNS, AvailabilityPolicy, assert_available, join_asof_available,
                                   revision_history, revisions_as_of, seal, usable_at)
from src.data.raw_store import load_raw, save_raw
from src.patterns.engine import run_pattern_engine
from src.patterns.evidence import attach_timeframe, build_evidence
from tests.data_fixtures import daily_raw, dataset, quarter_hours, raw_frame


def ts(text):
    return pd.Timestamp(text, tz=mc.NY).tz_convert("UTC")


def test_calendar_holidays_early_close_and_range():
    days = [str(d) for d in mc.sessions(pd.Timestamp("2024-11-25").date(), pd.Timestamp("2024-11-30").date())]
    assert days == ["2024-11-25", "2024-11-26", "2024-11-27", "2024-11-29"]
    assert mc.session_bounds(pd.Timestamp("2024-11-29").date())[1] == ts("2024-11-29 13:00")
    assert not mc.is_session(pd.Timestamp("2025-01-09").date())
    with pytest.raises(ValueError):
        mc.is_session(pd.Timestamp("2090-01-03").date())


def test_dst_moves_utc_open_not_local_open():
    before, after = (mc.session_bounds(pd.Timestamp(d).date())[0] for d in ("2025-03-07", "2025-03-10"))
    assert (before.hour, after.hour) == (14, 13)
    bars = dataset(pd.concat([quarter_hours("2025-03-07"), quarter_hours("2025-03-10")]),
                   "2025-03-07", "2025-03-11", "1Hour").bars
    assert bars.open_time.dt.tz_convert(mc.NY).dt.strftime("%H:%M").iloc[[0, 7]].tolist() == ["09:30"]*2


def test_daily_is_available_after_postmarket_plus_delay():
    bars = dataset(daily_raw("2024-11-27", "2024-11-29"), "2024-11-27", "2024-11-30").bars
    assert bars.close_time.tolist() == [ts("2024-11-27 16:00"), ts("2024-11-29 13:00")]
    assert bars.available_at.tolist() == [ts("2024-11-27 20:16"), ts("2024-11-29 17:16")]
    assert set(bars.availability_basis) == {"reconstructed"}


def test_intraday_delay_depends_on_feed_and_is_never_zero():
    raw = quarter_hours("2025-03-10")
    sip, iex = (dataset(raw, "2025-03-10", "2025-03-11", "15Min", feed=f).bars for f in ("sip", "iex"))
    assert (sip.available_at - sip.close_time).unique().tolist() == [pd.Timedelta(minutes=16)]
    assert (iex.available_at - iex.close_time).unique().tolist() == [pd.Timedelta(minutes=1)]
    with pytest.raises(ValueError):
        AvailabilityPolicy(pd.Timedelta(0), pd.Timedelta(0))
    with pytest.raises(ValueError, match="política"):
        dataset(raw, "2025-03-10", "2025-03-11", "15Min", feed="otc")


def test_early_close_excludes_postmarket_and_flags_short_block():
    raw = quarter_hours("2024-11-29", "09:30", "17:00")
    bars = dataset(raw, "2024-11-29", "2024-11-30", "4Hour").bars
    assert len(bars) == 1 and bars.close_time.iloc[0] == ts("2024-11-29 13:00")
    assert bars.quality_flag.tolist() == ["short_block"] and bars.volume.iloc[0] == 14*1000


def test_offgrid_bar_does_not_stand_in_for_a_missing_slot():
    raw = quarter_hours("2025-03-10")
    stamps = raw.index.get_level_values("timestamp").to_series().reset_index(drop=True)
    stamps[3] += pd.Timedelta(minutes=5)
    bars = dataset(raw_frame(stamps, raw.close), "2025-03-10", "2025-03-11", "1Hour").bars
    assert bars.quality_flag.iloc[0] == "missing_slots"


def test_missing_slot_and_regular_four_hour_blocks():
    raw = quarter_hours("2025-03-10")
    assert dataset(raw, "2025-03-10", "2025-03-11", "4Hour").bars.quality_flag.tolist() == ["ok", "short_block"]
    gap = raw.drop(raw.index[3])
    bars = dataset(gap, "2025-03-10", "2025-03-11", "1Hour").bars
    assert bars.quality_flag.tolist() == ["missing_slots"] + ["ok"]*5 + ["short_block"]


def test_bar_not_final_at_download_is_in_progress():
    raw = daily_raw("2025-03-10", "2025-03-11")
    early = dataset(raw, "2025-03-10", "2025-03-12", ingested_at=ts("2025-03-11 17:00"))
    assert early.bars.quality_flag.tolist() == ["ok", "in_progress"]
    assert not early.bars.is_complete.iloc[1]


def test_holiday_week_complete_and_partial_week_not():
    raw = daily_raw("2025-04-14", "2025-04-23")  # Good Friday 2025-04-18
    week = dataset(raw, "2025-04-14", "2025-04-24", "1Week")
    assert week.bars.quality_flag.tolist() == ["ok", "missing_sessions"]
    assert week.bars.close_time.iloc[0] == ts("2025-04-17 16:00")
    assert week.bars.available_at.iloc[1] == ts("2025-04-25 20:16")
    assert week.meta.timeframe == "1Week"


def test_week_downloaded_before_friday_is_published_is_not_complete():
    window, at = ("2023-10-30", "2023-11-04"), ts("2023-11-03 20:14")  # found by the viewer's replay test
    full, to_thursday = daily_raw("2023-10-30", "2023-11-03"), daily_raw("2023-10-30", "2023-11-02")
    assert dataset(full, *window, "1Week", ingested_at=at).bars.quality_flag.tolist() == ["in_progress"]
    assert not dataset(to_thursday, *window, "1Week", ingested_at=at).bars.is_complete.any()
    assert dataset(full, *window, "1Week", ingested_at=ts("2023-11-03 20:16")).bars.is_complete.all()


def test_missing_sessions_are_reported_not_filled():
    data = dataset(daily_raw("2025-03-10", "2025-03-14", skip={"2025-03-12"}), "2025-03-10", "2025-03-15")
    assert data.meta.missing_sessions == ("2025-03-12",) and len(data.bars) == 4


def test_invalid_rows_and_labels_fail_closed():
    raw = daily_raw("2025-03-10", "2025-03-11")
    raw.iloc[0, raw.columns.get_loc("high")] = .5
    assert dataset(raw, "2025-03-10", "2025-03-12").bars.quality_flag.tolist() == ["invalid_ohlcv", "ok"]
    with pytest.raises(ValueError):
        dataset(raw_frame([ts("2025-01-09")], [1]), "2025-01-08", "2025-01-10")
    with pytest.raises(ValueError, match="duplicados"):
        dataset(pd.concat([raw, raw]), "2025-03-10", "2025-03-12")
    with pytest.raises(ValueError, match="zona"):
        usable_at(dataset(raw, "2025-03-10", "2025-03-12"), "2025-03-12")


def test_empty_response_keeps_schema():
    empty = dataset(pd.DataFrame(), "2025-03-10", "2025-03-12")
    full = dataset(daily_raw("2025-03-10", "2025-03-11"), "2025-03-10", "2025-03-12")
    assert list(empty.bars) == BAR_COLUMNS and empty.bars.dtypes.equals(full.bars.dtypes)
    assert empty.meta.missing_sessions == ("2025-03-10", "2025-03-11")


def test_hash_is_reproducible_and_tracks_content_feed_and_adjustment():
    raw = daily_raw("2025-03-10", "2025-03-14")
    args = (raw, "2025-03-10", "2025-03-15")
    first = dataset(*args).meta.content_hash
    assert first == dataset(*args, ingested_at=ts("2026-07-01")).meta.content_hash
    changed = raw.copy()
    changed.iloc[2, 4] += 1
    others = {dataset(changed, *args[1:]).meta.content_hash, dataset(*args, feed="iex").meta.content_hash,
              dataset(*args, adjustment="split").meta.content_hash}
    assert first not in others and len(others) == 3


def test_seal_rejects_null_or_early_availability():
    data = dataset(daily_raw("2025-03-10", "2025-03-11"), "2025-03-10", "2025-03-12")
    for value in (pd.NaT, data.bars.close_time.iloc[0]):
        with pytest.raises(ValueError, match="Contrato"):
            seal(data.bars.assign(available_at=value), data.meta)


def test_prefix_future_rows_never_change_what_was_usable():
    raw = daily_raw("2025-03-03", "2025-03-28")
    decision = ts("2025-03-14 21:00")
    full = usable_at(dataset(raw, "2025-03-03", "2025-03-29"), decision)
    stamps = raw.index.get_level_values("timestamp")
    prefix = usable_at(dataset(raw.loc[stamps <= decision], "2025-03-03", "2025-03-29"), decision)
    pd.testing.assert_frame_equal(full, prefix)
    assert_available(full, decision)
    with pytest.raises(ValueError, match="Fuga"):
        assert_available(full, decision - pd.Timedelta(days=1))
    with pytest.raises(ValueError, match="nulo"):
        assert_available(full.assign(available_at=pd.NaT), decision)


def test_revision_is_visible_only_from_its_own_download():
    raw = daily_raw("2025-03-10", "2025-03-12")
    fixed = raw.copy()
    fixed.iloc[0, fixed.columns.get_loc("volume")] = 5555
    window = ("2025-03-10", "2025-03-13")
    first = dataset(raw, *window, ingested_at=ts("2025-03-13 09:00"))
    second = dataset(fixed, *window, ingested_at=ts("2025-03-20 09:00"))
    history = revision_history([second, first])
    assert len(history) == 4 and history.revision.max() == 1
    assert revisions_as_of(history, ts("2025-03-19 09:00")).volume.iloc[0] == 1000
    after = revisions_as_of(history, ts("2025-03-20 09:00"))
    assert after.volume.iloc[0] == 5555 and after.availability_basis.iloc[0] == "observed"


def test_late_and_withdrawn_bars_are_dated_by_the_download_that_showed_them():
    window = ("2025-03-10", "2025-03-13")
    complete = daily_raw("2025-03-10", "2025-03-12")
    partial = complete.drop(complete.index[1])
    seen = [ts("2025-03-13 09:00"), ts("2025-03-20 09:00"), ts("2025-03-21 09:00")]
    versions = [dataset(raw, *window, ingested_at=at) for raw, at in zip((partial, complete, partial), seen)]
    history = revision_history(versions)
    counts = [len(revisions_as_of(history, at)) for at in seen]
    assert counts == [2, 3, 2]
    with pytest.raises(ValueError):
        revision_history([versions[0], replace(versions[1], meta=replace(versions[1].meta, feed="iex"))])


def test_join_uses_availability_and_rejects_null_times():
    left = pd.DataFrame({"decision_at": [ts("2025-03-10 20:15"), ts("2025-03-10 20:16")]})
    right = pd.DataFrame({"available_at": [ts("2025-03-10 20:16")], "value": [1.]})
    assert join_asof_available(left, right).value.isna().tolist() == [True, False]
    with pytest.raises(ValueError):
        join_asof_available(left, right.assign(available_at=pd.NaT))


def test_multitimeframe_context_waits_for_daily_availability():
    days = pd.bdate_range("2025-03-03", "2025-03-14").strftime("%Y-%m-%d")
    hourly = dataset(pd.concat([quarter_hours(d) for d in days]), "2025-03-03", "2025-03-15", "1Hour").bars
    daily = dataset(daily_raw("2025-03-03", "2025-03-14"), "2025-03-03", "2025-03-15").bars
    primary, other = build_evidence(hourly, "1Hour").frame, build_evidence(daily, "1Day", light=True).frame
    joined = attach_timeframe(primary, other, "1Day")
    seen = joined.dropna(subset=["d1_close_time"])
    assert (seen.d1_close_time.dt.date < seen.close_time.dt.date).all()
    legacy = attach_timeframe(build_evidence(hourly.drop(columns="available_at"), "1Hour").frame,
                              build_evidence(daily.drop(columns="available_at"), "1Day", light=True).frame, "1Day")
    assert "decision_at" in legacy and legacy.close_time.equals(joined.close_time)
    with pytest.raises(ValueError, match="mix"):
        attach_timeframe(primary, build_evidence(daily.drop(columns="available_at"), "1Day", light=True).frame, "1Day")


def test_block_closing_with_the_session_cannot_see_that_days_daily_bar():
    # 12:00-16:00 closes at the same instant as the daily bar but is usable at 16:16, not 20:16.
    days = ["2025-03-10", "2025-03-11", "2025-03-12"]
    hours = pd.DatetimeIndex([]).tz_localize("UTC").append([pd.date_range(
        f"{d} 04:00", f"{d} 20:00", freq="1h", inclusive="left", tz=mc.NY).tz_convert("UTC") for d in days])
    window = ("2025-03-10", "2025-03-13")
    blocks = dataset(raw_frame(hours, [100.]*len(hours)), *window, "4Hour", session="extended").bars
    daily = dataset(daily_raw(*days[::2]), *window).bars
    joined = attach_timeframe(build_evidence(blocks, "4Hour").frame,
                              build_evidence(daily, "1Day", light=True).frame, "1Day")
    clock = joined.close_time.dt.tz_convert(mc.NY)
    afternoon, evening = (joined.loc[clock.dt.hour.eq(hour)].reset_index(drop=True) for hour in (16, 20))
    assert afternoon.d1_close_time.isna().tolist() == [True, False, False]
    assert afternoon.d1_close_time.tolist()[1:] == daily.close_time.tolist()[:2]
    assert evening.d1_close_time.tolist() == daily.close_time.tolist()


def test_joins_accept_frames_with_different_time_resolution():
    hourly = dataset(quarter_hours("2025-03-11"), "2025-03-11", "2025-03-12", "1Hour").bars
    daily = dataset(daily_raw("2025-03-10", "2025-03-10"), "2025-03-10", "2025-03-11").bars
    coarse = daily.assign(**{c: daily[c].dt.as_unit("us") for c in ("timestamp", "close_time", "available_at")})
    primary = build_evidence(hourly, "1Hour").frame
    joined = [attach_timeframe(primary, build_evidence(bars, "1Day", light=True).frame, "1Day")
              for bars in (daily, coarse)]
    assert joined[1].d1_close_time.notna().all()
    assert (joined[0].d1_close_time == joined[1].d1_close_time).all()
    left = hourly[["available_at"]].rename(columns={"available_at": "decision_at"})
    assert join_asof_available(left, coarse[["available_at", "close"]]).close.eq(1).all()


def test_pattern_engine_runs_on_contract_bars():
    daily = dataset(daily_raw("2024-06-03", "2025-03-14"), "2024-06-03", "2025-03-15")
    weekly = dataset(daily_raw("2024-06-03", "2025-03-14"), "2024-06-03", "2025-03-15", "1Week")
    run = run_pattern_engine("T", "1Day", daily.bars, context_bars={"1Week": weekly.bars}, use_quant=False)
    friday = run.evidence.loc[run.evidence.close_time.eq(ts("2025-03-07 16:00"))].iloc[0]
    assert friday.w1_close_time == ts("2025-03-07 16:00")


def test_raw_store_is_write_once_and_detects_tampering(tmp_path):
    raw = daily_raw("2025-03-10", "2025-03-12")
    request = {"symbol": "T", "timeframe": "1Day", "feed": "sip", "adjustment": "raw", "start": "a",
               "end": "b", "ingested_at": "c"}
    manifest = save_raw(raw, request, tmp_path)
    loaded, saved = load_raw(manifest)
    pd.testing.assert_frame_equal(loaded, raw, check_freq=False)
    assert saved["feed"] == "sip"
    with pytest.raises(FileExistsError):
        save_raw(raw, request, tmp_path)
    original = manifest.read_text(encoding="utf-8")
    manifest.write_text(original.replace('"sip"', '"iex"'), encoding="utf-8")
    with pytest.raises(ValueError, match="petición"):
        load_raw(manifest)
    manifest.write_text(original, encoding="utf-8")
    data = next(tmp_path.rglob("*.parquet"))
    data.write_bytes(data.read_bytes() + b"x")
    with pytest.raises(ValueError, match="manifiesto"):
        load_raw(manifest)
