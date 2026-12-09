function data = readDataset( fid, pathDataset )
% Read one dataset from an open HDF5 file (low-level API, faster than h5read)
%   fid: file identifier from H5F.open
%   pathDataset: dataset path, e.g. '/frame_00002/platform/latitude'
%   data: numeric data as stored (MATLAB order), or string for text data
    idDataset = H5D.open( fid, pathDataset );
    cleanupDataset = onCleanup( @() H5D.close( idDataset ) );
    data = H5D.read( idDataset );
    if( ischar( data ) )
        % Fixed-length strings come back as [len x N] char arrays
        data = strtrim( string( cellstr( data.' ) ) );
    elseif( iscell( data ) )
        data = strtrim( string( data ) );
    end
end
