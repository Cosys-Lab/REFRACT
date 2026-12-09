function viewer = viewRun( pathIn, structView )
% Interactive viewer that scrubs through all frames of a recording
%   Panels: PPI (left), vessel track with AIS targets (top right), B-scope
%   (middle right), frame information (bottom right), slider and buttons.
%   Keys: left/right one frame, page up/down ten frames, home/end first/last
%   frame, space play/pause, r raw/display-mapped grid, n North-up/head-up.
%   pathIn: recording folder, .h5 file, list of files, or a refract.openRun struct
%   structView: options (all optional), the fields of refract.scanConvert plus
%     .idxStart: first frame shown, 1-based (1)
%     .framesPerSecond: playback rate (10)
%     .doInteractive: 0 hides the controls, used by refract.exportVideo (1)
%   viewer.fig: figure handle
%   viewer.showFrame( idxFrame ): draw frame idxFrame
%   viewer.getIndex(): current frame index
%   viewer.structRun: the opened recording
    if( nargin < 2 )
        structView = struct();
    end
    structView = defaultPpiOptions( structView );
    structDefault.idxStart = 1;
    structDefault.framesPerSecond = 10;
    structDefault.doInteractive = 1;
    structView = fillDefaults( structView, structDefault );

    if( isstruct( pathIn ) && isfield( pathIn, 'track' ) )
        structRun = pathIn;
    else
        structRun = refract.openRun( pathIn );
    end
    track = structRun.track;
    idxFrame = min( max( structView.idxStart, 1 ), structRun.numFrames );
    doPlaying = false;
    keyOverlay = [ NaN NaN ];
    handlesOverlay = gobjects( 0 );
    colorBackground = [ 0.05 0.05 0.05 ];
    colorText = [ 0.75 0.75 0.75 ];

    %% Figure and panels
        [ folderRun, ~ ] = fileparts( char( structRun.files( 1 ) ) );
        [ ~, nameRun ] = fileparts( folderRun );
        fig = figure( 'Name', [ 'REFRACT viewer - ' nameRun ], 'NumberTitle', 'off', 'Color', colorBackground, ...
                      'Position', [ 50 50 1500 820 ], 'KeyPressFcn', @onKey, 'CloseRequestFcn', @onClose );

        % PPI
        axPpi = axes( fig, 'Position', [ 0.01 0.13 0.46 0.83 ], 'Color', 'k' );
        hImagePpi = imagesc( axPpi, [ -1 1 ], [ 1 -1 ], zeros( 2 ) );
        set( axPpi, 'YDir', 'normal' );
        colormap( axPpi, refract.radarColormap() );
        clim( axPpi, [ 0 255 ] );
        hold( axPpi, 'on' );
        hAisPpi = plot( axPpi, NaN, NaN, 'o', 'Color', [ 0 1 1 ], 'MarkerSize', 7, 'LineWidth', 1.2 );
        hCogPpi = plot( axPpi, NaN, NaN, '-', 'Color', [ 0 1 1 ], 'LineWidth', 1.2 );
        hHeadingPpi = plot( axPpi, NaN, NaN, '-', 'Color', [ 1 1 0 ], 'LineWidth', 1.2 );
        plot( axPpi, 0, 0, '+', 'Color', [ 1 1 0 ], 'MarkerSize', 12, 'LineWidth', 1.5 );
        hold( axPpi, 'off' );
        axis( axPpi, 'equal', 'off' );
        hTitlePpi = title( axPpi, '', 'Color', colorText, 'FontWeight', 'normal', 'FontSize', 10 );

        % Track
        axMap = axes( fig, 'Position', [ 0.53 0.58 0.45 0.38 ], 'Color', [ 0.06 0.09 0.12 ], ...
                      'XColor', colorText, 'YColor', colorText, 'FontSize', 7 );
        hold( axMap, 'on' );
        plot( axMap, track.longitude, track.latitude, '-', 'Color', [ 0.35 0.35 0.35 ] );
        hTrail = plot( axMap, NaN, NaN, '-', 'Color', [ 0.2 0.6 1 ], 'LineWidth', 1.8 );
        hCover = plot( axMap, NaN, NaN, '-', 'Color', [ 0.15 0.65 0.4 ], 'LineWidth', 0.8 );
        hAisMap = plot( axMap, NaN, NaN, '^', 'Color', [ 1 0.6 0 ], 'MarkerFaceColor', [ 1 0.6 0 ], 'MarkerSize', 5 );
        hVessel = plot( axMap, NaN, NaN, 'o', 'Color', [ 1 1 0 ], 'MarkerFaceColor', [ 1 1 0 ], 'MarkerSize', 8 );
        hold( axMap, 'off' );
        xlabel( axMap, 'Longitude [deg]' );
        ylabel( axMap, 'Latitude [deg]' );
        if( any( isfinite( track.latitude ) ) )
            padMap = 0.01;
            latMean = mean( track.latitude, 'omitnan' );
            xlim( axMap, [ min( track.longitude ) - padMap, max( track.longitude ) + padMap ] );
            ylim( axMap, [ min( track.latitude ) - padMap, max( track.latitude ) + padMap ] );
            daspect( axMap, [ 1 / cosd( latMean ), 1, 1 ] );
        end
        box( axMap, 'on' );

        % B-scope
        axBscope = axes( fig, 'Position', [ 0.56 0.30 0.42 0.22 ], 'Color', 'k', ...
                         'XColor', colorText, 'YColor', colorText, 'FontSize', 7 );
        hImageBscope = imagesc( axBscope, [ 0 360 ], [ 0 1 ], zeros( 2 ) );
        set( axBscope, 'YDir', 'normal', 'XTick', 0 : 45 : 315 );
        colormap( axBscope, refract.radarColormap() );
        clim( axBscope, [ 0 255 ] );
        ylabel( axBscope, 'Range [m]' );

        % Information text
        axInfo = axes( fig, 'Position', [ 0.53 0.13 0.45 0.12 ], 'Visible', 'off' );
        hInfo = text( axInfo, 0, 1, '', 'VerticalAlignment', 'top', 'FontName', 'Consolas', ...
                      'FontSize', 9, 'Color', [ 0.6 1 0.6 ], 'Interpreter', 'none' );

    %% Controls
        if( structView.doInteractive == 1 )
            hSlider = uicontrol( fig, 'Style', 'slider', 'Units', 'normalized', 'Position', [ 0.08 0.06 0.84 0.025 ], ...
                                 'Min', 1, 'Max', max( structRun.numFrames, 2 ), 'Value', idxFrame, ...
                                 'SliderStep', [ 1, 10 ] / max( structRun.numFrames - 1, 1 ), 'Callback', @onSlider );
            labelsButton = { '|<', '<<', '<', 'Play', '>', '>>', '>|', 'Raw', 'N-up' };
            callbacksButton = { @( ~, ~ ) showFrame( 1 ), @( ~, ~ ) showFrame( idxFrame - 10 ), ...
                                @( ~, ~ ) showFrame( idxFrame - 1 ), @( ~, ~ ) togglePlay(), ...
                                @( ~, ~ ) showFrame( idxFrame + 1 ), @( ~, ~ ) showFrame( idxFrame + 10 ), ...
                                @( ~, ~ ) showFrame( structRun.numFrames ), @( ~, ~ ) toggleRaw(), @( ~, ~ ) toggleNorthUp() };
            hButtons = gobjects( numel( labelsButton ), 1 );
            for cntButton = 1 : numel( labelsButton )
                hButtons( cntButton ) = uicontrol( fig, 'Style', 'pushbutton', 'String', labelsButton{ cntButton }, ...
                                                   'Units', 'normalized', 'Position', [ 0.27 + ( cntButton - 1 ) * 0.052, 0.01, 0.048, 0.035 ], ...
                                                   'BackgroundColor', [ 0.19 0.19 0.19 ], 'ForegroundColor', colorText, ...
                                                   'KeyPressFcn', @onKey, 'Callback', callbacksButton{ cntButton } );
            end
            set( hSlider, 'KeyPressFcn', @onKey );
        end

    showFrame( idxFrame );
    viewer.fig = fig;
    viewer.showFrame = @showFrame;
    viewer.getIndex = @getIndex;
    viewer.structRun = structRun;

    % ------------------------------------------------------------------ %
    function showFrame( idxNew )
        idxFrame = min( max( round( idxNew ), 1 ), structRun.numFrames );
        frame = refract.loadRunFrame( structRun, idxFrame );
        radarData = frame.radarData;
        platform = frame.platform;

        % PPI: rotation is added to the stored bow-relative bearings, a true
        % bearing is shown at ( true + deltaShown )
        rotation = refract.frameRotation( frame, structView );
        structNorth = structView;
        structNorth.doNorthUp = 1;
        deltaShown = rotation - refract.frameRotation( frame, structNorth );
        gridShown = refract.rotateGrid( selectGrid( frame, structView ), radarData.bearingDeg, rotation );
        [ imagePpi, maxRange ] = refract.scanConvertGrid( gridShown, radarData.bearingDeg, radarData.rangeMeters, structView.sizeImage );
        set( hImagePpi, 'CData', imagePpi, 'XData', [ -maxRange, maxRange ], 'YData', [ maxRange, -maxRange ] );
        if( ~isequal( keyOverlay, [ maxRange, structView.doNorthUp ] ) )
            delete( handlesOverlay );
            hold( axPpi, 'on' );
            handlesOverlay = drawPpiOverlay( axPpi, maxRange, structView.doNorthUp );
            hold( axPpi, 'off' );
            uistack( handlesOverlay, 'bottom' );
            uistack( hImagePpi, 'bottom' );
            keyOverlay = [ maxRange, structView.doNorthUp ];
        end
        [ xAis, yAis ] = aisXy( frame, rotation, structView );
        isInside = hypot( xAis, yAis ) <= maxRange;
        set( hAisPpi, 'XData', xAis( isInside ), 'YData', yAis( isInside ) );
        setArrow( hCogPpi, platform.cog + deltaShown, 0.25 * maxRange, platform.speedKnots > 0.5 );
        setArrow( hHeadingPpi, platform.headingTrue + structView.headingOffset + deltaShown, 0.18 * maxRange, true );
        if( structView.doNorthUp == 1 )
            textMode = 'North-up';
            set( axBscope, 'XTickLabel', { 'N', 'NE', 'E', 'SE', 'S', 'SW', 'W', 'NW' } );
        else
            textMode = 'Head-up';
            set( axBscope, 'XTickLabel', string( 0 : 45 : 315 ) );
        end
        hTitlePpi.String = sprintf( '%s  |  %s UTC  |  %s', formatRange( maxRange ), radarData.timestampStr, textMode );

        % B-scope, same orientation as the PPI
        set( hImageBscope, 'CData', gridShown.', 'YData', radarData.rangeMeters( [ 1 end ] ) );
        ylim( axBscope, radarData.rangeMeters( [ 1 end ] ) );

        % Track
        set( hTrail, 'XData', track.longitude( 1 : idxFrame ), 'YData', track.latitude( 1 : idxFrame ) );
        set( hVessel, 'XData', platform.longitude, 'YData', platform.latitude );
        if( isfinite( platform.latitude ) )
            thetaCover = linspace( 0, 2 * pi, 121 );
            set( hCover, 'XData', platform.longitude + maxRange * sin( thetaCover ) / ( 111320 * cosd( platform.latitude ) ), ...
                         'YData', platform.latitude + maxRange * cos( thetaCover ) / 111320 );
        end
        if( frame.ais.count > 0 )
            set( hAisMap, 'XData', frame.ais.lon, 'YData', frame.ais.lat );
        else
            set( hAisMap, 'XData', NaN, 'YData', NaN );
        end

        % Information
        if( structView.doRaw == 1 )
            textGrid = 'raw (linear)';
        else
            textGrid = 'display-mapped';
        end
        namesShip = frame.ais.shipName( strlength( frame.ais.shipName ) > 0 );
        textAis = sprintf( 'AIS targets %d', frame.ais.count );
        if( ~isempty( namesShip ) )
            textAis = [ textAis ': ' char( strjoin( namesShip( 1 : min( 4, end ) ), ', ' ) ) ];
        end
        hInfo.String = { ...
            sprintf( 'Frame %d/%d   %s / %s', idxFrame, structRun.numFrames, frame.file, frame.group ), ...
            sprintf( 'Time  %s UTC   Range %d m   Grid %s', radarData.timestampStr, frame.radarConfig.rangeMeters, textGrid ), ...
            sprintf( 'Lat %.6f  Lon %.6f  SOG %.1f kn  COG %.1f  HDG %.1f deg', platform.latitude, platform.longitude, ...
                     platform.speedKnots, platform.cog, platform.headingTrue ), ...
            textAis };

        if( structView.doInteractive == 1 )
            hSlider.Value = idxFrame;
        end
        drawnow limitrate;
    end

    function idxCurrent = getIndex()
        idxCurrent = idxFrame;
    end

    function setArrow( hLine, angleDeg, lengthArrow, isVisible )
        if( isVisible && isfinite( angleDeg ) )
            set( hLine, 'XData', [ 0, lengthArrow * sind( angleDeg ) ], 'YData', [ 0, lengthArrow * cosd( angleDeg ) ] );
        else
            set( hLine, 'XData', NaN, 'YData', NaN );
        end
    end

    function onSlider( src, ~ )
        showFrame( src.Value );
    end

    function togglePlay()
        doPlaying = ~doPlaying;
        if( doPlaying )
            hButtons( 4 ).String = 'Pause';
        else
            hButtons( 4 ).String = 'Play';
        end
        % Playback loop; the Pause button and keys run while drawnow yields
        while( doPlaying && isvalid( fig ) )
            timeStart = tic;
            if( idxFrame >= structRun.numFrames )
                doPlaying = false;
                hButtons( 4 ).String = 'Play';
                break;
            end
            showFrame( idxFrame + 1 );
            drawnow;
            pause( max( 1 / structView.framesPerSecond - toc( timeStart ), 0.001 ) );
        end
    end

    function toggleRaw()
        structView.doRaw = 1 - structView.doRaw;
        if( structView.doRaw == 1 )
            hButtons( 8 ).String = 'Raw';
        else
            hButtons( 8 ).String = 'Disp';
        end
        showFrame( idxFrame );
    end

    function toggleNorthUp()
        structView.doNorthUp = 1 - structView.doNorthUp;
        if( structView.doNorthUp == 1 )
            hButtons( 9 ).String = 'N-up';
        else
            hButtons( 9 ).String = 'H-up';
        end
        showFrame( idxFrame );
    end

    function onKey( ~, event )
        switch( event.Key )
            case 'rightarrow'
                showFrame( idxFrame + 1 );
            case 'leftarrow'
                showFrame( idxFrame - 1 );
            case 'pageup'
                showFrame( idxFrame + 10 );
            case 'pagedown'
                showFrame( idxFrame - 10 );
            case 'home'
                showFrame( 1 );
            case 'end'
                showFrame( structRun.numFrames );
            case 'space'
                togglePlay();
            case 'r'
                toggleRaw();
            case 'n'
                toggleNorthUp();
        end
    end

    function onClose( ~, ~ )
        doPlaying = false;
        delete( fig );
    end
end
