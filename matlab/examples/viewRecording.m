%% Scrub through a recording with the interactive viewer
%   Keys: left/right one frame, page up/down ten frames, home/end, space play/pause,
%   r raw/display-mapped grid, n North-up/head-up.
    clear
    close all

    folderRepo = fullfile( fileparts( mfilename( 'fullpath' ) ), '..', '..' );
    addpath( fullfile( folderRepo, 'matlab' ) );
    pathRecording = fullfile( folderRepo, 'sample_data', 'run_20260627' );   % or a folder of the full data set

    structView.doNorthUp = 1;
    structView.headingOffset = 0;      % [deg], see docs/data_format.md section 4
    structView.framesPerSecond = 10;
    viewer = refract.viewRun( pathRecording, structView );

%% Export a video of the first frames (optional)
    doExport = 0;
    if( doExport == 1 )
        structView.idxFrames = 1 : min( 200, viewer.structRun.numFrames );
        refract.exportVideo( viewer.structRun, fullfile( tempdir, 'refract_run.mp4' ), structView );
    end
