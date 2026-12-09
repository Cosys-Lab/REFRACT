function tests = testRefract
% Tests on the sample data in ../../sample_data. Run from the matlab folder:
%   addpath( pwd ); results = runtests( 'tests' )
    tests = functiontests( localfunctions );
end

function setupOnce( testCase )
    folderRoot = fullfile( fileparts( mfilename( 'fullpath' ) ), '..', '..', 'sample_data' );
    testCase.TestData.folderRun = fullfile( folderRoot, 'run_20260627' );
    testCase.TestData.fileLegacy = fullfile( folderRoot, 'legacy_20260502', 'radar_log_20260502_080121.h5' );
    testCase.TestData.fileReference = fullfile( folderRoot, 'reference', 'ppi_reference.h5' );
    addpath( fullfile( fileparts( mfilename( 'fullpath' ) ), '..' ) );
    testCase.TestData.structRun = refract.openRun( testCase.TestData.folderRun );
end

function testListFiles( testCase )
    fileList = refract.listFiles( testCase.TestData.folderRun );
    [ ~, namesFile ] = fileparts( fileList );
    verifyEqual( testCase, namesFile, [ "radar_log_20260627_080938"; "radar_log_20260627_081112" ] );
end

function testLegacyFramesSortedNumerically( testCase )
    data = refract.loadFile( testCase.TestData.fileLegacy );
    verifyEqual( testCase, [ data.frames.group ], [ "frame_1", "frame_2", "frame_10" ] );
    verifyTrue( testCase, all( diff( data.timestamps ) > 0 ) );
end

function testFrameContent( testCase )
    frame = refract.loadRunFrame( testCase.TestData.structRun, 1 );
    radarData = frame.radarData;
    verifySize( testCase, radarData.polarGrid, [ 2048 1024 ] );
    verifyClass( testCase, radarData.polarGridRaw, 'uint8' );
    verifySize( testCase, radarData.bearingDeg, [ 2048 1 ] );
    verifyTrue( testCase, all( diff( radarData.bearingDeg ) > 0 ) );
    verifyEqual( testCase, radarData.rangeMeters( end ), frame.radarConfig.rangeMeters );
    verifyEqual( testCase, year( radarData.timeUtc ), 2026 );
    verifyTrue( testCase, all( ismember( unique( radarData.polarGridRaw ), 0 : 17 : 255 ) ) );
    verifyTrue( testCase, isfinite( frame.platform.latitude ) );
    verifyEqual( testCase, numel( frame.ais.mmsi ), frame.ais.count );
    verifyEqual( testCase, numel( frame.ais.shipName ), frame.ais.count );
end

function testRunIndex( testCase )
    structRun = testCase.TestData.structRun;
    verifyEqual( testCase, structRun.numFrames, 16 );
    verifyTrue( testCase, all( diff( structRun.track.timestamp ) > 0 ) );
    verifyTrue( testCase, all( isfinite( structRun.track.latitude ) ) );
    frame = refract.loadRunFrame( structRun, 16 );
    verifyEqual( testCase, frame.group, "frame_00007" );
end

function testTrackMatchesPython( testCase )
    fileReference = testCase.TestData.fileReference;
    track = testCase.TestData.structRun.track;
    verifyEqual( testCase, track.timestamp, h5read( fileReference, '/track/timestamp' ) );
    verifyEqual( testCase, track.latitude, h5read( fileReference, '/track/latitude' ), 'AbsTol', 1e-12 );
    verifyEqual( testCase, track.headingTrue, h5read( fileReference, '/track/heading_true' ), 'AbsTol', 1e-12 );
end

function testScanConvertMatchesPython( testCase )
    fileReference = testCase.TestData.fileReference;
    idxFrame = double( h5readatt( fileReference, '/', 'run_index' ) ) + 1;   % Python index is 0-based
    frame = refract.loadRunFrame( testCase.TestData.structRun, idxFrame );
    structPpi.sizeImage = double( h5readatt( fileReference, '/', 'size' ) );
    structPpi.headingOffset = double( h5readatt( fileReference, '/', 'heading_offset' ) );
    namesReference = { 'north_up_raw', 'head_up_raw', 'north_up_display' };
    for cntReference = 1 : numel( namesReference )
        pathReference = [ '/' namesReference{ cntReference } ];
        structPpi.doNorthUp = double( h5readatt( fileReference, pathReference, 'north_up' ) );
        structPpi.doRaw = double( h5readatt( fileReference, pathReference, 'use_raw' ) );
        imageReference = double( h5read( fileReference, pathReference ) ).';
        [ imagePpi, maxRange ] = refract.scanConvert( frame, structPpi );
        verifyEqual( testCase, maxRange, double( h5readatt( fileReference, pathReference, 'max_range' ) ) );
        verifyEqual( testCase, imagePpi, imageReference, 'AbsTol', 1e-3 );
    end
end

function testRotationIsSpokeShift( testCase )
    frame = refract.loadRunFrame( testCase.TestData.structRun, 1 );
    radarData = frame.radarData;
    imageA = refract.scanConvertGrid( radarData.polarGridRaw, radarData.bearingDeg, radarData.rangeMeters, 128, 360 );
    imageB = refract.scanConvertGrid( radarData.polarGridRaw, radarData.bearingDeg, radarData.rangeMeters, 128, 0 );
    imageC = refract.scanConvertGrid( radarData.polarGridRaw, radarData.bearingDeg, radarData.rangeMeters, 128, 90 );
    verifyEqual( testCase, imageA, imageB );
    verifyEqual( testCase, imageC, rot90( imageB, -1 ), 'AbsTol', 1e-3 );
end

function testViewerStepsThroughRun( testCase )
    structView.sizeImage = 128;
    structView.doInteractive = 0;
    viewer = refract.viewRun( testCase.TestData.structRun, structView );
    cleanupFigure = onCleanup( @() close( viewer.fig ) );
    for cntFrame = 1 : testCase.TestData.structRun.numFrames
        viewer.showFrame( cntFrame );
    end
    verifyEqual( testCase, viewer.getIndex(), 16 );
end
