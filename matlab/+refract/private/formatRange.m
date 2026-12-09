function textRange = formatRange( meters )
% Range as text in m or km
    if( meters >= 1000 )
        textRange = sprintf( '%.1f km', meters / 1000 );
    else
        textRange = sprintf( '%.0f m', meters );
    end
end
