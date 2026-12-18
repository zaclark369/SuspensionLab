"""TCX lap parsing — the lap button is the trailside marker, so this is the
one place a Garmin export format change would silently break the workflow."""
from datetime import datetime, timezone

import pytest

from suspensionlab.telemetry.sync import load_tcx

TCX = """<?xml version="1.0" encoding="UTF-8"?>
<TrainingCenterDatabase xmlns="http://www.garmin.com/xmlschemas/TrainingCenterDatabase/v2">
  <Activities>
    <Activity Sport="Biking">
      <Id>2026-08-05T17:00:00.000Z</Id>
      <Lap StartTime="2026-08-05T17:00:00.000Z">
        <TotalTimeSeconds>300.0</TotalTimeSeconds>
        <DistanceMeters>1200.5</DistanceMeters>
      </Lap>
      <Lap StartTime="2026-08-05T17:05:00.000Z">
        <TotalTimeSeconds>240.0</TotalTimeSeconds>
        <DistanceMeters>980.0</DistanceMeters>
      </Lap>
    </Activity>
  </Activities>
</TrainingCenterDatabase>
"""


def _write(tmp_path, text):
    p = tmp_path / "activity.tcx"
    p.write_text(text, encoding="utf-8")
    return str(p)


def test_load_tcx_reads_laps(tmp_path):
    laps, start = load_tcx(_write(tmp_path, TCX))

    assert [lap["index"] for lap in laps] == [1, 2]
    assert laps[0]["elapsed_s"] == 300.0
    assert laps[0]["distance_m"] == 1200.5
    assert laps[1]["elapsed_s"] == 240.0

    # Lap 2 starts five minutes into the ride.
    assert laps[0]["offset_s"] == 0.0
    assert laps[1]["offset_s"] == 300.0

    # start anchors the offsets to a real instant (UTC, not local time).
    assert start == datetime(2026, 8, 5, 17, tzinfo=timezone.utc).timestamp()


def test_load_tcx_tolerates_missing_distance(tmp_path):
    stripped = TCX.replace("<DistanceMeters>1200.5</DistanceMeters>", "")
    laps, _ = load_tcx(_write(tmp_path, stripped))
    assert laps[0]["distance_m"] is None
    assert laps[0]["elapsed_s"] == 300.0


def test_load_tcx_rejects_a_file_with_no_laps(tmp_path):
    empty = """<?xml version="1.0"?>
<TrainingCenterDatabase xmlns="http://www.garmin.com/xmlschemas/TrainingCenterDatabase/v2">
  <Activities/>
</TrainingCenterDatabase>
"""
    with pytest.raises(ValueError, match="no <Lap> elements"):
        load_tcx(_write(tmp_path, empty))
