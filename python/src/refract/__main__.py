"""Command line interface: ``refract view|info|export`` (or ``python -m refract ...``)."""
import argparse
import sys


def main(argv=None):
    parser = argparse.ArgumentParser(prog='refract', description='REFRACT radar data tools')
    sub = parser.add_subparsers(dest='command', required=True)

    p_view = sub.add_parser('view', help='interactive frame scrubber')
    p_view.add_argument('path', help='recording folder, .h5 file')
    p_view.add_argument('--frame', type=int, default=0, help='start frame (0-based)')
    p_view.add_argument('--size', type=int, default=768, help='PPI image size [px]')
    p_view.add_argument('--display', action='store_true', help='show display-mapped grid instead of raw')
    p_view.add_argument('--fps', type=float, default=10, help='playback rate [frames/s]')
    p_view.add_argument('--head-up', action='store_true', help='show bow-relative (head-up) instead of North-up')
    p_view.add_argument('--heading-offset', type=float, default=0.0, help='added to heading_true [deg]')
    p_view.add_argument('--recursive', action='store_true', help='include files in subfolders')

    p_info = sub.add_parser('info', help='summary of a recording')
    p_info.add_argument('path')
    p_info.add_argument('--recursive', action='store_true')

    p_exp = sub.add_parser('export', help='render frames to .mp4 (ffmpeg) or .gif')
    p_exp.add_argument('path')
    p_exp.add_argument('output')
    p_exp.add_argument('--start', type=int, default=0)
    p_exp.add_argument('--stop', type=int, default=None)
    p_exp.add_argument('--step', type=int, default=1)
    p_exp.add_argument('--fps', type=float, default=10)
    p_exp.add_argument('--size', type=int, default=768)
    p_exp.add_argument('--display', action='store_true')
    p_exp.add_argument('--head-up', action='store_true')
    p_exp.add_argument('--heading-offset', type=float, default=0.0)

    args = parser.parse_args(argv)
    from . import export_video, open_run, view

    if args.command == 'info':
        print(open_run(args.path, recursive=args.recursive).summary())
    elif args.command == 'view':
        run = open_run(args.path, recursive=args.recursive)
        print(run.summary())
        view(run, start=args.frame, size=args.size, use_raw=not args.display, fps=args.fps,
             north_up=not args.head_up, heading_offset=args.heading_offset)
    elif args.command == 'export':
        export_video(args.path, args.output, start=args.start, stop=args.stop, step=args.step,
                     fps=args.fps, size=args.size, use_raw=not args.display,
                     north_up=not args.head_up, heading_offset=args.heading_offset)
    return 0


if __name__ == '__main__':
    sys.exit(main())
