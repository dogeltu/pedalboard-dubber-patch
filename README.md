# pedalboard for Dubber (plug-ins scanned once)

Spotify's [pedalboard](https://github.com/spotify/pedalboard) with one change: each plug-in file is scanned once
per process instead of on every open.

**Why.** pedalboard opens a plug-in by scanning its whole file, then picking the plug-in with the asked-for name.
Waves' WaveShell holds about 90 plug-ins, so every Waves plug-in took about 3 s to open, and most of that was the
same scan each time. With the patch, only the first plug-in from WaveShell pays for the scan. Every later one is
just created, as Audition does it.

## Build it (once, on GitHub, nothing to install)

1. On GitHub, make a new repository (private is fine), e.g. `pedalboard-dubber`.
2. Upload this folder's contents into it: `patch_pedalboard.py`, `README.md` and the
   `.github/workflows/build.yml` file, keeping its folders.
   (Web: *Add file ▸ Upload files*, drag the whole folder in.)
3. Open the repository's **Actions** tab, then **Build patched pedalboard ▸ Run workflow**. Keep the version
   `v0.9.26`, the one Dubber uses now, and click **Run workflow**.
4. The build compiles JUCE, so it takes roughly 30–60 minutes. When it's green, open the run and download the
   artifact under **Artifacts**. It's a .zip holding `pedalboard-0.9.26-cp310-cp310-win_amd64.whl`. Unzip it.

## Put it into Dubber

Settings ▸ Modules ▸ Plug-in host (VST3) ▸ **Install from a file…**, then pick the `.whl`.

- Dubber first lets go of any loaded plug-ins, then replaces its pedalboard with this one.
- If pedalboard was installed into your own Python (`pip install pedalboard`), Dubber installs the wheel there
  with pip instead.
- To check it worked, the event log's *Plug-ins* lines show **scan cache: yes** when the host starts.
  Help ▸ Plug-in timing test should then show "again while open" far below 3 s.

To go back to the normal pedalboard, click Uninstall, then Download in the same place.

## A newer pedalboard

Run the workflow with a newer tag, e.g. `v0.9.27`. If pedalboard's code changed where the patch hooks in, the
**Patch** step stops with an error rather than building an unpatched wheel. Then the patch needs updating.

## The change itself

`patch_pedalboard.py` edits `pedalboard/ExternalPlugin.h`. Every
`format.findAllTypesForFile(typesFound, filename)` (JUCE's scan of a plug-in file) goes through
`pedalboardCachedFindAllTypes()`, which keeps what the scan found. The cache is keyed by the plug-in format, the
file, and the file's date, so an updated plug-in is scanned again. A scan that finds nothing is not kept.
It also adds `pedalboard/dubber_patch.py`, a marker Dubber looks for.

pedalboard is GPL-3.0, and so is this patched build.
