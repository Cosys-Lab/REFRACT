function structOut = fillDefaults( structIn, structDefault )
% Copy every field of structDefault that is missing in structIn
    structOut = structIn;
    if( isempty( structOut ) )
        structOut = struct();
    end
    namesField = fieldnames( structDefault );
    for cntField = 1 : numel( namesField )
        if( ~isfield( structOut, namesField{ cntField } ) )
            structOut.( namesField{ cntField } ) = structDefault.( namesField{ cntField } );
        end
    end
end
