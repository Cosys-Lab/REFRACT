function ax = plotBscope( frame, ax, structPpi )
% Plot the polar grid as range versus bearing (B-scope)
%   frame: one frame (refract.loadFrame, refract.loadRunFrame)
%   ax: axes to draw in (default: new figure)
%   structPpi: options, see refract.scanConvert
    if( nargin < 2 || isempty( ax ) )
        figure( 'Position', [ 100 100 900 400 ] );
        ax = axes();
    end
    if( nargin < 3 )
        structPpi = struct();
    end
    structPpi = defaultPpiOptions( structPpi );
    radarData = frame.radarData;
    gridShown = refract.rotateGrid( selectGrid( frame, structPpi ), radarData.bearingDeg, refract.frameRotation( frame, structPpi ) );
    imagesc( ax, [ 0 360 ], radarData.rangeMeters( [ 1 end ] ), gridShown.' );
    set( ax, 'YDir', 'normal', 'XTick', 0 : 45 : 315 );
    colormap( ax, refract.radarColormap() );
    clim( ax, [ 0 255 ] );
    if( structPpi.doNorthUp == 1 )
        set( ax, 'XTickLabel', { 'N', 'NE', 'E', 'SE', 'S', 'SW', 'W', 'NW' } );
        xlabel( ax, 'Bearing' );
    else
        xlabel( ax, 'Angle from bow [deg]' );
    end
    ylabel( ax, 'Range [m]' );
end
