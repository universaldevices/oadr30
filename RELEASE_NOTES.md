# Release notes

## 1.2.1

### Fixed

- `randomizeStart` was never applied. The library read the field as `randomizedStart` (with a "d"), which is not the name OpenADR 3 uses, so intervals always started at their nominal time. It also called `toSeconds` without parentheses.
- Offsets are now positive or negative within the `randomizeStart` range. Before, they could only be positive.
- Offsets no longer change every time the events are read. They are derived from a seed, the event id and the draw position, so repeated polls give identical start times and the scheduler does not restart because of them.

### Behavior, per the OpenADR 3.1.1 User Guide

- One offset is drawn for each event, and it shifts every interval of that event.
- An interval that sets its own `randomizeStart` draws again, and the new offset applies to it and to the intervals after it.
- The range is scaled by `OADR3Config.duration_scale`, like durations.

### New settings

- `OADR3Config.randomize_start` (default `True`): set it to `False` to ignore `randomizeStart` completely.
- `OADR3Config.randomize_seed` (default `None`): seed that makes offsets differ between VENs. With `None`, a random value chosen when the module loads is used, so offsets stay the same for the life of the process. Set it to a value unique to the VEN to keep offsets across restarts.
- Randomization is never applied while `OADR3Config.events_start_now` is `True`, because start times are mocked up in that mode.

### Upgrade note

Events whose intervals carry `randomizeStart` now have their start times shifted. A VTN that puts `randomizeStart` on every hourly price interval, as the SMUD pilot VTN does (`PT1H`), will see each price segment start up to an hour early or late. If you do not want that for price signals, set `OADR3Config.randomize_start = False`.

### Tests

- Added `tests/randomize_start_test.py`, which runs offline.
