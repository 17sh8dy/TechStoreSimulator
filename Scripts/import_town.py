"""Imports the Blender town (Art/Town/Unreal, made by Scripts/blender/make_tss_town.py) and builds /Game/Maps/Town_Blender.

Run (Unreal closed):
  UnrealEditor-Cmd.exe TechStoreSimulator.uproject -ExecutePythonScript=<abs path>/import_town.py -unattended -nosplash -nullrhi
  -ExecutePythonScript resolves relative paths against Engine/Binaries/Win64 and silently ignores a path with spaces, so
  copy this file somewhere without spaces (e.g. %TEMP%) and pass that absolute path. Or, with the project open, run it
  from the editor: Tools > Execute Python Script.

Result:
  /Game/Town/Textures   T_<Name>_D (sRGB) and T_<Name>_N (normal map, green flipped: Blender is OpenGL, Unreal is DirectX)
  /Game/Town/Materials  M_Town_Textured, M_Town_Flat (masters) and MI_<Name> for every Blender material
  /Game/Town/Meshes     one static mesh per Blender mesh; buildings and tree trunks use their UCX_ collision,
                        ground / roads / pavements / paths use complex-as-simple, markings have none
  /Game/Maps/Town_Blender  the town placed exactly as in Blender, with sun, sky and a PlayerStart in front of the store lot
Store_Main is not touched. Safe to re-run: everything above is replaced.
"""
import json
import os
import unreal

ART = os.path.abspath(os.path.join(unreal.Paths.project_dir(), "Art", "Town"))
SRC = os.path.join(ART, "Unreal")
ROOT = "/Game/Town"
TEX, MAT, MESH = ROOT + "/Textures", ROOT + "/Materials", ROOT + "/Meshes"
LEVEL = "/Game/Maps/Town_Blender"

eal = unreal.EditorAssetLibrary
mel = unreal.MaterialEditingLibrary
tools = unreal.AssetToolsHelpers.get_asset_tools()
man = json.load(open(os.path.join(SRC, "town_manifest.json")))
log = lambda m: unreal.log("import_town: " + m)

# The legacy FBX importer honours FbxImportUI (UCX collision, no material import); Interchange would ignore it.
unreal.SystemLibrary.execute_console_command(None, "Interchange.FeatureFlags.Import.FBX 0")

for d in (TEX, MAT, MESH):
    eal.make_directory(d)


def import_files(files, dest, options=None):
    tasks = []
    for f in files:
        t = unreal.AssetImportTask()
        t.filename = f
        t.destination_path = dest
        t.automated = True
        t.replace_existing = True
        t.replace_existing_settings = True
        t.save = False
        if options:
            t.options = options
        tasks.append(t)
    tools.import_asset_tasks(tasks)
    out = {}
    for t in tasks:
        for p in t.get_editor_property("imported_object_paths"):
            out[os.path.splitext(os.path.basename(t.filename))[0]] = eal.load_asset(p)
            break
    return out


# ---- textures ----------------------------------------------------------------------------------------------------------
tex_dir = os.path.join(ART, "Textures")
texs = import_files([os.path.join(tex_dir, f) for f in sorted(os.listdir(tex_dir)) if f.endswith(".png")], TEX)
for name, t in texs.items():
    if name.endswith("_N"):
        t.set_editor_property("compression_settings", unreal.TextureCompressionSettings.TC_NORMALMAP)
        t.set_editor_property("srgb", False)
        t.set_editor_property("flip_green_channel", True)
        t.set_editor_property("lod_group", unreal.TextureGroup.TEXTUREGROUP_WORLD_NORMAL_MAP)
    else:
        t.set_editor_property("srgb", True)
        t.set_editor_property("lod_group", unreal.TextureGroup.TEXTUREGROUP_WORLD)
    eal.save_loaded_asset(t)
log("%d textures" % len(texs))


# ---- materials ---------------------------------------------------------------------------------------------------------
def fresh(name, folder, cls, factory):
    path = folder + "/" + name
    if eal.does_asset_exist(path):
        eal.delete_asset(path)
    return tools.create_asset(name, folder, cls, factory)


def scalar(m, name, value, x, y):
    e = mel.create_material_expression(m, unreal.MaterialExpressionScalarParameter, x, y)
    e.set_editor_property("parameter_name", name)
    e.set_editor_property("default_value", value)
    return e


# Instances first go away (they reference the masters).
for p in eal.list_assets(MAT, recursive=False):
    if os.path.basename(p).startswith("MI_"):
        eal.delete_asset(p.split(".")[0])

