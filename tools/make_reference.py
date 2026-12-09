"""Write sample_data/reference/ppi_reference.h5, the cross-language test reference.

Both the Python tests and the MATLAB tests scan-convert the same sample frame
and compare against these images, so the two implementations stay identical.

    python tools/make_reference.py
"""
import os
import sys

import h5py
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, '..', 'python', 'src'))
import refract  # noqa: E402

SAMPLE = os.path.join(HERE, '..', 'sample_data', 'run_20260627')
OUT = os.path.join(HERE, '..', 'sample_data', 'reference', 'ppi_reference.h5')
SIZE = 256
FRAME = 3


def main():
    run = refract.open_run(SAMPLE)
    frame = run[FRAME]
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    with h5py.File(OUT, 'w') as h5:
        h5.attrs['file'] = frame['file']
        h5.attrs['group'] = frame['group']
        h5.attrs['run_index'] = FRAME
        h5.attrs['size'] = SIZE
        h5.attrs['heading_offset'] = -10.0
        for name, north_up, use_raw in [('north_up_raw', True, True), ('head_up_raw', False, True),
                                        ('north_up_display', True, False)]:
            img, max_range = refract.scan_convert(frame, SIZE, use_raw, north_up, heading_offset=-10.0)
            ds = h5.create_dataset(name, data=img.astype(np.float32), compression='gzip')
            ds.attrs['north_up'] = int(north_up)
            ds.attrs['use_raw'] = int(use_raw)
            ds.attrs['max_range'] = max_range
        track = run.track
        for key in ('timestamp', 'latitude', 'longitude', 'heading_true', 'cog'):
            h5.create_dataset(f'track/{key}', data=track[key])
    print(f'wrote {OUT}')


if __name__ == '__main__':
    main()
