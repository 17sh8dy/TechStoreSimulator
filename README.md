# Tech Store Simulator

Unreal Engine 5.8 (5.8.4) Blueprint project. Open `TechStoreSimulator.uproject`.
Startup map: `/Game/Maps/Store_Main` (floor, sun, sky, PlayerStart). `Scripts/create_main_map.py` regenerates it.

## Gameplay slice (2026-10-26)
Walk the store, order stock on the StoreDesk PC, unpack the delivery (E), stock it on shelves (E), take them back (E), change a product's shelf price (mouse wheel or [ ]).
- Town plan (City Sample dropped for release 1): `docs/PLAN-TOWN.md`.
- Town plan (City Sample dropped for release 1): `docs/PLAN-TOWN.md`.
- C++ in `Source/TechStoreSimulator/`: `TSSProducts` (catalogue), `TSSStoreSubsystem` (cash, prices), `TSSShelf`, `TSSShopDoor` (door + Open/Closed sign), `TSSRoad` (delivery truck road), `TSSBlock`, `TSSHudWidget`, interaction trace in `TSSCharacter`.
- `Scripts/build_store_map.py` rebuilds the store in `Store_Main` (idempotent). Headless: `UnrealEditor-Cmd.exe TechStoreSimulator.uproject /Game/Maps/Store_Main -ExecutePythonScript="Scripts/build_store_map.py" -unattended -nosplash`
- Self-test + screenshots: launch the game with `-TSSAutoTest` (logs `TSSTEST PASS/FAIL`, shots in `Saved/Screenshots`). Console: `TSSSelfTest`, `TSSLook X Y Z Yaw Pitch`, `TSSStart`.
- Town blocks (`ATSSTownDistrict`, spawned at play): cross streets, back streets, park, car park, invisible floor + walls round the town (`-TSSNoDistrict` skips). `-TSSDistrictShots` photographs it, a car knock-down (console `TSSHitDemo 1|0`) and the Settings page.
- Engine: UE 5.8.4 at `D:\Games\Epic Games\UE_5.8.3\UE_5.8`. Build.bat must be run from PowerShell with the call operator (the space in the path breaks bash/cmd).

## Town, stockroom and Fab content (2026-11-30)
- **Town:** made in Blender by `Scripts/blender/make_tss_town.py` (outputs in `Art/Town/`, not in git), imported by `Scripts/import_town.py` into `/Game/Town` + `/Game/Maps/Town_Blender`, placed in `Store_Main` by `Scripts/place_town_in_store.py` (tag `TSSArtTown`; the code-built district then only adds walls, floor and parked cars). Unreal will not run a `-ExecutePythonScript` path with spaces: copy the script to e.g. `%TEMP%` first.
- **Stockroom:** opens behind the shop with the Back-Room Storage upgrade (`ATSSStoreShell`); racks show stored stock. `-TSSStockroomShots` photographs it.
- **Fab packs (not in git, add them from the Epic Games Launcher / Window > Fab):** Vehicle Variety Pack (delivery box truck), Essential Ambience SFX (`ATSSAmbience`: street, night, room tone; `-TSSNoAmbience`), Free Animation Library + Free Animations Pack 2 (retargeted to the crowd skeleton by `Scripts/retarget_npc_anims.py` into `/Game/TSS/Anims`: park sitters `ATSSSitter`, passers-by on video calls), Roadside Construction (roadworks on the far back street, `Scripts/place_roadworks.py`, tag `TSSRoadworks`). Without the packs the game still runs: box-built truck, no ambience, nobody sitting, and the roadworks actors in `Store_Main` show missing meshes. `-TSSParkShots` photographs the park, a video call and the roadworks.
- **Known issue:** the self-test very occasionally crashes right after its synchronous part, after a ~9 s stall of the whole game (3 times in about 20 runs with the art town in `Store_Main`, never in 10 runs on the map without it). Not yet explained.
