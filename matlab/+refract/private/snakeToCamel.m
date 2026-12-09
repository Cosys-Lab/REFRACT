function nameCamel = snakeToCamel( nameSnake )
% Convert an HDF5 snake_case name to the camelCase field name, e.g. polar_grid_raw -> polarGridRaw
    partsName = strsplit( nameSnake, '_' );
    for cntPart = 2 : numel( partsName )
        partsName{ cntPart } = [ upper( partsName{ cntPart }( 1 ) ) partsName{ cntPart }( 2 : end ) ];
    end
    nameCamel = [ partsName{ : } ];
end
