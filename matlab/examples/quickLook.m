%% Quick look at a recording: summary, one PPI, one B-scope, the track
    clear
    close all

    folderRepo = fullfile( fileparts( mfilename( 'fullpath' ) ), '..', '..' );
    addpath( fullfile( folderRepo, 'matlab' ) );
    pathRecording = fullfile( folderRepo, 'sample_data', 'run_20260627' );   % or a folder of the full data set
    idxFrame = 1;

%% Index the recording; this reads only the navigation scalars
    structRun = refract.openRun( pathRecording );
    disp( refract.runSummary( structRun ) );

%% One frame: grids are [2048 spokes x 1024 range bins], bearings relative to the bow
    frame = refract.loadRunFrame( structRun, idxFrame );
    fprintf( 'frame %d: %s / %s, %s UTC, range %d m, %d AIS targets\n', idxFrame, frame.file, frame.group, ...
             frame.radarData.timestampStr, frame.radarConfig.rangeMeters, frame.ais.count );

%% Plot
    figure( 'Position', [ 50 100 1700 550 ] );
    axPpi = subplot( 1, 3, 1 );
    refract.plotPpi( frame, axPpi );
    axBscope = subplot( 1, 3, 2 );
    refract.plotBscope( frame, axBscope );
    axTrack = subplot( 1, 3, 3 );
    plot( axTrack, structRun.track.longitude, structRun.track.latitude, '-', 'Color', [ 0.6 0.6 0.6 ] );
    hold( axTrack, 'on' );
    plot( axTrack, frame.platform.longitude, frame.platform.latitude, 'o', 'MarkerFaceColor', [ 1 0.6 0 ] );
    daspect( axTrack, [ 1 / cosd( mean( structRun.track.latitude, 'omitnan' ) ), 1, 1 ] );
    xlabel( axTrack, 'Longitude [deg]' );
    ylabel( axTrack, 'Latitude [deg]' );
    title( axTrack, 'Track' );
