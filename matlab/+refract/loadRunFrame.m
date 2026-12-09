function frame = loadRunFrame( structRun, idxFrame )
% Load frame idxFrame (1-based, over the whole recording) of an opened run
%   structRun: output of refract.openRun
%   frame: struct with radarData, platform, radarConfig, ais, plus .index
    frame = refract.loadFrame( structRun.files( structRun.fileIndex( idxFrame ) ), structRun.groups( idxFrame ) );
    frame.index = idxFrame;
end
