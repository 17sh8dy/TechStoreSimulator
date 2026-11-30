"""Photographs /Game/Maps/Town_Blender from a few fixed spots (for checking the Blender town import), then quits.

Run (needs rendering, so the full editor, not -nullrhi):
  UnrealEditor.exe TechStoreSimulator.uproject /Game/Maps/Town_Blender -ExecutePythonScript=<abs path>/town_shots_ue.py -unattended -nosplash
  (the script path must have no spaces: copy this file to e.g. %TEMP% first; see Scripts/import_town.py)

Writes Art/Town/previews_ue/*.png. Nothing is saved to the map.
"""
import os
import time
import unreal

OUT = os.path.abspath(os.path.join(unreal.Paths.project_dir(), "Art", "Town", "previews_ue"))
os.makedirs(OUT, exist_ok=True)
WARMUP_S = float(os.environ.get("TSS_SHOT_WARMUP", "120"))   # shaders compile the first time
SETTLE_FRAMES = 90                                             # exposure / Lumen settle per shot

# name, eye (cm), target (cm), field of view
SHOTS = [
    ("01_overview", (9500, -9500, 8500), (1500, 0, 0), 60),
    ("02_from_store_door", (850, 0, 170), (2900, -600, 400), 80),
    ("03_main_street", (1300, -3400, 220), (1400, 2000, 350), 70),
    ("04_store_lot", (2100, -1800, 300), (100, 200, 200), 75),
    ("05_park", (-1060, -250, 180), (-2100, 600, 150), 80),
    ("06_houses", (-3400, -2400, 180), (-4200, -600, 300), 75),
]

les = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
eas = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
les.load_level("/Game/Maps/Town_Blender")
unreal.log_warning("town_shots_ue: started, warming up %.0f s" % WARMUP_S)
world = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world()
rt = unreal.RenderingLibrary.create_render_target2d(world, 1600, 900, unreal.TextureRenderTargetFormat.RTF_RGBA8)
cap = eas.spawn_actor_from_class(unreal.SceneCapture2D, unreal.Vector(0, 0, 500))
comp = cap.get_component_by_class(unreal.SceneCaptureComponent2D)
comp.set_editor_property("texture_target", rt)
comp.set_editor_property("capture_source", unreal.SceneCaptureSource.SCS_FINAL_COLOR_LDR)
comp.set_editor_property("capture_every_frame", True)
comp.set_editor_property("always_persist_rendering_state", True)

state = {"start": time.time(), "shot": 0, "frames": 0, "handle": None}


def aim(i):
    name, eye, at, fov = SHOTS[i]
    e, t = unreal.Vector(*eye), unreal.Vector(*at)
    cap.set_actor_location_and_rotation(e, unreal.MathLibrary.find_look_at_rotation(e, t), False, False)
    comp.set_editor_property("fov_angle", fov)


def tick(dt):
    if time.time() - state["start"] < WARMUP_S:
        return
    state["frames"] += 1
    if state["frames"] == 1:
        aim(state["shot"])
    comp.capture_scene()                   # the editor does not always render captures on its own
    if state["frames"] < SETTLE_FRAMES:
        return
    name = SHOTS[state["shot"]][0]
    unreal.RenderingLibrary.export_render_target(world, rt, OUT, name + ".png")
    unreal.log("town_shots_ue: wrote %s" % name)
    state["shot"] += 1
    state["frames"] = 0
    if state["shot"] >= len(SHOTS):
        unreal.unregister_slate_post_tick_callback(state["handle"])
        eas.destroy_actor(cap)
        unreal.SystemLibrary.quit_editor()


aim(0)
state["handle"] = unreal.register_slate_post_tick_callback(tick)
