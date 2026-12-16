import pytest
from oadr30.config import OADR3Config
from oadr30.events import Event

START = '2026-12-07T00:00:00-08:00'


def make_event(event_id='e1', event_period=None, intervals=None):
    period = {'start': START, 'duration': 'PT1H'}
    period.update(event_period or {})
    intervals = intervals if intervals is not None else [{'id': i, 'payloads': [{'type': 'PRICE', 'values': [0.1 + i]}]} for i in range(4)]
    return {'id': event_id, 'programID': 'p', 'intervalPeriod': period, 'intervals': intervals}


def starts(event_json):
    return [ts.getStartTime() for ts in Event(event_json).getTimeSeriesValues()]


@pytest.fixture(autouse=True)
def config():
    saved = (OADR3Config.randomize_start, OADR3Config.randomize_seed, OADR3Config.events_start_now, OADR3Config.duration_scale)
    OADR3Config.randomize_start, OADR3Config.randomize_seed = True, 'seed-a'
    OADR3Config.events_start_now, OADR3Config.duration_scale = False, 1.0
    yield
    OADR3Config.randomize_start, OADR3Config.randomize_seed, OADR3Config.events_start_now, OADR3Config.duration_scale = saved


def offsets(event_json):
    OADR3Config.randomize_start = False
    base = starts(event_json)
    OADR3Config.randomize_start = True
    shifted = starts(event_json)
    return [(s - b).total_seconds() for s, b in zip(shifted, base)]


def test_no_randomize_start_means_no_offset():
    assert offsets(make_event()) == [0, 0, 0, 0]


def test_event_offset_is_shared_and_within_range():
    result = offsets(make_event(event_period={'randomizeStart': 'PT1H'}))
    assert len(set(result)) == 1
    assert result[0] != 0 and abs(result[0]) <= 3600


def test_offset_is_the_same_every_time_the_events_are_read():
    event = make_event(event_period={'randomizeStart': 'PT1H'})
    assert starts(event) == starts(event)


def test_offset_differs_between_seeds_and_events():
    event = make_event(event_period={'randomizeStart': 'PT1H'})
    a = offsets(event)
    OADR3Config.randomize_seed = 'seed-b'
    assert offsets(event) != a
    OADR3Config.randomize_seed = 'seed-a'
    assert offsets(make_event(event_id='e2', event_period={'randomizeStart': 'PT1H'})) != a


def test_offsets_can_be_negative_and_positive():
    values = []
    for i in range(40):
        values += offsets(make_event(event_id=f'e{i}', event_period={'randomizeStart': 'PT1H'}))[:1]
    assert min(values) < 0 < max(values)


def test_interval_with_its_own_randomize_start_draws_again_for_itself_and_the_rest():
    intervals = [{'id': i, 'payloads': [{'type': 'PRICE', 'values': [0.1]}]} for i in range(4)]
    intervals[2]['intervalPeriod'] = {'start': START, 'duration': 'PT1H', 'randomizeStart': 'PT30M'}
    result = offsets(make_event(event_period={'randomizeStart': 'PT1H'}, intervals=intervals))
    assert result[0] == result[1]
    assert result[2] == result[3]
    assert result[2] != result[0] and abs(result[2]) <= 1800


def test_interval_without_event_randomize_start_gets_none_until_it_sets_its_own():
    intervals = [{'id': i, 'payloads': [{'type': 'PRICE', 'values': [0.1]}]} for i in range(3)]
    intervals[1]['intervalPeriod'] = {'start': START, 'duration': 'PT1H', 'randomizeStart': 'PT10M'}
    result = offsets(make_event(intervals=intervals))
    assert result[0] == 0
    assert result[1] == result[2] != 0


def test_offset_is_scaled_with_duration_scale():
    OADR3Config.duration_scale = 1 / 360
    result = offsets(make_event(event_period={'randomizeStart': 'PT1H'}))
    assert 0 < abs(result[0]) <= 10


def test_not_applied_when_switched_off_or_when_events_start_now():
    event = make_event(event_period={'randomizeStart': 'PT1H'})
    OADR3Config.randomize_start = False
    assert starts(event) == starts(event)
    base = starts(event)
    OADR3Config.randomize_start = True
    OADR3Config.events_start_now = True
    assert starts(event) == base


@pytest.mark.parametrize('bad', [None, '', 'garbage', 5, 'PT0S'])
def test_missing_or_invalid_randomize_start_is_ignored(bad):
    assert offsets(make_event(event_period={'randomizeStart': bad})) == [0, 0, 0, 0]
