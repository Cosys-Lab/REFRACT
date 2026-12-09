function data = loadFile( fileName, idxFrames )
% Load all frames (or a subset) of one radar log file
%   fileName: path of the .h5 file
%   idxFrames: frame indices to load, 1-based (default: all)
%   data.file: file name without folder
%   data.numFrames: number of frames loaded
%   data.timestamps: Unix time of each frame [ms] [numFrames x 1 int64]
%   data.frames: struct array with radarData, platform, radarConfig, ais
    fid = H5F.open( char( fileName ), 'H5F_ACC_RDONLY', 'H5P_DEFAULT' );
    cleanupFile = onCleanup( @() H5F.close( fid ) );
    groupNames = frameGroups( fid );
    if( nargin < 2 || isempty( idxFrames ) )
        idxFrames = 1 : numel( groupNames );
    end
    numFrames = numel( idxFrames );
    for cntFrame = numFrames : -1 : 1
        frames( cntFrame ) = readFrameGroup( fid, char( fileName ), groupNames{ idxFrames( cntFrame ) } );
    end
    [ ~, nameOnly, extOnly ] = fileparts( char( fileName ) );
    data.file = string( [ nameOnly extOnly ] );
    data.numFrames = numFrames;
    data.timestamps = zeros( numFrames, 1, 'int64' );
    for cntFrame = 1 : numFrames
        data.timestamps( cntFrame ) = frames( cntFrame ).radarData.timestamp;
    end
    data.frames = frames;
end