any_d = next(t for n, t in texs.items() if n.endswith("_D"))
any_n = next(t for n, t in texs.items() if n.endswith("_N"))

textured = fresh("M_Town_Textured", MAT, unreal.Material, unreal.MaterialFactoryNew())
base = mel.create_material_expression(textured, unreal.MaterialExpressionTextureSampleParameter2D, -700, -100)
base.set_editor_property("parameter_name", "BaseTex")
base.set_editor_property("texture", any_d)
tint = mel.create_material_expression(textured, unreal.MaterialExpressionVectorParameter, -700, 150)
tint.set_editor_property("parameter_name", "Tint")
tint.set_editor_property("default_value", unreal.LinearColor(1, 1, 1, 1))
mul = mel.create_material_expression(textured, unreal.MaterialExpressionMultiply, -350, 0)
mel.connect_material_expressions(base, "RGB", mul, "A")
mel.connect_material_expressions(tint, "", mul, "B")
mel.connect_material_property(mul, "", unreal.MaterialProperty.MP_BASE_COLOR)
nrm = mel.create_material_expression(textured, unreal.MaterialExpressionTextureSampleParameter2D, -700, 350)
nrm.set_editor_property("parameter_name", "NormalTex")
nrm.set_editor_property("sampler_type", unreal.MaterialSamplerType.SAMPLERTYPE_NORMAL)
nrm.set_editor_property("texture", any_n)
mel.connect_material_property(nrm, "RGB", unreal.MaterialProperty.MP_NORMAL)
mel.connect_material_property(scalar(textured, "Roughness", 0.8, -350, 300), "", unreal.MaterialProperty.MP_ROUGHNESS)
mel.connect_material_property(scalar(textured, "Metallic", 0.0, -350, 400), "", unreal.MaterialProperty.MP_METALLIC)
mel.recompile_material(textured)
eal.save_loaded_asset(textured)

flat = fresh("M_Town_Flat", MAT, unreal.Material, unreal.MaterialFactoryNew())
col = mel.create_material_expression(flat, unreal.MaterialExpressionVectorParameter, -700, 0)
col.set_editor_property("parameter_name", "Color")
col.set_editor_property("default_value", unreal.LinearColor(0.5, 0.5, 0.5, 1))
mel.connect_material_property(col, "", unreal.MaterialProperty.MP_BASE_COLOR)
glow = mel.create_material_expression(flat, unreal.MaterialExpressionMultiply, -350, 250)
mel.connect_material_expressions(col, "", glow, "A")
mel.connect_material_expressions(scalar(flat, "Emissive", 0.0, -700, 300), "", glow, "B")
mel.connect_material_property(glow, "", unreal.MaterialProperty.MP_EMISSIVE_COLOR)
mel.connect_material_property(scalar(flat, "Roughness", 0.8, -350, 400), "", unreal.MaterialProperty.MP_ROUGHNESS)
mel.connect_material_property(scalar(flat, "Metallic", 0.0, -350, 500), "", unreal.MaterialProperty.MP_METALLIC)
mel.recompile_material(flat)
eal.save_loaded_asset(flat)

instances = {}
for mname, m in man["materials"].items():
    short = mname[2:]
    mi = fresh("MI_" + short, MAT, unreal.MaterialInstanceConstant, unreal.MaterialInstanceConstantFactoryNew())
    if m["tex"]:
        mel.set_material_instance_parent(mi, textured)
        mel.set_material_instance_texture_parameter_value(mi, "BaseTex", texs["T_%s_D" % m["tex"]])
        mel.set_material_instance_texture_parameter_value(mi, "NormalTex", texs["T_%s_N" % m["tex"]])
    else:
        mel.set_material_instance_parent(mi, flat)
        c = m["color"]
        mel.set_material_instance_vector_parameter_value(mi, "Color", unreal.LinearColor(c[0], c[1], c[2], 1))
        # Blender emission strength 4 reads as a lamp; Unreal's auto exposure needs a lot more to glow in daylight.
        mel.set_material_instance_scalar_parameter_value(mi, "Emissive", m["emit"] * 5.0)
    mel.set_material_instance_scalar_parameter_value(mi, "Roughness", m["rough"])
    mel.set_material_instance_scalar_parameter_value(mi, "Metallic", m["metal"])
    eal.save_loaded_asset(mi)
    instances[mname] = mi
log("%d material instances" % len(instances))

