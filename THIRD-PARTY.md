# Third-party distribution review

## PyStray 0.19.5

Veyra uses PyStray for its notification-area icon and menu. PyStray and its use
in this build are covered by the LGPLv3. Distribute the received PyStray GPL and
LGPL texts with every copy, alongside the corresponding-source bundle. The
bundle contains the installed Python sources and license files for PyStray
0.19.5, along with its wheel metadata and file hashes. The Veyra source archive
includes the recipe for rebuilding the Windows executable.

The runtime can use an interface-compatible modified PyStray package. Put the
modified pystray directory in a folder of your choice. From PowerShell, set
`$env:VEYRA_PYSTRAY_PATH = 'C:\path\to\that-folder'` before starting Veyra.
The parent folder must be an absolute path. Only set it to source you trust.
The override is read in that launch environment. It also works with packages
using relative imports. The application permits replacing the library and
reverse engineering for debugging modifications to that library.

The release arrangement is intended to support LGPLv3 section 4 through
replaceability and source availability. Review the final distribution terms,
including installation-information requirements if applicable. Post notices,
source and replacement instructions alongside the executable and make them
equally accessible. License text alone is insufficient.

- [GNU license guidance](https://www.gnu.org/licenses/gpl-faq.html)
- [PyStray distribution](https://pypi.org/project/pystray/0.19.5/)

## PortAudio

The public build collects only the architecture-matching non-ASIO DLL from
the installed sounddevice wheel. The bundled wheel recipe references
PortAudio v19.7.0. The report records the DLL hash and version reported by
the library without starting the audio engine. The wheel recipe identifies
the upstream input. It does not independently attest to the exact compiler
or build-job commit that produced the installed DLL. Distribute the upstream
copyright and permission notice and retain the sounddevice license separately.

- [PortAudio V19 notice](https://portaudio.com/license.html)
- [PortAudio v19.7.0 source license](https://github.com/PortAudio/portaudio/blob/v19.7.0/LICENSE.txt)

## Microsoft runtime

The binary inventory records each runtime DLL path, hash, file version and
the source file PyInstaller selected. The public build uses the Universal CRT and API-set system libraries supplied by Windows 10 or later. Copies from unrelated applications are excluded. Keep the Python Windows binary license
and its Additional Conditions with the release. Microsoft distinguishes the
right to use a runtime from the right to redistribute its binaries. Verify
the publisher has applicable terms covering the exact binaries, including the
MSVC runtime supplied by NumPy's wheel, and use the required downstream terms.
Preserve copyright and trademark notices. The local evidence does not establish
the publisher's license entitlement or end-user terms. This candidate is
therefore for review pending that publication decision.

- [Microsoft redistribution terms and REDIST lists](https://learn.microsoft.com/en-us/cpp/windows/redistributing-visual-cpp-files)
- [Microsoft Visual C++ runtime license terms](https://visualstudio.microsoft.com/license-terms/vs2022-cruntime/)
- [Microsoft Visual C++ V14 runtime license terms](https://visualstudio.microsoft.com/license-terms/vs2026-ga-visualcpp-v14-redist-runtime/)
