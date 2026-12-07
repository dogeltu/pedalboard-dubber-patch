"""patch_pedalboard.py – Dubber's patch for Spotify's pedalboard: each plug-in file is scanned once per process.

    python patch_pedalboard.py <pedalboard source folder>

Why: pedalboard opens a plug-in by scanning its whole file (JUCE's findAllTypesForFile) and then picking the
one with the asked-for name. A shell like Waves' WaveShell holds ~90 plug-ins, so every Waves plug-in took
~3 s to open – the same scan each time. With this patch the scan's results are kept (per process, per file,
per file date), and every later open of a plug-in from that file just creates it.

What it changes:
  * pedalboard/ExternalPlugin.h: every `<format>.findAllTypesForFile(typesFound, filename);` goes through
    pedalboardCachedFindAllTypes(), which remembers what the scan found.
  * pedalboard/dubber_patch.py: a marker, so Dubber can tell the patched build is the one in use.

Safe to run twice (a patched file is left as it is). Stops with an error if the source doesn't look as expected,
so a build never quietly comes out unpatched. Runs on Python 3.8+.
"""
import os
import re
import sys

MARK = "// ---- Dubber patch: each plug-in file is scanned once per process ----"

INCLUDES = """#include <map>
#include <mutex>
#include <string>
#include <vector>
"""

HELPER = MARK + """
// pedalboard opens a plug-in by scanning its whole file, then picking one by name; a shell like Waves'
// WaveShell (~90 plug-ins) took ~3 s per open. The scan's results are kept here, keyed by the format, the
// file and its date, so a later open of any plug-in from that file skips the scan.
template <typename FormatType, typename ResultsType>
inline void pedalboardCachedFindAllTypes(FormatType &format, ResultsType &results,
                                         const juce::String &fileOrIdentifier) {
  static std::mutex cacheMutex;
  static std::map<std::string, std::vector<juce::PluginDescription>> cache;
  juce::int64 stamp = 0;
  if (juce::File::isAbsolutePath(fileOrIdentifier)) {
    juce::File file(fileOrIdentifier);
    if (file.exists())
      stamp = file.getLastModificationTime().toMilliseconds();
  }
  const std::string key = format.getName().toStdString() + "|" +
                          fileOrIdentifier.toStdString() + "|" +
                          std::to_string((long long)stamp);
  {
    std::lock_guard<std::mutex> lock(cacheMutex);
    auto hit = cache.find(key);
    if (hit != cache.end()) {
      for (const auto &description : hit->second)
        results.add(new juce::PluginDescription(description));
      return;
    }
  }
  const int before = results.size();
  format.findAllTypesForFile(results, fileOrIdentifier);
  if (results.size() > before) {  // (nothing found: not kept, so it's looked for again next time)
    std::vector<juce::PluginDescription> found;
    for (int i = before; i < results.size(); ++i)
      found.push_back(*results[i]);
    std::lock_guard<std::mutex> lock(cacheMutex);
    cache[key] = std::move(found);
  }
}
// ---- end of the Dubber patch ----

"""

MARKER_PY = '''"""Present only in Dubber's patched build of pedalboard (patch_pedalboard.py)."""
SCAN_CACHE = True      # each plug-in file is scanned once per process
PATCH_VERSION = 1
'''

CALL = re.compile(r"(\b[A-Za-z_]\w*)\s*\.\s*findAllTypesForFile\s*\(\s*typesFound\s*,\s*filename\s*\)\s*;")
SCAN_DEF = re.compile(r"template\s*<[^<>]*>\s*(?:static\s+|inline\s+)*[^;{}()]*?\bscanPluginDescriptions\s*\(")


def patch(src_dir):
    hdr = os.path.join(src_dir, "pedalboard", "ExternalPlugin.h")
    if not os.path.isfile(hdr):
        raise SystemExit(f"not found: {hdr} – is this pedalboard's source folder?")
    with open(hdr, encoding="utf-8") as fh:
        text = fh.read()
    if MARK in text:
        print("ExternalPlugin.h: already patched")
    else:
        text, n = CALL.subn(r"pedalboardCachedFindAllTypes(\1, typesFound, juce::String(filename));", text)
        if n == 0:
            raise SystemExit("ExternalPlugin.h: no `findAllTypesForFile(typesFound, filename)` call found – "
                             "pedalboard's code has changed; the patch needs updating")
        m = SCAN_DEF.search(text)
        if m is None:
            raise SystemExit("ExternalPlugin.h: scanPluginDescriptions() not found – the patch needs updating")
        if m.start() > text.find("pedalboardCachedFindAllTypes("):
            raise SystemExit("ExternalPlugin.h: the scan is used before scanPluginDescriptions() – "
                             "the patch needs updating")
        text = text[:m.start()] + HELPER + text[m.start():]
        # the standard headers, at the top (after #pragma once)
        po = re.search(r"^[ \t]*#pragma\s+once[^\n]*\n", text, re.M)
        at = po.end() if po else 0
        text = text[:at] + INCLUDES + text[at:]
        with open(hdr, "w", encoding="utf-8", newline="\n") as fh:
            fh.write(text)
        print(f"ExternalPlugin.h: patched ({n} scan call(s) now cached)")
    with open(os.path.join(src_dir, "pedalboard", "dubber_patch.py"), "w", encoding="utf-8", newline="\n") as fh:
        fh.write(MARKER_PY)
    print("pedalboard/dubber_patch.py: written")


if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit(__doc__)
    patch(sys.argv[1])
