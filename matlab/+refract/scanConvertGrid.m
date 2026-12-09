function [ imagePpi, maxRange ] = scanConvertGrid( gridIn, bearingDeg, rangeMeters, sizeImage, rotation )
% Bilinear polar-to-Cartesian conversion of a polar grid
%   Interpolation is bilinear in (bearing, range) and periodic in bearing;
%   pixels beyond the last range bin are 0. Row 1 of the image is the top
%   edge, column 1 the left edge; pixel centres are linspace( -R, R, sizeImage ).
%   gridIn: polar grid [numSpokes x numBins]
%   bearingDeg: spoke bearings [numSpokes x 1] [deg]
%   rangeMeters: range of each bin [numBins x 1] [m]
%   sizeImage: output size [pixels] (default 768)
%   rotation: angle added to the bearings [deg] (default 0)
%   imagePpi: Cartesian image [sizeImage x sizeImage]
%   maxRange: largest range R [m]
    if( nargin < 4 || isempty( sizeImage ) )
        sizeImage = 768;
    end
    if( nargin < 5 )
        rotation = 0;
    end
    bearingVec = double( bearingDeg( : ) );
    rangeVec = double( rangeMeters( : ) );
    gridIn = refract.rotateGrid( gridIn, bearingVec, rotation );

    % Sort spokes and drop duplicate bearings, then pad one spoke on each side
    % so the interpolation wraps through North
    [ bearingUnique, idxBearing ] = unique( bearingVec, 'first' );
    gridUnique = double( gridIn( idxBearing, : ) );
    bearingPad = [ bearingUnique( end ) - 360; bearingUnique; bearingUnique( 1 ) + 360 ];
    gridPad = [ gridUnique( end, : ); gridUnique; gridUnique( 1, : ) ];
    [ rangeUnique, idxRange ] = unique( rangeVec, 'first' );
    gridPad = gridPad( :, idxRange );
    maxRange = rangeUnique( end );

    cartVec = linspace( -maxRange, maxRange, sizeImage );
    [ xMesh, yMesh ] = meshgrid( cartVec, fliplr( cartVec ) );
    rangeQuery = hypot( xMesh, yMesh );
    bearingQuery = mod( atan2d( xMesh, yMesh ), 360 );

    imagePpi = interp2( rangeUnique, bearingPad, gridPad, rangeQuery, bearingQuery, 'linear', 0 );
    imagePpi( rangeQuery > maxRange ) = 0;
end
