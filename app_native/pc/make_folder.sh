#!/bin/bash
# MH4G-Relink for PC: the program's folder, beside a build of MH4G-Relink.exe and zigcc.exe, as a player unpacks it, and with PACK=1 the
# release's zip and its SHA-256. Run by scripts/build_pc.sh after the build (Git Bash on Windows), with:
#   B      the build folder (its bin/ has MH4G-Relink.exe and zigcc.exe; the folder goes to B/MH4G-Relink, the zip to B)
#   ROOT   this app tree; MH4N its runtime (mh4n); TC llvm-mingw's root; SDL3 SDL 3.4.18 for Windows, installed
#   PY     Python 3.10 or newer; ID / ID4G the separate MH4U / MH4G PC code library ids (mh4n tools/build_game.py --print-id --pc); PACK=1 the zip
# Nothing of the game goes in: each player builds the game's code library from their own copy.
set -e
: "${B:?}" "${ROOT:?}" "${MH4N:?}" "${TC:?}" "${SDL3:?}" "${PY:?}" "${ID:?}" "${ID4G:?}"
m() { cygpath -m "$1"; }
# the program's folder: what a player unpacks (the zip itself is made at the end)
D="$B/MH4G-Relink"
mkdir -p "$D"
cp "$B/bin/MH4G-Relink.exe" "$D/"
cp "$SDL3/bin/SDL3.dll" "$D/"
# (the app's own cheats, faster eating and drinking: the Android app's asset, stored only under cheats/mh4u)
mkdir -p "$D/cheats/mh4u"
cp "$ROOT/android/app/src/mh4u/assets/cheats/comer_rapido.txt" "$D/cheats/mh4u/"
printf '%s\n' "$ID" > "$D/code_library_id_mh4u.txt"
printf '%s\n' "$ID4G" > "$D/code_library_id_mh4g.txt"
# the builder's: zigcc.exe and its tools (app_native/pc/pc_builder.cpp unpacks them: mh4n's tools/ and config/),
# checked to make the id
cp "$B/bin/zigcc.exe" "$D/"
"$PY" "$ROOT/scripts/pack_builder_tools.py" --pc --profile mh4u "$(m "$MH4N")" "$(m "$D")/builder_tools_mh4u.zip" "$ID" || exit 1
"$PY" "$ROOT/scripts/pack_builder_tools.py" --pc --profile mh4g "$(m "$MH4N")" "$(m "$D")/builder_tools_mh4g.zip" "$ID4G" || exit 1
# the licenses (F1, Credits & Licenses, Licenses opens this folder): the Android app's, but its phone builder's and
# its phone GPU drivers' (libadrenotools), with what is the PC's own: the legal notice and the third-party notices with a
# paragraph on this version first, the PC builder's tools (app_native/pc/licenses/Builder-tools-PC.txt), llvm-mingw's
# runtime linked into MH4G-Relink.exe and zigcc.exe (its own license files), and Windows.txt: what each file of the folder is
A="$ROOT/android/app/src/main/assets/licenses"
L="$D/licenses"
mkdir -p "$L"
for f in "$A"/*.txt; do
  case "$(basename "$f")" in Builder-tools.txt|libadrenotools.txt|MH4U-LEGAL.txt|THIRD_PARTY_NOTICES.txt) ;; *) cp "$f" "$L/" ;; esac
done
{ echo "This notice also covers MH4G-Relink for Windows (MH4G-Relink.exe), built from the MH4U native project. The PC game code libraries are mh4u_code_native.dll for MH4U and mh4g_code_native.dll for MH4G, each built from the player's corresponding game. The original project's notice follows unchanged."
  echo; tr -d '\r' < "$A/MH4U-LEGAL.txt"; } > "$L/MH4U-LEGAL.txt"
{ echo "These notices also cover MH4G-Relink.exe for Windows: the parts below are in the launcher, or in SDL3.dll beside it, except the Android-only Java code, libraries, libadrenotools and phone builder launchers. MH4G-Relink.exe also contains llvm-mingw's runtime (LLVM.txt, MinGW-w64.txt). Discord Rich Presence uses the project's own code, no Discord library. Builder-tools.txt describes the PC builder downloads. The original notices follow unchanged."
  echo; tr -d '\r' < "$A/THIRD_PARTY_NOTICES.txt"; } > "$L/THIRD_PARTY_NOTICES.txt"
{ echo "MH4G-Relink keeps each game's PC builder downloads, tools, cache and temporary files in profiles/mh4u/builder or profiles/mh4g/builder. The tools and original license text below are unchanged."
  echo; tr -d '\r' < "$ROOT/app_native/pc/licenses/Builder-tools-PC.txt"; } > "$L/Builder-tools.txt"
MW="$TC/x86_64-w64-mingw32/share/mingw32"
[ -f "$TC/LICENSE.TXT" ] && [ -f "$MW/COPYING.MinGW-w64-runtime.txt" ] || { echo "licenses: llvm-mingw's license files are not in $TC"; exit 1; }
{ echo "MH4G-Relink.exe and zigcc.exe contain llvm-mingw's libc++, libc++abi, libunwind and compiler-rt, and SDL3.dll compiler-rt's builtins, linked statically, under the Apache License 2.0 with LLVM Exceptions (below)."
  echo; tr -d '\r' < "$TC/LICENSE.TXT"; } > "$L/LLVM.txt"
{ echo "MH4G-Relink.exe, zigcc.exe and SDL3.dll contain the mingw-w64 runtime, and winpthreads where a part uses it, linked statically, under their licenses (below)."
  echo; tr -d '\r' < "$MW/COPYING.MinGW-w64-runtime.txt"; echo; tr -d '\r' < "$MW/COPYING.winpthreads.txt"; } > "$L/MinGW-w64.txt"
# (what the folder holds and where each license is, in English and Spanish)
{ echo "MH4G-Relink for PC: what is in this folder, and where each license is."
  echo; echo "MH4G-Relink.exe: the program, under the project's license (MH4U-GPL-3.0.txt) with its additional terms (MH4U-ADDITIONAL-TERMS.txt). THIRD_PARTY_NOTICES.txt lists the third-party code in it, each with its license file here (SDL3.txt, DearImGui.txt, glslang.txt, plume.txt, volk.txt, VulkanMemoryAllocator.txt, Vulkan-Headers.txt, fmt.txt, xxHash.txt, CityHash.txt, inih.txt, LodePNG.txt, bc7enc.txt, FSR1.txt, BasisUniversal.txt, Zstandard.txt, ENet.txt, libsecp256k1.txt, HIDAPI.txt, Fonts.txt, SystemArchives.txt, MHGURecomp-MIT.txt), and llvm-mingw's runtime (LLVM.txt, MinGW-w64.txt)."
  echo; echo "SDL3.dll: SDL 3.4.18 (SDL3.txt)."
  echo; echo "zigcc.exe, builder_tools_mh4u.zip, builder_tools_mh4g.zip and code_library_id_mh4u.txt / code_library_id_mh4g.txt: the project's own files, under its license. The two builder ZIPs contain each game's own tools and checked library ID. cheats/mh4u/: optional MH4U-only cheats, off by default."
  echo; echo "No game files are included. Each player builds mh4u_code_native.dll for MH4U or mh4g_code_native.dll for MH4G from that game's own files. The builder downloads Python and Zig the first time (Builder-tools.txt), separately in each profile. The Vulkan loader and OpenGL driver are the graphics card's."
  echo; echo "Monster Hunter is a trademark of the Great C. This project is not affiliated with, endorsed by or sponsored by the Great C or the Great N (MH4U-LEGAL.txt)."
  echo; echo "----------------------------------------"
  echo; echo "MH4G-Relink para PC: qué hay en esta carpeta y dónde está cada licencia."
  echo; echo "MH4G-Relink.exe: el programa, con la licencia del proyecto (MH4U-GPL-3.0.txt) y sus términos adicionales (MH4U-ADDITIONAL-TERMS.txt). THIRD_PARTY_NOTICES.txt lista el código de terceros que lleva dentro, cada uno con su archivo de licencia aquí, y el runtime de llvm-mingw (LLVM.txt, MinGW-w64.txt)."
  echo; echo "SDL3.dll: SDL 3.4.18 (SDL3.txt)."
  echo; echo "zigcc.exe, builder_tools_mh4u.zip, builder_tools_mh4g.zip y code_library_id_mh4u.txt / code_library_id_mh4g.txt: archivos propios del proyecto, con su licencia y herramientas separadas para cada juego. cheats/mh4u/: trucos opcionales solo para MH4U, apagados."
  echo; echo "No incluye archivos del juego. Cada jugador arma mh4u_code_native.dll para MH4U o mh4g_code_native.dll para MH4G con los archivos propios de ese juego. El programa descarga Python y Zig la primera vez (Builder-tools.txt). El cargador de Vulkan y el controlador de OpenGL son los de la tarjeta gráfica."
  echo; echo "Monster Hunter es una marca de la Gran C. Este proyecto no está afiliado, respaldado ni patrocinado por la Gran C ni la Gran N (MH4U-LEGAL.txt)."
} > "$L/Windows.txt"
# (every license file Windows.txt names is there)
for f in MH4U-GPL-3.0 MH4U-ADDITIONAL-TERMS THIRD_PARTY_NOTICES SDL3 DearImGui glslang plume volk VulkanMemoryAllocator \
         Vulkan-Headers fmt xxHash CityHash inih LodePNG bc7enc FSR1 BasisUniversal Zstandard ENet libsecp256k1 HIDAPI Fonts SystemArchives MHGURecomp-MIT \
         LLVM MinGW-w64 Builder-tools MH4U-LEGAL; do
  [ -f "$L/$f.txt" ] || { echo "licenses: $f.txt is missing"; exit 1; }
done
# the short guide at the folder's top (app_native/pc/README.txt, Simplified Chinese)
cp "$ROOT/app_native/pc/README.txt" "$D/README.txt"
ls -la "$D"
# PACK=1: the release's zip, MH4G-Relink-PC-<version>.zip (app_version.h's MH4U_APP_VERSION): the program's own files, by name (a
# folder the program ran in has its settings, log and user folder too; nothing of the game), and its SHA-256 beside it,
# the one each release publishes (certutil -hashfile MH4G-Relink-PC-<version>.zip SHA256)
if [ "${PACK:-0}" = 1 ]; then
  VERSION=$(sed -n 's/^#define MH4U_APP_VERSION "\(.*\)"/\1/p' "$ROOT/app_native/app_version.h" | tr -d '\r')
  [ -n "$VERSION" ] || { echo "zip: no MH4U_APP_VERSION in app_version.h"; exit 1; }
  Z="MH4G-Relink-PC-$VERSION.zip"
  # Exact files only: never recurse into a player's profiles, game files or mods.
  "$PY" - "$(m "$D")" "$(m "$B/$Z")" "$(m "$A")" <<'PY' || exit 1
from pathlib import Path
import sys, zipfile
folder, target, license_source = map(Path, sys.argv[1:])
required = ("MH4G-Relink.exe", "SDL3.dll", "zigcc.exe", "builder_tools_mh4u.zip", "builder_tools_mh4g.zip",
            "code_library_id_mh4u.txt", "code_library_id_mh4g.txt", "README.txt", "cheats/mh4u/comer_rapido.txt")
missing = [name for name in required if not (folder / name).is_file()]
assert not missing, f"zip: missing required files: {missing}"
license_names = {f"licenses/{p.name}" for p in license_source.glob("*.txt") if p.name != "libadrenotools.txt"}
license_names.update(f"licenses/{name}.txt" for name in ("LLVM", "MinGW-w64", "Windows"))
license_names = sorted(license_names)
assert all((folder / name).is_file() for name in license_names), "zip: missing license"
expected = {f"MH4G-Relink/{name}" for name in (*required, *license_names)}
part = target.with_name(target.name + ".part")
with zipfile.ZipFile(part, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as archive:
    for name in (*required, *license_names):
        archive.write(folder / name, f"MH4G-Relink/{name}")
with zipfile.ZipFile(part) as archive:
    names = archive.namelist()
    assert set(names) == expected and len(names) == len(expected), "zip: unexpected entries"
    assert archive.testzip() is None, "zip: damaged entry"
part.replace(target)
print(f"zip: {len(expected)} verified launcher files; no game files or profile data")
PY
  (cd "$B" && sha256sum "$Z" > "$Z.sha256")
  echo "zip: $B/$Z ($(du -k "$B/$Z" | cut -f1) KB)"; echo "SHA-256: $(cut -d' ' -f1 "$B/$Z.sha256")"
fi
echo "BUILD_PC_DONE $(date +%T)"
