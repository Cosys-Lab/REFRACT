function [ xAis, yAis ] = aisXy( frame, rotation, structPpi )
% AIS target positions on the PPI [m], in the same orientation as the image
%   AIS bearings are true bearings; on a head-up display they are turned by
%   rotation - heading.
    xAis = zeros( 0, 1 );
    yAis = zeros( 0, 1 );
    if( frame.ais.count == 0 )
        return;
    end
    structNorth = structPpi;
    structNorth.doNorthUp = 1;
    heading = refract.frameRotation( frame, structNorth );
    rangeAis = frame.ais.rangeNm * 1852;
    angleAis = frame.ais.bearing + rotation - heading;
    xAis = rangeAis .* sind( angleAis );
    yAis = rangeAis .* cosd( angleAis );
end
