#!/bin/bash
# Builds dist/Cutroom-Setup-<version>.zip on Linux from app/ and public downloads.
set -euo pipefail
R=$(cd "$(dirname "$0")" && pwd); V=$(tr -d '\r\n' < "$R/../app/version.txt"); P=$R/.cache; O=$R/dist/Cutroom-Setup
mkdir -p "$P"; rm -rf "$R/dist"; mkdir -p "$O/files/client-fonts"
get(){ [ -f "$P/$2" ] || curl -fsSL "$1" -o "$P/$2"; echo "$3  $P/$2" | sha256sum -c --quiet; }
get https://api.nuget.org/v3-flatcontainer/python/3.12.10/python.3.12.10.nupkg python.nupkg 0eb85c2dfccccf1b17352de4c397f69194035b7d37149eacc16f1147d93de3b8
get https://registry.npmjs.org/@expo-google-fonts/montserrat/-/montserrat-0.4.2.tgz montserrat.tgz 27dfd624c74ba3240597a643d580ea8fe043eda17aceeee50364e08d542cd78e
get https://registry.npmjs.org/@expo-google-fonts/bebas-neue/-/bebas-neue-0.4.1.tgz bebas-neue.tgz a4f04895fbabc48ba3a0cff976bb8b9ba2078cf48dd0b63a73fc538e7e6326a0
get https://registry.npmjs.org/@expo-google-fonts/playfair-display/-/playfair-display-0.4.2.tgz playfair-display.tgz 32881439ce695ae85d7d949d4645825a5cb6bac0d464d0ffa09126c922e44e52
get https://registry.npmjs.org/@expo-google-fonts/jomhuria/-/jomhuria-0.4.1.tgz jomhuria.tgz 48e13441285174c5fcdb012fd6fe94552ce52ded7bca291b5b885b3ab5208772
get https://registry.npmjs.org/@expo-google-fonts/ibm-plex-sans-arabic/-/ibm-plex-sans-arabic-0.4.2.tgz ibm-plex-sans-arabic.tgz 5ed540bd741bef113de95201a3ecdccdd2cf8d128dff2d0a7fb4864366b5e65f
cp "$R/Install Cutroom.cmd" "$O/"; cp -r "$R/extras" "$R/locks" "$R/setup.py" "$R/requirements.txt" "$R/../app" "$O/files/"
find "$O" -name __pycache__ -prune -exec rm -rf {} +
unzip -q "$P/python.nupkg" 'tools/*' -d "$O/files"; mv "$O/files/tools" "$O/files/runtime"
( cd "$O/files/runtime"; rm -rf Lib/{test,idlelib,tkinter,turtledemo,lib2to3} include libs Tools tcl DLLs/{tcl86t,tk86t}.dll )
font(){ mkdir -p "$(dirname "$O/files/$3")"; tar xzOf "$P/$1.tgz" "package/$2" > "$O/files/$3"; }
for f in montserrat:Montserrat_400Regular montserrat:Montserrat_700Bold bebas-neue:BebasNeue_400Regular playfair-display:PlayfairDisplay_400Regular playfair-display:PlayfairDisplay_400Regular_Italic; do
  n=${f#*:}; font "${f%:*}" "${n#*_}/$n.ttf" "extras/fonts/${f%:*}/$n.ttf"
done
font jomhuria 400Regular/Jomhuria_400Regular.ttf client-fonts/Jomhuria-Regular.ttf
font ibm-plex-sans-arabic 700Bold/IBMPlexSansArabic_700Bold.ttf client-fonts/IBMPlexSansArabic-Bold.ttf
find "$O" -name '*.cmd' -exec sed -i 's/\r*$/\r/' {} +
cd "$R/dist"; zip -qr -9 "Cutroom-Setup-$V.zip" Cutroom-Setup; ls -l *.zip
