# Veyra — Network Microphone Hub

A Windows tray application that connects up to four microphones to one host, selects a single microphone for a shared voice call, and routes the audio through a virtual audio cable.

## Features

- Native Matrix-inspired dashboard, host and guest roles, and system tray operation.
- Four microphone slots with audio-level borders, selected-source highlighting, and mute states.
- Local-only capture fast path; timestamped buffering and automatic selection for multiple or remote microphones.
- Room-code discovery on the LAN and copyable invite links.
- TLS host verification using an exported public CA certificate.
- Automatic preferences, optional Windows startup, and configurable audio output.

## Run from source

Requires Windows and Python 3.11 or later.

```powershell
py -3 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-sender.txt
.\.venv\Scripts\python.exe desktop_app.py
```

On the host, install VB-CABLE from https://vb-audio.com/Cable/. Select **CABLE Input / Windows WASAPI** in advanced settings. In Discord or the call application, choose **CABLE Output** (or the recording-device name you assigned) as the microphone. Keep playback on headphones.

Enable profile selection in Settings to switch to Host. Press Start or the first slot's plus button and select a local microphone or invite another machine. Guests enter the room code or full invite link, choose their physical microphone, and join muted.

For remote guests, the host exports its certificate from advanced settings; guests select that public .crt file in their app. Each host generates its own certificate and private key locally. Certificates, keys, personal preferences and generated data are excluded from this repository.

Room codes use UDP discovery on the same LAN (48789). Audio transport uses TCP 8787/8788. A local IP invite does not provide Internet traversal: another network requires a reachable host or shared VPN.

## Build the Windows executable

```powershell
.\Build Veyra.cmd
```

The executable is generated in `dist/Veyra.exe`. Closing its window leaves it in the tray; Quit releases capture and exits.

