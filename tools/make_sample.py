"""Build the small sample data set in sample_data/ from a full REFRACT recording.

Copies a few frame groups verbatim (compression and dtypes preserved) from
recorded files into new files with the same name. Used once to create the
sample data shipped with the repository; kept for reproducibility.

    python tools/make_sample.py <dataset_root>

<dataset_root> is the folder holding the day folders (20260502, 20260627, ...).
"""
import argparse
import os

import h5py

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, '..', 'sample_data')

# (day folder, file name, frame groups to copy, output subfolder)
SELECTION = [
    ('20260627', 'radar_log_20260627_080938.h5',
     [f'frame_{n:05d}' for n in range(20, 28)], 'run_20260627'),
    ('20260627', 'radar_log_20260627_081112.h5',
     [f'frame_{n:05d}' for n in range(0, 8)], 'run_20260627'),
    # Early file format: unpadded group names (lexicographic order != frame order)
    ('20260502', 'radar_log_20260502_080121.h5',
     ['frame_1', 'frame_2', 'frame_10'], 'legacy_20260502'),
]


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument('dataset_root')
    args = parser.parse_args()

    for day, name, groups, sub in SELECTION:
        src = os.path.join(args.dataset_root, day, name)
        dst_dir = os.path.join(OUT, sub)
        os.makedirs(dst_dir, exist_ok=True)
        dst = os.path.join(dst_dir, name)
        with h5py.File(src, 'r') as fin, h5py.File(dst, 'w') as fout:
            for grp in groups:
                fin.copy(fin[grp], fout, name=grp)
        print(f'{dst}: {len(groups)} frames, {os.path.getsize(dst) / 1e6:.1f} MB')


if __name__ == '__main__':
    main()
