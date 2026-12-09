function frame = readFrameGroup( fid, fileName, groupName )
% Read one frame group (one antenna rotation) from an open HDF5 file
%   The field names are the camelCase versions of the HDF5 names, e.g.
%   radar_data/polar_grid_raw -> frame.radarData.polarGridRaw
    [ ~, nameOnly, extOnly ] = fileparts( fileName );
    frame.file = string( [ nameOnly extOnly ] );
    frame.group = string( groupName );
    basePath = [ '/' groupName '/' ];

    % Radar data, grids as [numSpokes x numBins]
    radarData.polarGrid = readDataset( fid, [ basePath 'radar_data/polar_grid' ] ).';
    radarData.polarGridRaw = readDataset( fid, [ basePath 'radar_data/polar_grid_raw' ] ).';
    radarData.bearingDeg = double( readDataset( fid, [ basePath 'radar_data/bearing_deg' ] ) );
    radarData.rangeMeters = double( readDataset( fid, [ basePath 'radar_data/range_meters' ] ) );
    radarData.timestamp = readDataset( fid, [ basePath 'radar_data/timestamp' ] );
    radarData.timestampStr = readDataset( fid, [ basePath 'radar_data/timestamp_str' ] );
    radarData.timeUtc = datetime( double( radarData.timestamp ) / 1000, 'ConvertFrom', 'posixtime', 'TimeZone', 'UTC' );
    frame.radarData = radarData;

    % Platform; the logger writes 0 for a missing GPS fix
    namesPlatform = { 'latitude', 'longitude', 'heading_true', 'cog', 'speed_knots', 'speed_ms', 'speed_kmh' };
    for cntField = 1 : numel( namesPlatform )
        platform.( snakeToCamel( namesPlatform{ cntField } ) ) = double( readDataset( fid, [ basePath 'platform/' namesPlatform{ cntField } ] ) );
    end
    if( platform.latitude == 0 && platform.longitude == 0 )
        platform.latitude = NaN;
        platform.longitude = NaN;
    end
    frame.platform = platform;

    % Radar configuration
    namesConfig = { 'radar_id', 'radar_name', 'radar_type', 'radar_serial', 'radar_ip', 'spokes', ...
                    'spoke_len_max', 'range_meters', 'pixels_per_meter', 'gain', 'sea_clutter', ...
                    'rain_clutter', 'rotation_period_ms', 'doppler_mode', 'doppler_threshold', 'doppler_count' };
    for cntField = 1 : numel( namesConfig )
        pathField = [ basePath 'radar_config/' namesConfig{ cntField } ];
        if( linkExists( fid, pathField ) )
            value = readDataset( fid, pathField );
            if( isnumeric( value ) )
                value = double( value );
            end
            radarConfig.( snakeToCamel( namesConfig{ cntField } ) ) = value;
        end
    end
    frame.radarConfig = radarConfig;

    % AIS targets, one row per target
    namesAis = { 'mmsi', 'class', 'nav_status', 'sog', 'cog', 'hdg', 'lat', 'lon', 'rot', 'ship_type', ...
                 'imo', 'range_nm', 'bearing', 'cpa_valid', 'tcpa', 'cpa', 'alarm_state' };
    ais.count = 0;
    for cntField = 1 : numel( namesAis )
        ais.( snakeToCamel( namesAis{ cntField } ) ) = zeros( 0, 1 );
    end
    ais.callsign = strings( 0, 1 );
    ais.shipName = strings( 0, 1 );
    if( linkExists( fid, [ basePath 'ais_targets/count' ] ) )
        ais.count = double( readDataset( fid, [ basePath 'ais_targets/count' ] ) );
    end
    if( ais.count > 0 )
        for cntField = 1 : numel( namesAis )
            pathField = [ basePath 'ais_targets/' namesAis{ cntField } ];
            if( linkExists( fid, pathField ) )
                ais.( snakeToCamel( namesAis{ cntField } ) ) = double( readDataset( fid, pathField ) );
            end
        end
        ais.callsign = readDataset( fid, [ basePath 'ais_targets/callsign' ] );
        ais.shipName = readDataset( fid, [ basePath 'ais_targets/ship_name' ] );
    end
    frame.ais = ais;
end
