function groupNames = frameGroups( fid )
% Frame group names of an open HDF5 file, sorted by frame number
%   Early files name the groups frame_1, frame_2, ..., frame_10 (no zero
%   padding), so a plain string sort would put frame_10 before frame_2.
    [ ~, ~, groupNames ] = H5L.iterate( fid, 'H5_INDEX_NAME', 'H5_ITER_INC', 0, @collectName, {} );
    groupNames = groupNames( startsWith( groupNames, 'frame_' ) );
    frameNumbers = cellfun( @( name ) sscanf( name, 'frame_%d' ), groupNames );
    [ ~, idxSort ] = sort( frameNumbers );
    groupNames = groupNames( idxSort );
end

function [ status, namesOut ] = collectName( ~, name, namesIn )
    namesOut = [ namesIn, { name } ];
    status = 0;
end
