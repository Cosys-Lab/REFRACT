function [ imagePpi, maxRange ] = scanConvert( frame, structPpi )
% Scan-convert one frame to a Cartesian PPI image (North-up by default)
%   frame: one frame (refract.loadFrame, refract.loadRunFrame)
%   structPpi: options (all optional)
%     .sizeImage: image size [pixels] (768)
%     .doRaw: 1 = polarGridRaw (linear), 0 = polarGrid (display-mapped) (1)
%     .doNorthUp: 1 = rotate with the heading, 0 = bow-relative (1)
%     .headingOffset: added to headingTrue [deg] (0)
%   imagePpi: Cartesian image [sizeImage x sizeImage], row 1 = top
%   maxRange: largest range [m]
    if( nargin < 2 )
        structPpi = struct();
    end
    structPpi = defaultPpiOptions( structPpi );
    rotation = refract.frameRotation( frame, structPpi );
    [ imagePpi, maxRange ] = refract.scanConvertGrid( selectGrid( frame, structPpi ), frame.radarData.bearingDeg, ...
                                                      frame.radarData.rangeMeters, structPpi.sizeImage, rotation );
end
