function fileList = listFiles( pathIn, doRecursive )
% List the radar log files of a recording, sorted chronologically
%   pathIn: folder, single .h5 file, or string array / cellstr of files
%   doRecursive: 1 = include subfolders (default 0)
%   fileList: full paths [numFiles x 1 string]
    if( nargin < 2 )
        doRecursive = 0;
    end
    if( iscell( pathIn ) || ( isstring( pathIn ) && numel( pathIn ) > 1 ) )
        fileList = sort( string( pathIn( : ) ) );
        return;
    end
    pathIn = char( pathIn );
    if( isfile( pathIn ) )
        fileList = string( pathIn );
        return;
    end
    if( ~isfolder( pathIn ) )
        error( 'refract:notFound', 'Not found: %s', pathIn );
    end
    if( doRecursive == 1 )
        listing = dir( fullfile( pathIn, '**', 'radar_log_*.h5' ) );
    else
        listing = dir( fullfile( pathIn, 'radar_log_*.h5' ) );
    end
    [ ~, idxSort ] = sort( { listing.name } );
    listing = listing( idxSort );
    fileList = string( fullfile( { listing.folder }, { listing.name } ) ).';
end
