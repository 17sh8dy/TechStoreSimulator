"""Places a small roadworks site (Quixel "Roadside Construction" props from Fab) in /Game/Maps/Store_Main.

Run (Unreal closed; the script path must have no spaces - copy it to e.g. %TEMP% first, see Scripts/import_town.py):
  UnrealEditor-Cmd.exe TechStoreSimulator.uproject -ExecutePythonScript=<abs path>/place_roadworks.py -unattended -nosplash -nullrhi

Where: the outer lane of the back street across the road from the shop (art town layout: centre line at Unreal X 62 m,
the closed lane X 62..65.5 m), from Y -29 m to -15 m. No traffic drives there; it is in view of the car park.
What: a cone taper and line, barricades with warning lights at both ends, signs facing each approach, a patched hole
with rubble and gravel, tools and materials, and the pack's construction-site sound (looping, ~30 m reach; the ambience
mutes it at night via the TSSDaySound tag).
Every actor carries the tag TSSRoadworks and sits in the Outliner folder "Town/Roadworks"; re-running replaces them.
place_town_in_store.py does not touch them. The props used get simple box collision so people cannot walk through them.
"""
import unreal

TAG = "TSSRoadworks"
RC = "/Game/Scene_RoadsideConstruction/Assets/"
Z = 2.0                       # top of the back street's asphalt
LANE_IN, LANE_OUT = 6220.0, 6530.0   # the closed lane, centre-line side and kerb side (X)
LANE_MID = (LANE_IN + LANE_OUT) / 2
Y0, Y1 = -2800.0, -1600.0     # the closure (barricades at each end)

eal = unreal.EditorAssetLibrary
reg = unreal.AssetRegistryHelpers.get_asset_registry()
les = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
eas = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
sms = unreal.get_editor_subsystem(unreal.StaticMeshEditorSubsystem)
log = lambda m: unreal.log("place_roadworks: " + m)

# The pack's meshes live in per-asset folders; find each by name.
paths = {}
for a in reg.get_assets_by_path(RC, recursive=True):
    if str(a.asset_class_path.asset_name) == "StaticMesh":
        paths[str(a.asset_name)] = str(a.package_name)
meshes = {}


def mesh(name):
    if name not in meshes:
        m = eal.load_asset(paths[name])
        if sms.get_simple_collision_count(m) == 0:
            sms.add_simple_collisions(m, unreal.ScriptingCollisionShapeType.BOX)
            eal.save_loaded_asset(m)
        meshes[name] = m
    return meshes[name]


les.load_level("/Game/Maps/Store_Main")
removed = 0
for a in eas.get_all_level_actors():
    if TAG in [str(t) for t in a.tags]:
        eas.destroy_actor(a)
        removed += 1

placed = 0


def put(name, x, y, z=0.0, yaw=0.0, label=None, extra_tags=()):
    global placed
    a = eas.spawn_actor_from_object(mesh(name), unreal.Vector(x, y, Z + z), unreal.Rotator(0, 0, yaw))
    a.set_actor_label(label or ("Roadworks_" + name.replace("SM_", "")))
    a.set_folder_path("Town/Roadworks")
    a.tags = [unreal.Name(TAG)] + [unreal.Name(t) for t in extra_tags]
    placed += 1
    return a


CONE = "SM_Urb_Roa_Equipment_TrafficCone_Plastic_Red_03"
# ---- cones: a taper into each end from the kerb, then a line along the centre-line side ----
for sign, y_end in ((-1, Y0), (1, Y1)):
    for k in range(4):                                    # taper: kerb -> centre line over 6 m
        x = LANE_OUT - 40 - k * (LANE_OUT - 40 - LANE_IN) / 3.0
        put(CONE, x, y_end + sign * (600 - k * 200), yaw=k * 23)
y = Y0
while y <= Y1:
    put(CONE, LANE_IN, y, yaw=(int(y) * 7) % 360)
    y += 150

# ---- barricades across the lane at both ends, warning lights on the middle ones, barrels at the corners ----
for y_end in (Y0 - 60, Y1 + 60):
    for i, x in enumerate((LANE_IN + 70, LANE_MID, LANE_OUT - 70)):
        put("SM_Urb_Roa_Barricade_Metal_Worn_02", x, y_end, yaw=90)
        if i == 1:
            put("SM_Urb_Roa_Light_Plastic_Yellow_06", x, y_end, z=102, yaw=90)
    inward = 90 if y_end < (Y0 + Y1) / 2 else -90     # a barrel just inside each end, at the kerb
    put("SM_Urb_Roa_Barrel_Plastic_Orange_01", LANE_OUT - 25, y_end + inward)

