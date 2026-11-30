"""Places the Blender town into /Game/Maps/Store_Main, around the store (run Scripts/import_town.py first).

Run (Unreal closed):
  UnrealEditor-Cmd.exe TechStoreSimulator.uproject -ExecutePythonScript=<abs path>/place_town_in_store.py -unattended -nosplash -nullrhi
  (the script path must have no spaces: copy this file to e.g. %TEMP% first; see Scripts/import_town.py)

What it does to Store_Main:
  - removes its own earlier town (every actor tagged TSSArtTown) and the 7 placeholder TSSStreetBuilding actors
    (Scripts/place_street.py made those; they stand where the town's buildings now are),
  - turns off the road's placeholder look (DeliveryRoad.bBuildPlaceholder); the road itself stays - the truck, traffic,
    passers-by, crosswalk and litter bins all still run on its spline,
  - places every town actor (folder "Town", tag TSSArtTown) plus a night light on each street lamp (tag TSSLamp; the
    day/night cycle switches them through ATSSRoad::SetLampsOn).
At play the town subsystem sees the TSSArtTown tag and builds only the district's invisible walls, floor and parked cars.
Nothing else in the map is touched. Re-running replaces the town, so hand edits to town actors are lost: edit the
generator (Scripts/blender/make_tss_town.py) for lasting changes, or stop re-running this once you start hand-editing.
"""
import json
import os
import unreal

ART = os.path.abspath(os.path.join(unreal.Paths.project_dir(), "Art", "Town"))
man = json.load(open(os.path.join(ART, "Unreal", "town_manifest.json")))
MESH = "/Game/Town/Meshes/"
TAG, LAMP_TAG = "TSSArtTown", "TSSLamp"
log = lambda m: unreal.log("place_town_in_store: " + m)

les = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
eas = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
les.load_level("/Game/Maps/Store_Main")

removed = 0
road = None
for a in eas.get_all_level_actors():
    cls = a.get_class().get_name()
    if TAG in [str(t) for t in a.tags] or cls == "TSSStreetBuilding":
        eas.destroy_actor(a)
        removed += 1
    elif cls == "TSSRoad":
        road = a
if road:
    road.set_editor_property("build_placeholder", False)
    road.rebuild()

meshes = {}
placed = lights = 0
for e in man["actors"]:
    if e["mesh"] not in meshes:
        meshes[e["mesh"]] = unreal.EditorAssetLibrary.load_asset(MESH + e["mesh"])
    mesh = meshes[e["mesh"]]
    if not mesh:
        continue
    a = eas.spawn_actor_from_object(mesh, unreal.Vector(*e["loc"]), unreal.Rotator(0, 0, e["yaw"]))
    a.set_actor_label("Town_" + e["label"])
    a.set_actor_scale3d(unreal.Vector(*e["scale"]))
    a.set_folder_path("Town/" + e["folder"])
    a.tags = [unreal.Name(TAG)]
    if e["mesh"] == "SM_RoadMarkings":
        a.static_mesh_component.set_collision_profile_name("NoCollision")
    placed += 1
    if e["mesh"] == "SM_StreetLamp":
        # Just under the lamp head (Blender local (0, 1.27, 5.6) m -> Unreal (0, -127, 560) cm).
        at = a.get_actor_transform().transform_location(unreal.Vector(0, -127, 560))
        light = eas.spawn_actor_from_class(unreal.PointLight, at)
        light.set_actor_label(a.get_actor_label() + "_Light")
        lc = light.get_component_by_class(unreal.PointLightComponent)
        lc.set_editor_property("mobility", unreal.ComponentMobility.MOVABLE)
        lc.set_editor_property("intensity_units", unreal.LightUnits.LUMENS)
        lc.set_editor_property("intensity", 9000.0)
        lc.set_editor_property("attenuation_radius", 1300.0)
        lc.set_editor_property("light_color", unreal.Color(255, 209, 140, 255))
        lc.set_editor_property("cast_shadows", False)
        lc.set_visibility(False)           # day; the day/night cycle turns it on
        light.tags = [unreal.Name(TAG), unreal.Name(LAMP_TAG)]
        light.attach_to_actor(a, unreal.Name(""), unreal.AttachmentRule.KEEP_WORLD, unreal.AttachmentRule.KEEP_WORLD,
                              unreal.AttachmentRule.KEEP_WORLD, False)
        light.set_folder_path("Town/" + e["folder"])
        lights += 1

les.save_current_level()
log("removed %d old actors, placed %d town actors and %d lamp lights, road placeholder %s"
    % (removed, placed, lights, "off" if road else "NOT FOUND"))
