# Preview test report

## DM-Parallax

The plain layout has 434 actors. The local signed variant has 694, including 260 non-colliding badge pieces. Both yield the same route counts and distances. All 20 referenced asset paths were present on the test editor installation. File presence cannot establish that a Blueprint imports with the intended properties.

The first clearance pass flagged two health markers at the ramp edges. The revised design moves those markers into the side lanes. The static check uses 40 cm samples, 46 cm radius, a conservative 216 cm clearance and a 48 cm step limit. The largest connected group contains 18,618 samples. All 21 markers land on it.

The movement test visits 90 start-to-item pairs using four-neighbor grid searches, then replays 8,916 steps. It checks slopes and underpasses, with no simulation of jumps, dodges, moving platforms, combat or opponents. Tests cover three deck elevations, the earlier failed pickup placements, invalid generator parameters and failed editor build cleanup.

The standalone renderer opened a 1280 × 720 OpenGL window and presented twelve frames during the smoke test. The 108-second showcase uses the same scene renderer, authored camera moves and new English narration and a native 3840 × 2160 render. Its shots are illustrative and do not show a UT match.

## Engine status

**With Smart App Control off (2026-12-19, UE 4.15 editor):** an original 183-piece CTF arena was generated, imported, lit and saved. Lightmass finished all 851 mappings with 0 unbuilt objects, and the level check reported no layout issues. In play-in-editor CTF with 8 bots, red and blue left their bases, used ramps and galleries, fought on every level and picked up flags. No capture was observed in the short test, the standalone -game mode was not run (it waits at the licence dialog), and nothing was cooked into a pak.

**With Smart App Control on** neither the game client nor the editor starts. Windows Code Integrity events 3033/3077 name the policy `{0283ac0f-fff1-49ae-ada1-8a933130cad6}`, which is **Smart App Control** (Windows 11; `HKLM\SYSTEM\CurrentControlSet\Control\CI\Policy` `VerifiedAndReputablePolicyState` = 1 means on). It refuses unsigned DLLs without cloud reputation. Epic never signed the UT4 engine DLLs, so the client stops at `UE4-SSL-Win64-Shipping.dll` or `UE4-HTTP-Win64-Shipping.dll` (the process stays alive without a window) and the editor at `PxPvdSDKPROFILE_x64.dll`. A re-check on another day gave the same result. This is a machine policy, not a toolkit bug: the files are intact and a wrapper, copy or launcher cannot get past it.

Ways forward, all the machine owner's call: run the engine steps on a PC where Smart App Control is off (on Windows 11 it is switched off under Windows Security > App & browser control > Smart App Control; depending on the Windows build it cannot be switched back on without a reset), or run the UT4 Linux build on a Linux PC. No policy changes were made by the toolkit. Check the state with:

```powershell
(Get-ItemProperty 'HKLM:\SYSTEM\CurrentControlSet\Control\CI\Policy').VerifiedAndReputablePolicyState
Get-WinEvent -LogName 'Microsoft-Windows-CodeIntegrity/Operational' -MaxEvents 20 | Where-Object Id -eq 3077 | Select-Object TimeCreated, Message
```

There is no verified cooked package. The Python preview dependencies (moderngl, pygame-ce from PyPI) load fine under Smart App Control; a hand-copied `pydeps` folder did not.

## Stock atlas

32 DM, CTF and FR maps yielded 38,622 polygons, 2,776 markers and 95 PNG/SVG pairs. The directed path reader resolved 174,439 links and excluded 1,617 that could not be matched consistently. The gallery checker validates local links and embedded JSON and checks JavaScript syntax when Node is installed. It does not automate browser interactions.
