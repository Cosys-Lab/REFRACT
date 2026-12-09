"""Tests on the sample data shipped in ../../sample_data. Run with ``pytest python/tests``."""
import os

import h5py
import matplotlib
import numpy as np
import pytest

matplotlib.use('Agg')

import refract  # noqa: E402

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'sample_data')
RUN = os.path.join(ROOT, 'run_20260627')
LEGACY = os.path.join(ROOT, 'legacy_20260502', 'radar_log_20260502_080121.h5')
REFERENCE = os.path.join(ROOT, 'reference', 'ppi_reference.h5')


@pytest.fixture(scope='module')
def run():
    return refract.open_run(RUN)


def test_list_files():
    files = refract.list_files(RUN)
    assert [os.path.basename(f) for f in files] == ['radar_log_20260627_080938.h5',
                                                    'radar_log_20260627_081112.h5']


def test_legacy_frames_sorted_numerically():
    data = refract.load_file(LEGACY)
    assert [f['group'] for f in data['frames']] == ['frame_1', 'frame_2', 'frame_10']
    assert np.all(np.diff(data['timestamps']) > 0)


def test_frame_content(run):
    frame = run[0]
    rd = frame['radar_data']
    assert rd['polar_grid'].shape == (2048, 1024) and rd['polar_grid'].dtype == np.uint8
    assert rd['polar_grid_raw'].shape == (2048, 1024)
    assert rd['bearing_deg'].shape == (2048,) and np.all(np.diff(rd['bearing_deg']) > 0)
    assert rd['range_meters'][0] == 0 and rd['range_meters'][-1] == frame['radar_config']['range_meters']
    assert rd['time_utc'].year == 2026
    assert set(np.unique(rd['polar_grid_raw'])) <= set(range(0, 256, 17))
    assert np.isfinite(frame['platform']['latitude'])
    ais = frame['ais']
    assert ais['count'] == len(ais['mmsi']) == len(ais['ship_name'])


def test_run_index(run):
    assert len(run) == 16
    track = run.track
    assert np.all(np.diff(track['timestamp']) > 0)
    assert np.all(np.isfinite(track['latitude']))
    assert run[15]['group'] == 'frame_00007'


def test_scan_convert_matches_reference(run):
    with h5py.File(REFERENCE, 'r') as h5:
        frame = run[int(h5.attrs['run_index'])]
        size = int(h5.attrs['size'])
        offset = float(h5.attrs['heading_offset'])
        for name in ('north_up_raw', 'head_up_raw', 'north_up_display'):
            ref = h5[name]
            img, max_range = refract.scan_convert(frame, size, bool(ref.attrs['use_raw']),
                                                  bool(ref.attrs['north_up']), offset)
            assert max_range == ref.attrs['max_range']
            np.testing.assert_allclose(img, ref[()], atol=1e-3)


def test_rotation_is_spoke_shift(run):
    frame = run[0]
    rd = frame['radar_data']
    grid = rd['polar_grid_raw']
    img_a, _ = refract.scan_convert_grid(grid, rd['bearing_deg'], rd['range_meters'], 128, 360.0)
    img_b, _ = refract.scan_convert_grid(grid, rd['bearing_deg'], rd['range_meters'], 128, 0.0)
    np.testing.assert_allclose(img_a, img_b)
    # A 90 deg rotation turns the image by a quarter turn (clockwise)
    img_c, _ = refract.scan_convert_grid(grid, rd['bearing_deg'], rd['range_meters'], 128, 90.0)
    np.testing.assert_allclose(img_c, np.rot90(img_b, -1), atol=1e-3)


def test_viewer_steps_through_run(run):
    viewer = refract.Viewer(run, size=128, interactive=False)
    for idx in range(len(run)):
        viewer.show_frame(idx)
    viewer.north_up = False
    viewer.show_frame(0)
    viewer.plt.close(viewer.fig)


def test_export_gif(run, tmp_path):
    out = tmp_path / 'clip.gif'
    refract.export_video(run, str(out), stop=3, size=128, dpi=40)
    assert out.stat().st_size > 0
