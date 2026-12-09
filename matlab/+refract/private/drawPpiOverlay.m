function handlesOverlay = drawPpiOverlay( ax, maxRange, doNorthUp )
% Range rings, bearing lines and direction labels; returns the graphics handles
    handlesOverlay = gobjects( 0 );
    thetaCirc = linspace( 0, 2 * pi, 361 );

    % Ring spacing: 1, 2 or 5 times a power of ten, about four rings
    rawStep = maxRange / 4;
    magnitude = 10 ^ floor( log10( rawStep ) );
    candidates = magnitude * [ 1, 2, 5, 10 ];
    [ ~, idxBest ] = min( abs( candidates - rawStep ) );
    stepRing = candidates( idxBest );

    for radiusRing = stepRing : stepRing : maxRange + 1e-6
        handlesOverlay( end + 1 ) = plot( ax, radiusRing * sin( thetaCirc ), radiusRing * cos( thetaCirc ), '-', ...
                                          'Color', [ 0.35 0.35 0.35 ], 'LineWidth', 0.5 ); %#ok<AGROW>
        handlesOverlay( end + 1 ) = text( ax, radiusRing * sind( 322 ), radiusRing * cosd( 322 ), formatRange( radiusRing ), ...
                                          'Color', [ 0.6 0.6 0.6 ], 'FontSize', 7, 'HorizontalAlignment', 'right' ); %#ok<AGROW>
    end
    for bearingLine = 0 : 30 : 330
        handlesOverlay( end + 1 ) = plot( ax, [ 0, maxRange * sind( bearingLine ) ], [ 0, maxRange * cosd( bearingLine ) ], '-', ...
                                          'Color', [ 0.2 0.2 0.2 ], 'LineWidth', 0.5 ); %#ok<AGROW>
    end
    if( doNorthUp == 1 )
        labelsDirection = { 'N', 'NE', 'E', 'SE', 'S', 'SW', 'W', 'NW' };
    else
        labelsDirection = { 'BOW', '45', '90', '135', '180', '225', '270', '315' };
    end
    for cntLabel = 1 : numel( labelsDirection )
        angleLabel = ( cntLabel - 1 ) * 45;
        handlesOverlay( end + 1 ) = text( ax, 1.07 * maxRange * sind( angleLabel ), 1.07 * maxRange * cosd( angleLabel ), ...
                                          labelsDirection{ cntLabel }, 'Color', [ 0.7 0.7 0.7 ], 'FontSize', 8, 'FontWeight', 'bold', ...
                                          'HorizontalAlignment', 'center', 'VerticalAlignment', 'middle' ); %#ok<AGROW>
    end
    limitAxis = 1.12 * maxRange;
    xlim( ax, [ -limitAxis, limitAxis ] );
    ylim( ax, [ -limitAxis, limitAxis ] );
end