# ---- meshes ------------------------------------------------------------------------------------------------------------
ui = unreal.FbxImportUI()
ui.set_editor_property("import_mesh", True)
ui.set_editor_property("import_as_skeletal", False)
ui.set_editor_property("import_materials", False)
ui.set_editor_property("import_textures", False)
ui.set_editor_property("import_animations", False)
ui.set_editor_property("mesh_type_to_import", unreal.FBXImportType.FBXIT_STATIC_MESH)
smd = ui.get_editor_property("static_mesh_import_data")
smd.set_editor_property("combine_meshes", True)
smd.set_editor_property("auto_generate_collision", True)
smd.set_editor_property("generate_lightmap_u_vs", True)
smd.set_editor_property("remove_degenerates", True)
smd.set_editor_property("convert_scene", True)
smd.set_editor_property("import_uniform_scale", 1.0)

meshes = import_files([os.path.join(SRC, n + ".fbx") for n in man["meshes"]], MESH, ui)
sms = unreal.get_editor_subsystem(unreal.StaticMeshEditorSubsystem)
COMPLEX = ("SM_Ground", "SM_Roads", "SM_Pavements", "SM_Path", "SM_Fountain")
missing = set()
for name, mesh in meshes.items():
    mats = list(mesh.get_editor_property("static_materials"))
    for i, sm in enumerate(mats):
        slot = str(sm.get_editor_property("material_slot_name"))
        key = slot if slot in instances else next((k for k in instances if slot.startswith(k)), None)
        if key:
            sm.set_editor_property("material_interface", instances[key])
        else:
            missing.add(slot)
    mesh.set_editor_property("static_materials", mats)
    if name.startswith(COMPLEX) or name == "SM_RoadMarkings":
        sms.remove_collisions(mesh)
        bs = mesh.get_editor_property("body_setup")
        bs.set_editor_property("collision_trace_flag", unreal.CollisionTraceFlag.CTF_USE_COMPLEX_AS_SIMPLE)
    eal.save_loaded_asset(mesh)
log("%d meshes (unmatched material slots: %s)" % (len(meshes), sorted(missing) or "none"))

# ---- the level ---------------------------------------------------------------------------------------------------------
les = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
eas = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
les.new_level("/Game/Maps/_Town_Tmp")          # step off the old map so it can be replaced
if eal.does_asset_exist(LEVEL):
    eal.delete_asset(LEVEL)
les.new_level(LEVEL)

sun = eas.spawn_actor_from_class(unreal.DirectionalLight, unreal.Vector(0, 0, 3000), unreal.Rotator(0, -42, 130))
sun.set_actor_label("Sun")
lc = sun.get_component_by_class(unreal.DirectionalLightComponent)
lc.set_editor_property("atmosphere_sun_light", True)
lc.set_editor_property("intensity", 8.0)
lc.set_editor_property("mobility", unreal.ComponentMobility.MOVABLE)
eas.spawn_actor_from_class(unreal.SkyAtmosphere, unreal.Vector(0, 0, 0)).set_actor_label("SkyAtmosphere")
sky = eas.spawn_actor_from_class(unreal.SkyLight, unreal.Vector(0, 0, 500))
sky.set_actor_label("SkyLight")
skc = sky.get_component_by_class(unreal.SkyLightComponent)
skc.set_editor_property("real_time_capture", True)
skc.set_editor_property("mobility", unreal.ComponentMobility.MOVABLE)
fog = eas.spawn_actor_from_class(unreal.ExponentialHeightFog, unreal.Vector(0, 0, 0))
fog.set_actor_label("HeightFog")
fog.get_component_by_class(unreal.ExponentialHeightFogComponent).set_editor_property("fog_density", 0.004)
for a in (sun, sky, fog):
    a.set_folder_path("Lighting")

lot = man["store_lot"]
ps = eas.spawn_actor_from_class(unreal.PlayerStart, unreal.Vector(1100, lot[1], 120), unreal.Rotator(0, 0, 0))
ps.set_actor_label("PlayerStart_StoreFront")

placed = 0
for a in man["actors"]:
    mesh = meshes.get(a["mesh"])
    if not mesh:
        continue
    actor = eas.spawn_actor_from_object(mesh, unreal.Vector(*a["loc"]), unreal.Rotator(0, 0, a["yaw"]))
    actor.set_actor_label(a["label"])
    actor.set_actor_scale3d(unreal.Vector(*a["scale"]))
    actor.set_folder_path("Town/" + a["folder"])
    if a["mesh"] == "SM_RoadMarkings":
        actor.static_mesh_component.set_collision_profile_name("NoCollision")
    placed += 1
les.save_current_level()
if eal.does_asset_exist("/Game/Maps/_Town_Tmp"):
    eal.delete_asset("/Game/Maps/_Town_Tmp")
log("level %s: %d actors placed" % (LEVEL, placed))
