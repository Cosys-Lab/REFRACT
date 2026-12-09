function structRun = openRun( pathIn, doRecursive )
% Index all frames of a recording for random access
%   Reads only the scalar navigation fields, so it is fast even for long
%   recordings. Load a frame with refract.loadRunFrame( structRun, idxFrame ).
%   pathIn: recording folder, single .h5 file, or list of files
%   doRecursive: 1 = include subfolders (default 0)
%   structRun.files: file paths [numFiles x 1 string]
%   structRun.numFrames: number of frames
%   structRun.fileIndex: file of each frame [numFrames x 1]
%   structRun.groups: frame group of each frame [numFrames x 1 string]
%   structRun.track: per-frame vectors timestamp [ms], latitude, longitude,
%       headingTrue, cog [deg], speedKnots, rangeSetting [m], aisCount
    if( nargin < 2 )
        doRecursive = 0;
    end
    structRun.files = refract.listFiles( pathIn, doRecursive );
    if( isempty( structRun.files ) )
        error( 'refract:noFiles', 'No radar_log_*.h5 files in %s', char( pathIn ) );
    end

    namesTrack = { 'timestamp', 'latitude', 'longitude', 'headingTrue', 'cog', 'speedKnots', 'rangeSetting', 'aisCount' };
    pathsTrack = { 'radar_data/timestamp', 'platform/latitude', 'platform/longitude', 'platform/heading_true', ...
                   'platform/cog', 'platform/speed_knots', 'radar_config/range_meters', 'ais_targets/count' };

    % Read the scalar fields file by file
    allFileIndex = cell( numel( structRun.files ), 1 );
    allGroups = cell( numel( structRun.files ), 1 );
    allValues = cell( numel( structRun.files ), 1 );
    for cntFile = 1 : numel( structRun.files )
        try
            fid = H5F.open( char( structRun.files( cntFile ) ), 'H5F_ACC_RDONLY', 'H5P_DEFAULT' );
        catch
            warning( 'refract:unreadable', 'Skipping unreadable file %s', structRun.files( cntFile ) );
            continue;
        end
        groupNames = frameGroups( fid );
        values = nan( numel( groupNames ), numel( namesTrack ) );
        for cntGroup = 1 : numel( groupNames )
            for cntField = 1 : numel( namesTrack )
                pathField = [ '/' groupNames{ cntGroup } '/' pathsTrack{ cntField } ];
                if( H5L.exists( fid, [ '/' groupNames{ cntGroup } '/' fileparts( pathsTrack{ cntField } ) ], 'H5P_DEFAULT' ) && ...
                    H5L.exists( fid, pathField, 'H5P_DEFAULT' ) )
                    values( cntGroup, cntField ) = double( readDataset( fid, pathField ) );
                end
            end
        end
        H5F.close( fid );
        allFileIndex{ cntFile } = repmat( cntFile, numel( groupNames ), 1 );
        allGroups{ cntFile } = string( groupNames( : ) );
        allValues{ cntFile } = values;
    end
    structRun.fileIndex = vertcat( allFileIndex{ : } );
    structRun.groups = vertcat( allGroups{ : } );
    structRun.numFrames = numel( structRun.groups );
    values = vertcat( allValues{ : } );
    for cntField = 1 : numel( namesTrack )
        structRun.track.( namesTrack{ cntField } ) = values( :, cntField );
    end

    % Timestamps are exact integers in ms; re-read them as int64 is not needed (< 2^53)
    structRun.track.timestamp = int64( structRun.track.timestamp );
    isMissing = structRun.track.latitude == 0 & structRun.track.longitude == 0;
    structRun.track.latitude( isMissing ) = NaN;
    structRun.track.longitude( isMissing ) = NaN;
end
