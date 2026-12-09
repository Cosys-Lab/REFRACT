function doExist = linkExists( fid, pathLink )
% True when the group or dataset pathLink exists in the open HDF5 file
    doExist = true;
    partsPath = strsplit( strip( pathLink, 'left', '/' ), '/' );
    pathCurrent = '';
    for cntPart = 1 : numel( partsPath )
        pathCurrent = [ pathCurrent '/' partsPath{ cntPart } ]; %#ok<AGROW>
        if( ~H5L.exists( fid, pathCurrent, 'H5P_DEFAULT' ) )
            doExist = false;
            return;
        end
    end
end
