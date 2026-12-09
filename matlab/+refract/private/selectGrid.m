function gridOut = selectGrid( frame, structPpi )
% polarGridRaw (linear, nibble x 17) or polarGrid (display-mapped)
    if( structPpi.doRaw == 1 )
        gridOut = frame.radarData.polarGridRaw;
    else
        gridOut = frame.radarData.polarGrid;
    end
end