# ---- signs facing each approach ----
# A stand (1.63 m) with the stop/slow paddle on top of it (its pivot is 7 cm above its bottom edge), on each approach.
for y, yaw in ((Y0 - 1100, 0), (Y1 + 1100, 180)):
    put("SM_Urb_Roa_Sign_Post_Plastic_Red_05", LANE_MID + 60, y, yaw=yaw)
    put("SM_Urb_Roa_Sign_StopSlow_Metal_Worn_01", LANE_MID + 60, y, z=163 - 61 + 7, yaw=yaw)

# ---- the work: a patched hole, rubble, gravel ----
put("SM_Urb_Roa_Asphalt_01", LANE_MID, -2450)
put("SM_Urb_Roa_Asphalt_01", LANE_MID, -2150, yaw=90)
put("SM_Ind_Rub_Pile_Concrete_M_01", LANE_MID + 20, -2420, yaw=0)
put("SM_Ind_Con_Pile_Rubble_Gravel_Patch_01", LANE_MID, -1950, yaw=90)

# ---- tools and materials ----
put("SM_Ind_Con_Wheelbarrow_Worn_01", LANE_MID + 40, -2150, yaw=35)
put("SM_Ind_War_Pallet_Wood_Worn_04", LANE_OUT - 70, -1800, yaw=90)
put("SM_Ind_Con_Bag_Cement_Closed_01", LANE_OUT - 75, -1830, z=14, yaw=80)
put("SM_Ind_Con_Bag_Cement_Closed_01", LANE_OUT - 70, -1775, z=14, yaw=100)
put("SM_Ind_Con_Storage_Bag_Cement_Open_01", LANE_OUT - 60, -2020, yaw=20)
put("SM_Ind_Old_Toolbox_Metal_Green_02", LANE_IN + 70, -1900, yaw=60)
put("SM_Ind_Min_Tool_Shovel_Old_01", LANE_IN + 90, -2250, yaw=20)
put("SM_Ind_Con_Bucket_Debris_White_01", LANE_IN + 80, -2000)
put("SM_Ind_Con_CableWheel_Wood_L_01", LANE_OUT - 60, -2650, z=32, yaw=90)

# ---- the sound of it ----
wave_path = "/Game/Essential_Ambience_SK/WAV/City/Ambience_Construction_SIte_1"
wave = eal.load_asset(wave_path)
if wave:
    if not wave.get_editor_property("looping"):
        wave.set_editor_property("looping", True)
        eal.save_loaded_asset(wave)
    att_path = "/Game/TSS/Audio/ATT_Roadworks"
    att = eal.load_asset(att_path) if eal.does_asset_exist(att_path) else unreal.AssetToolsHelpers.get_asset_tools().create_asset(
        "ATT_Roadworks", "/Game/TSS/Audio", unreal.SoundAttenuation, unreal.SoundAttenuationFactory())
    s = att.get_editor_property("attenuation")
    s.set_editor_property("attenuate", True)
    s.set_editor_property("spatialize", True)
    s.set_editor_property("attenuation_shape_extents", unreal.Vector(600, 0, 0))   # full volume within 6 m
    s.set_editor_property("falloff_distance", 2600.0)                              # gone by ~32 m
    att.set_editor_property("attenuation", s)
    eal.save_loaded_asset(att)
    snd = eas.spawn_actor_from_class(unreal.AmbientSound, unreal.Vector(LANE_MID, -2200, 120))
    snd.set_actor_label("Roadworks_Sound")
    snd.set_folder_path("Town/Roadworks")
    snd.tags = [unreal.Name(TAG), unreal.Name("TSSDaySound")]
    ac = snd.get_component_by_class(unreal.AudioComponent)
    ac.set_editor_property("sound", wave)
    ac.set_editor_property("attenuation_settings", att)
    ac.set_editor_property("volume_multiplier", 0.8)
    placed += 1

les.save_current_level()
log("removed %d old actors, placed %d (sound %s)" % (removed, placed, "yes" if wave else "MISSING"))
