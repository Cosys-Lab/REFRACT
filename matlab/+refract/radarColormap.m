function cmap = radarColormap( numColors )
% Green-on-black colormap used by both the MATLAB and Python viewers [numColors x 3]
    if( nargin < 1 )
        numColors = 256;
    end
    cmap = [ zeros( numColors, 1 ), linspace( 0, 1, numColors ).', zeros( numColors, 1 ) ];
end
