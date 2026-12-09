function frame = loadFrame( fileName, groupName )
% Load one frame (one antenna rotation) from a radar log file
%   fileName: path of the .h5 file
%   groupName: frame group, e.g. 'frame_00020'
%   frame: struct with radarData, platform, radarConfig and ais
    fid = H5F.open( char( fileName ), 'H5F_ACC_RDONLY', 'H5P_DEFAULT' );
    cleanupFile = onCleanup( @() H5F.close( fid ) );
    frame = readFrameGroup( fid, char( fileName ), char( groupName ) );
end