For a private build with offline English captions and Vosk already installed, extract `vosk-model-en-us-0.22-lgraph` from the [Vosk model catalog](https://alphacephei.com/vosk/models) into `work/caption-model/`, then run:

```powershell
.\Build Veyra.cmd --captions
```

This builds `dist/Veyra.exe` with the recognizer and model. In a room, right-click one or more microphone cards and choose **Enable speech to text**. Captions transcribe the selected microphones while they are routed to the call output. **Listen to device** is a separate local monitoring option.

## Tests

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt -r requirements-sender.txt
.\.venv\Scripts\python.exe -m pytest -q tests
node --test tests/test_capture.cjs
```

The current suite covers audio selection, continuity, native capture routing, mute, reconnection, discovery and protocol checks. Real-device behavior still depends on Windows audio drivers and network conditions. This is microphone switching, not source separation: simultaneous voices and acoustic speaker feedback are not eliminated.

## Project layout

- `desktop_app.py`: current native application.
- `michub/`: audio engine, host, senders, protocol, UI theme and dialogs.
- `assets/`: application icon.
- `tests/`: automated checks.
- `static/`, `run.py`, `tray_sender.py`: earlier browser hub and standalone sender retained as project history; use desktop_app.py for the current application.

## Clickable invites

Run the current Windows executable once on each guest PC so it registers the per-user `veyra://` link handler. Open the host's HTTP setup invite in a browser and click **Open Veyra**. Accept the browser's external-app prompt. The app receives the room details and shows microphone confirmation; it does not automatically unmute. If already running, the invite is forwarded to the existing app over an authenticated loopback channel.

Both host and guest must use the current version for the browser invite page and handler. Certificates remain required. LAN discovery tolerates Windows UDP connection-reset notifications. If discovery is blocked, the host can run Allow Local Network.ps1 in an elevated PowerShell on a trusted Private network to allow local TCP transport and UDP discovery.

## Windows release and single-install updates

**Source review only.** The build and updater recipes below are experimental.
Do not use them to replace an existing installation or publish a release until
runtime redistribution, clean-Windows launch, and active-transaction recovery
have been independently verified for the exact build.

The permanent executable path is %LOCALAPPDATA%\Programs\Veyra\Veyra.exe. Veyra keeps its existing settings and host certificates under %LOCALAPPDATA%\CancelGroupMics. Keep that data directory in place.

### Publish a release

1. Review only the public source snapshot. Keep runtime data, private keys, local build output, the private speaker animation, and the speech model out of Git and release assets.
2. Set FileVersion, ProductVersion, and the two fixed version tuples in assets/veyra-version.txt to the intended version. The first versioned release is v1.0.0. Use strictly increasing stable version tags.
3. Run the Python tests and tests/test_update.ps1. From the reviewed source in a fresh Windows build directory with the dependencies already provisioned, run Build Veyra.cmd without flags. Verify dist/Veyra.exe has ProductName Veyra, OriginalFilename Veyra.exe, and ProductVersion matching the intended tag without the v prefix. Record the SHA-256 of this exact artifact and the build environment. The default build excludes the animation and model pending provenance and redistribution verification. The captions flag is for private builds with an already-provisioned model.
4. Tag that same commit with vMAJOR.MINOR.PATCH. Publish a stable GitHub Release in WestonCombs/veyra with exactly one executable asset named Veyra.exe. Verify the asset size and GitHub sha256 digest match the build, then mark the release latest. Attach Update Veyra.ps1 as a separate helper if distributing it with the release.

### Move an existing installation once

1. Schedule a gap between calls and exit Veyra from the tray. Back up %LOCALAPPDATA%\CancelGroupMics privately and retain the previous executable for rollback.
2. Verify the first versioned release's checksum, then copy Veyra.exe to the permanent path. Store the reviewed Update Veyra.ps1 alongside it. Use the permanent path for your shortcut.
3. Start the permanent executable normally to register veyra:// invites. If Windows sign-in was enabled, toggle that setting off and back on from the permanent executable to register its new path. Confirm the expected sign-in options, invite routing, settings, and existing host certificate before retiring shortcuts to older builds.

Legacy profiles keep their startup and tray preferences. Automatic host capture requires a host microphone explicitly confirmed in this version. Open slot 1 and choose the host input once. An older host-only value can prefill that dialog for review, while a shared guest selection cannot. A missing confirmed input leaves the slot empty. Startup capture also requires the exact saved call output to be available. Pick an available output in settings and start the host microphone manually when the previous choice is missing.

### Apply subsequent updates

1. Exit Veyra from its system tray when nobody is using the room.
2. Run the reviewed helper with PowerShell from the install folder using & '.\Update Veyra.ps1' -Apply. The helper queries the public latest stable GitHub Release, rejects downgrades and mismatched artifacts, and stages the file on the install volume before replacement. A failed download leaves the installed file in place. Windows replaces the executable atomically and retains the previous copy in the printed update folder.
3. Once the helper reports success, open Veyra.exe from its usual shortcut. Restart loads the executable already applied to the permanent path. Veyra performs no release lookup during startup.
4. If the new version fails after launch, exit it and restore previous.exe from the printed update folder. For an atomic manual restore, copy it to a fresh file alongside Veyra.exe and use [IO.File]::Replace with that file as source, Veyra.exe as destination, and a fresh backup filename. Then start Veyra from its usual shortcut.

### Recover an interrupted update

Exit Veyra from the tray. Find the interrupted transaction folder under %LOCALAPPDATA%\Programs\Veyra using the update-* folder name. From the install folder run:

```powershell
& '.\Update Veyra.ps1' -Recover 'update-0123456789abcdef0123456789abcdef'
```

Use the actual transaction directory name. An absent swap record means installation never reached replacement. With a record, recovery keeps a verified complete old or new executable. If the target is missing, recovery validates previous.exe and restores it atomically. An existing executable with an unknown hash may be a newer release. Recovery refuses to replace it. After independently confirming the existing file is damaged and selecting the correct transaction, rerun the command with -ReplaceUnrecognizedTarget. The verified backup and displaced file are retained. If the record or backup fails validation, preserve the files and restore the previously verified release executable manually. Recovery uses local files and performs no release lookup. It can be repeated after interruption.

The helper uses HTTPS with an explicit host allowlist, the fixed repository and asset URL, a GitHub-provided SHA-256 digest and size, and matching executable version metadata. These checks establish download integrity relative to GitHub's release metadata. They do not authenticate the publisher with an independent signature. Anyone able to publish a release in the repository can supply both the executable and its digest. Initial trust is established by reviewing the helper and verifying the first executable through the release owner's trusted channel.


### Public candidate contents

The candidate keeps the local mic noise filter, guest rooms, stable ON AIR selection, startup preferences, and Windows tray and invite features. It omits the private animation, Vosk runtime and speech model, and ASIO binaries. Meter and selected-mic styling are available through the existing static card visuals. Select the VB-CABLE playback endpoint in Settings before hosting for the first time.

Every resolution in assets/veyra.ico was checked pixel-for-pixel against icon_image in michub/branding.py. The retained icon is the project-rendered geometry from that function.

Distribute the notice bundle and source required by the bundled libraries with the executable. See [third-party distribution review](THIRD-PARTY.md) for the library replacement instructions and the Microsoft publication checks.
