function structPpi = defaultPpiOptions( structPpi )
% Default PPI options, shared by scanConvert, plotPpi, plotBscope, viewRun and exportVideo
%   sizeImage: Cartesian image size [pixels]
%   doRaw: 1 = polarGridRaw (linear), 0 = polarGrid (display-mapped)
%   doNorthUp: 1 = rotate with the heading (North-up), 0 = bow-relative (head-up)
%   headingOffset: added to headingTrue [deg]
%   doAis: overlay AIS targets
    if( nargin < 1 )
        structPpi = struct();
    end
    structDefault.sizeImage = 768;
    structDefault.doRaw = 1;
    structDefault.doNorthUp = 1;
    structDefault.headingOffset = 0;
    structDefault.doAis = 1;
    structPpi = fillDefaults( structPpi, structDefault );
end
