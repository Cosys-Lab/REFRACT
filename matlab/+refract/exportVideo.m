function exportVideo( pathIn, fileOut, structView )
% Render frames of a recording to an MPEG-4 video with the viewer layout
%   pathIn: recording folder, .h5 file, list of files, or a refract.openRun struct
%   fileOut: output video file (.mp4)
%   structView: options of refract.viewRun plus
%     .idxFrames: frames to render, 1-based (default: all)
%     .framesPerSecond: video frame rate (10)
    if( nargin < 3 )
        structView = struct();
    end
    structView.doInteractive = 0;
    viewer = refract.viewRun( pathIn, structView );
    if( ~isfield( structView, 'idxFrames' ) )
        structView.idxFrames = 1 : viewer.structRun.numFrames;
    end
    if( ~isfield( structView, 'framesPerSecond' ) )
        structView.framesPerSecond = 10;
    end

    writerVideo = VideoWriter( fileOut, 'MPEG-4' );
    writerVideo.FrameRate = structView.framesPerSecond;
    open( writerVideo );
    for cntFrame = 1 : numel( structView.idxFrames )
        viewer.showFrame( structView.idxFrames( cntFrame ) );
        drawnow;
        writeVideo( writerVideo, getframe( viewer.fig ) );
        if( mod( cntFrame, 50 ) == 1 )
            fprintf( 'frame %d/%d\n', cntFrame, numel( structView.idxFrames ) );
        end
    end
    close( writerVideo );
    close( viewer.fig );
    fprintf( 'Saved %s (%d frames)\n', fileOut, numel( structView.idxFrames ) );
end
