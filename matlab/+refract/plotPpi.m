function ax = plotPpi( frame, ax, structPpi )
% Plot one frame as a PPI display (North-up by default)
%   frame: one frame (refract.loadFrame, refract.loadRunFrame)
%   ax: axes to draw in (default: new figure)
%   structPpi: options, see refract.scanConvert; .doAis overlays AIS targets (1)
    if( nargin < 2 || isempty( ax ) )
        figure( 'Color', 'k', 'Position', [ 100 100 700 700 ] );
        ax = axes( 'Color', 'k' );
    end
    if( nargin < 3 )
        structPpi = struct();
    end
    structPpi = defaultPpiOptions( structPpi );
    rotation = refract.frameRotation( frame, structPpi );
    [ imagePpi, maxRange ] = refract.scanConvert( frame, structPpi );

    imagesc( ax, [ -maxRange, maxRange ], [ maxRange, -maxRange ], imagePpi );
    set( ax, 'YDir', 'normal', 'Color', 'k' );
    colormap( ax, refract.radarColormap() );
    clim( ax, [ 0 255 ] );
    hold( ax, 'on' );
    drawPpiOverlay( ax, maxRange, structPpi.doNorthUp );
    plot( ax, 0, 0, '+', 'Color', [ 1 1 0 ], 'MarkerSize', 12, 'LineWidth', 1.5 );
    if( structPpi.doAis == 1 )
        [ xAis, yAis ] = aisXy( frame, rotation, structPpi );
        isInside = hypot( xAis, yAis ) <= maxRange;
        plot( ax, xAis( isInside ), yAis( isInside ), 'o', 'Color', [ 0 1 1 ], 'MarkerSize', 7, 'LineWidth', 1.2 );
    end
    hold( ax, 'off' );
    axis( ax, 'equal', 'off' );
    if( structPpi.doNorthUp == 1 )
        textMode = 'North-up';
    else
        textMode = 'Head-up';
    end
    title( ax, sprintf( '%s  |  %s UTC  |  %s', formatRange( frame.radarConfig.rangeMeters ), ...
           frame.radarData.timestampStr, textMode ), 'Color', [ 0.8 0.8 0.8 ], 'FontWeight', 'normal' );
end
