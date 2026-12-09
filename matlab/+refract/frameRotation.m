function rotation = frameRotation( frame, structPpi )
% Angle to add to the stored (bow-relative) bearings for display [deg]
%   North-up uses headingTrue + headingOffset; when the heading is missing,
%   the course over ground is used instead. Head-up returns 0.
%   The heading sensor of the data set has a bias of several degrees that
%   differs between days (see docs/data_format.md); headingOffset corrects it.
%   frame: one frame (refract.loadFrame, refract.loadRunFrame)
%   structPpi: options, fields doNorthUp and headingOffset (see refract.scanConvert)
    if( nargin < 2 )
        structPpi = struct();
    end
    structPpi = defaultPpiOptions( structPpi );
    rotation = 0;
    if( structPpi.doNorthUp ~= 1 )
        return;
    end
    heading = frame.platform.headingTrue;
    if( ~isfinite( heading ) )
        heading = frame.platform.cog;
    end
    if( isfinite( heading ) )
        rotation = heading + structPpi.headingOffset;
    end
end
