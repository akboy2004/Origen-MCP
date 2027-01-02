#!/bin/sh
# Export the existing Origen vector mark for browsers, search and home screens.
# Run with Inkscape 1.4 and ImageMagick 7. The static site serves these files directly.
set -eu
cd "$(dirname "$0")/../docs"
export_icon() {
    inkscape assets/brand.svg --export-width="$1" --export-height="$1" --export-filename=- --export-type=png |
        magick png:- -strip -define png:exclude-chunks=date,time "$2"
}
export_icon 96 favicon-96x96.png
export_icon 192 assets/icon-192.png
export_icon 512 assets/icon-512.png
# iOS rounds the corners of an opaque touch icon.
magick assets/icon-512.png -background '#08090b' -alpha remove -alpha off -resize 180x180 -strip apple-touch-icon.png
magick assets/icon-512.png -define icon:auto-resize=48,32,16 favicon.ico
