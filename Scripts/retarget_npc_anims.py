"""Retargets the Fab animation packs' clips that TSS uses from the UE Mannequin onto the City Sample crowd (MetaHuman) skeleton.

Run (Unreal closed; the script path must have no spaces - copy it to e.g. %TEMP% first, see Scripts/import_town.py):
  UnrealEditor-Cmd.exe TechStoreSimulator.uproject -ExecutePythonScript=<abs path>/retarget_npc_anims.py -unattended -nosplash -nullrhi

Result: /Game/TSS/Anims/Retarget/{IK_Mannequin, IK_MetaHuman, RTG_Mannequin_To_MetaHuman} and /Game/TSS/Anims/MH_<clip> for each
clip below, on /Game/Crowd/Character/Shared/Rig/metahuman_base_skel. Safe to re-run: everything above is replaced.
"""
import unreal

OUT = "/Game/TSS/Anims"
RIG_DIR = OUT + "/Retarget"
SRC_MESH = "/Game/FreeAnimationLibrary/Demo/Characters/Mannequins/Meshes/SKM_Manny_Simple"
TGT_MESH = "/Game/Crowd/Character/Male/NormalWeight/Meshes/m_tal_nrw_base"
CLIPS = [
    "/Game/FreeAnimationsPack2/Animations/AS_WalkingVideoCall",
    "/Game/FreeAnimationsPack2/Animations/AS_AS_BenchConversation3",
    "/Game/FreeAnimationLibrary/Animations/AS_Sit_01",
    "/Game/FreeAnimationLibrary/Animations/AS_Sit_02",
    "/Game/FreeAnimationLibrary/Animations/AS_Sit_03",
    "/Game/FreeAnimationLibrary/Animations/AS_Sit_04",
    "/Game/FreeAnimationLibrary/Animations/AS_Computer_Keyboard_Typing",
    "/Game/FreeAnimationLibrary/Animations/AS_Computer_Idle",
]

eal = unreal.EditorAssetLibrary
tools = unreal.AssetToolsHelpers.get_asset_tools()
reg = unreal.AssetRegistryHelpers.get_asset_registry()
log = lambda m: unreal.log("retarget_npc_anims: " + m)


def find_clip(path):
    """Clip paths above are a guess at the packs' folders; fall back to finding the asset by name anywhere in the pack."""
    if eal.does_asset_exist(path):
        return path
    name = path.rsplit("/", 1)[1]
    pack = "/".join(path.split("/")[:3])
    for a in reg.get_assets_by_path(pack, recursive=True):
        if str(a.asset_name) == name and str(a.asset_class_path.asset_name) == "AnimSequence":
            return str(a.package_name)
    return None


def fresh(name, folder, cls, factory):
    """The asset, made if missing. An existing one is reused and set up again (a deleted asset cannot be re-created
    under the same name in the same editor session)."""
    p = folder + "/" + name
    if eal.does_asset_exist(p):
        return eal.load_asset(p)
    return tools.create_asset(name, folder, cls, factory)


eal.make_directory(RIG_DIR)
src_mesh = eal.load_asset(SRC_MESH)
tgt_mesh = eal.load_asset(TGT_MESH)
log("source mesh %s, target mesh %s" % (src_mesh, tgt_mesh))

# ---- IK rigs, auto-characterized -------------------------------------------------------------------------------------
rigs = {}
for name, mesh in (("IK_Mannequin", src_mesh), ("IK_MetaHuman", tgt_mesh)):
    rig = fresh(name, RIG_DIR, unreal.IKRigDefinition, unreal.IKRigDefinitionFactory())
    c = unreal.IKRigController.get_controller(rig)
    c.set_skeletal_mesh(mesh)
    ok = c.apply_auto_generated_retarget_definition()
    log("%s: auto retarget definition %s, chains: %s" % (name, ok, [str(ch.chain_name) for ch in c.get_retarget_chains()]))
    eal.save_loaded_asset(rig)
    rigs[name] = rig

# ---- retargeter --------------------------------------------------------------------------------------------------------
rtg = fresh("RTG_Mannequin_To_MetaHuman", RIG_DIR, unreal.IKRetargeter, unreal.IKRetargetFactory())
rc = unreal.IKRetargeterController.get_controller(rtg)
log("retargeter controller methods: %s" % [m for m in dir(rc) if not m.startswith("_")])
S, T = unreal.RetargetSourceOrTarget.SOURCE, unreal.RetargetSourceOrTarget.TARGET
rc.set_ik_rig(S, rigs["IK_Mannequin"])
rc.set_ik_rig(T, rigs["IK_MetaHuman"])
if hasattr(rc, "set_preview_mesh"):
    rc.set_preview_mesh(S, src_mesh)
    rc.set_preview_mesh(T, tgt_mesh)
if hasattr(rc, "add_default_ops"):          # 5.6+: the retarget runs as a stack of ops
    rc.add_default_ops()
    if hasattr(rc, "assign_ik_rig_to_all_ops"):
        rc.assign_ik_rig_to_all_ops(S, rigs["IK_Mannequin"])
        rc.assign_ik_rig_to_all_ops(T, rigs["IK_MetaHuman"])
rc.auto_map_chains(unreal.AutoMapChainType.FUZZY, True)
if hasattr(rc, "auto_align_all_bones"):
    rc.auto_align_all_bones(T)
eal.save_loaded_asset(rtg)

# ---- the clips ---------------------------------------------------------------------------------------------------------
data = []
for p in CLIPS:
    found = find_clip(p)
    if not found:
        log("MISSING clip %s" % p)
        continue
    # an earlier run's output goes first
    out = OUT + "/MH_" + found.rsplit("/", 1)[1]
    if eal.does_asset_exist(out):
        eal.delete_asset(out)
    data.append(eal.find_asset_data(found))
log("batch signature: %s" % (unreal.IKRetargetBatchOperation.duplicate_and_retarget.__doc__ or "").split("\n")[0])
# 5.8: (assets, source mesh, target mesh, retargeter, search, replace, prefix, suffix, target folder, ...)
made = unreal.IKRetargetBatchOperation.duplicate_and_retarget(data, src_mesh, tgt_mesh, rtg, "", "", "MH_", "", OUT)
moved = 0
for a in made:
    path = str(a.package_name) if hasattr(a, "package_name") else a.get_path_name().split(".")[0]
    obj = eal.load_asset(path)
    if isinstance(obj, unreal.AnimSequence):
        dest = OUT + "/" + path.rsplit("/", 1)[1]
        if path != dest and eal.rename_asset(path, dest):
            path = dest
        anim = eal.load_asset(path)
        log("made %s (skeleton %s, %.1fs)" % (path, anim.get_editor_property("skeleton").get_name(), anim.get_play_length()))
        eal.save_asset(path)
        moved += 1
log("%d of %d clips retargeted" % (moved, len(CLIPS)))
