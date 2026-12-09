function gridOut = rotateGrid( gridIn, bearingDeg, rotation )
% Rotate a polar grid by rotation degrees as a circular shift of the spokes
%   gridIn: polar grid [numSpokes x numBins], rows in ascending bearing
%   bearingDeg: spoke bearings [numSpokes x 1], uniformly spaced
%   rotation: angle added to the bearings [deg]
%   gridOut: shifted grid; the bearing vector itself is unchanged
    if( rotation == 0 )
        gridOut = gridIn;
        return;
    end
    spacing = 360 / numel( bearingDeg );
    shift = floor( rotation / spacing + 0.5 );
    gridOut = circshift( gridIn, shift, 1 );
end
