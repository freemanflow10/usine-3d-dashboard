"""Pilote Blender headless : troncon de convoyeur, 3 cartons biseautes, bras robotise et cerveau hologramme."""

import math
import pathlib
import bpy
from mathutils import Euler, Vector

PILOTE_DIR = pathlib.Path(__file__).resolve().parent.parent
GLB_OUT = PILOTE_DIR / "pilote.glb"
PNG_OUT = PILOTE_DIR / "pilote-preview.png"


def clear_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)


def add_bevel(obj, width=0.02, segments=2):
    mod = obj.modifiers.new(name="Bevel", type="BEVEL")
    mod.width = width
    mod.segments = segments
    mod.limit_method = "ANGLE"
    mod.angle_limit = math.radians(30)


def make_box(name, loc, dim, mat, rot_deg=(0.0, 0.0, 0.0), bevel=0.018):
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=loc)
    obj = bpy.context.active_object
    obj.name = name
    obj.scale = dim
    obj.rotation_euler = tuple(math.radians(a) for a in rot_deg)
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    if bevel > 0:
        add_bevel(obj, width=bevel, segments=2)
    if mat:
        obj.data.materials.append(mat)
    return obj


def make_cylinder(name, loc, radius, depth, mat, rot_deg=(0.0, 0.0, 0.0), vertices=24, bevel=0.008):
    bpy.ops.mesh.primitive_cylinder_add(vertices=vertices, radius=radius, depth=depth, location=loc)
    obj = bpy.context.active_object
    obj.name = name
    obj.rotation_euler = tuple(math.radians(a) for a in rot_deg)
    if bevel > 0:
        add_bevel(obj, width=bevel, segments=2)
    if mat:
        obj.data.materials.append(mat)
    return obj


def set_bsdf_defaults(bsdf, base_color, metallic=0.0, roughness=0.5, emission=None, emission_strength=0.0, alpha=1.0):
    bsdf.inputs["Base Color"].default_value = (*base_color, 1.0)
    bsdf.inputs["Metallic"].default_value = metallic
    bsdf.inputs["Roughness"].default_value = roughness
    bsdf.inputs["Alpha"].default_value = alpha
    if emission is not None:
        bsdf.inputs["Emission Color"].default_value = (*emission, 1.0)
        bsdf.inputs["Emission Strength"].default_value = emission_strength


def build_materials():
    mats = {}

    # 1. Beton patine (sol industriel procedural)
    m_concrete = bpy.data.materials.new("Mat_Beton_Patine")
    m_concrete.use_nodes = True
    nt = m_concrete.node_tree
    bsdf = nt.nodes["Principled BSDF"]
    set_bsdf_defaults(bsdf, (0.075, 0.092, 0.125), metallic=0.05, roughness=0.78)
    tex_coord = nt.nodes.new("ShaderNodeTexCoord")
    noise = nt.nodes.new("ShaderNodeTexNoise")
    noise.inputs["Scale"].default_value = 9.0
    noise.inputs["Detail"].default_value = 8.0
    noise.inputs["Roughness"].default_value = 0.65
    ramp = nt.nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].position = 0.25
    ramp.color_ramp.elements[0].color = (0.045, 0.056, 0.078, 1.0)
    ramp.color_ramp.elements[1].position = 0.78
    ramp.color_ramp.elements[1].color = (0.105, 0.128, 0.168, 1.0)
    rough_ramp = nt.nodes.new("ShaderNodeValToRGB")
    rough_ramp.color_ramp.elements[0].color = (0.58, 0.58, 0.58, 1.0)
    rough_ramp.color_ramp.elements[1].color = (0.90, 0.90, 0.90, 1.0)
    bump = nt.nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.12
    nt.links.new(tex_coord.outputs["Object"], noise.inputs["Vector"])
    nt.links.new(noise.outputs["Fac"], ramp.inputs["Fac"])
    nt.links.new(noise.outputs["Fac"], rough_ramp.inputs["Fac"])
    nt.links.new(noise.outputs["Fac"], bump.inputs["Height"])
    nt.links.new(ramp.outputs["Color"], bsdf.inputs["Base Color"])
    nt.links.new(rough_ramp.outputs["Color"], bsdf.inputs["Roughness"])
    nt.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])
    mats["concrete"] = m_concrete

    # 2. Metal chassis sombre & metal brosse chrome
    def make_metal_mat(name, c1, c2, fallback, metallic, rough_base, stretch=18.0, bump_strength=0.06):
        m = bpy.data.materials.new(name)
        m.use_nodes = True
        nt = m.node_tree
        bsdf = nt.nodes["Principled BSDF"]
        set_bsdf_defaults(bsdf, fallback, metallic=metallic, roughness=rough_base)
        tc = nt.nodes.new("ShaderNodeTexCoord")
        mapping = nt.nodes.new("ShaderNodeMapping")
        mapping.inputs["Scale"].default_value = (stretch, 2.0, 2.0)
        n = nt.nodes.new("ShaderNodeTexNoise")
        n.inputs["Scale"].default_value = 14.0
        n.inputs["Detail"].default_value = 6.0
        cr = nt.nodes.new("ShaderNodeValToRGB")
        cr.color_ramp.elements[0].color = (*c1, 1.0)
        cr.color_ramp.elements[1].color = (*c2, 1.0)
        bmp = nt.nodes.new("ShaderNodeBump")
        bmp.inputs["Strength"].default_value = bump_strength
        nt.links.new(tc.outputs["Object"], mapping.inputs["Vector"])
        nt.links.new(mapping.outputs["Vector"], n.inputs["Vector"])
        nt.links.new(n.outputs["Fac"], cr.inputs["Fac"])
        nt.links.new(n.outputs["Fac"], bmp.inputs["Height"])
        nt.links.new(cr.outputs["Color"], bsdf.inputs["Base Color"])
        nt.links.new(bmp.outputs["Normal"], bsdf.inputs["Normal"])
        return m

    mats["steel_dark"] = make_metal_mat(
        "Mat_Acier_Sombre", (0.06, 0.08, 0.11), (0.12, 0.15, 0.21), (0.09, 0.115, 0.16), 0.78, 0.36
    )
    mats["roller_chrome"] = make_metal_mat(
        "Mat_Metal_Rouleaux", (0.36, 0.42, 0.50), (0.58, 0.66, 0.76), (0.48, 0.54, 0.64), 0.92, 0.24, stretch=35.0
    )
    mats["arm_cobalt"] = make_metal_mat(
        "Mat_Bras_Metal_Cobalt", (0.08, 0.28, 0.62), (0.14, 0.42, 0.85), (0.11, 0.35, 0.74), 0.65, 0.28
    )
    mats["arm_teal"] = make_metal_mat(
        "Mat_Bras_Metal_Cyan", (0.06, 0.42, 0.50), (0.12, 0.58, 0.68), (0.09, 0.50, 0.58), 0.60, 0.30
    )
    mats["yellow"] = make_metal_mat(
        "Mat_Accent_Jaune", (0.76, 0.52, 0.0), (0.96, 0.74, 0.02), (0.92, 0.66, 0.0), 0.22, 0.32, bump_strength=0.03
    )

    # 3. Carton biseaute procedural (cannelures Wave + fibres Noise)
    m_cardboard = bpy.data.materials.new("Mat_Carton_Procedural")
    m_cardboard.use_nodes = True
    nt = m_cardboard.node_tree
    bsdf = nt.nodes["Principled BSDF"]
    set_bsdf_defaults(bsdf, (0.58, 0.40, 0.22), metallic=0.0, roughness=0.82)
    tc = nt.nodes.new("ShaderNodeTexCoord")
    wave = nt.nodes.new("ShaderNodeTexWave")
    wave.wave_type = "BANDS"
    wave.bands_direction = "X"
    wave.inputs["Scale"].default_value = 26.0
    wave.inputs["Distortion"].default_value = 1.6
    wave.inputs["Detail"].default_value = 3.0
    fibers = nt.nodes.new("ShaderNodeTexNoise")
    fibers.inputs["Scale"].default_value = 48.0
    fibers.inputs["Detail"].default_value = 7.0
    mix_tex = nt.nodes.new("ShaderNodeMix")
    mix_tex.data_type = "FLOAT"
    mix_tex.inputs["Factor"].default_value = 0.45
    cr_card = nt.nodes.new("ShaderNodeValToRGB")
    cr_card.color_ramp.elements[0].position = 0.2
    cr_card.color_ramp.elements[0].color = (0.44, 0.29, 0.14, 1.0)
    cr_card.color_ramp.elements[1].position = 0.85
    cr_card.color_ramp.elements[1].color = (0.68, 0.49, 0.28, 1.0)
    bmp_card = nt.nodes.new("ShaderNodeBump")
    bmp_card.inputs["Strength"].default_value = 0.14
    nt.links.new(tc.outputs["Object"], wave.inputs["Vector"])
    nt.links.new(tc.outputs["Object"], fibers.inputs["Vector"])
    nt.links.new(wave.outputs["Fac"], mix_tex.inputs["A"])
    nt.links.new(fibers.outputs["Fac"], mix_tex.inputs["B"])
    nt.links.new(mix_tex.outputs["Result"], cr_card.inputs["Fac"])
    nt.links.new(mix_tex.outputs["Result"], bmp_card.inputs["Height"])
    nt.links.new(cr_card.outputs["Color"], bsdf.inputs["Base Color"])
    nt.links.new(bmp_card.outputs["Normal"], bsdf.inputs["Normal"])
    mats["cardboard"] = m_cardboard

    # 4. Ruban cyan #57c8e2 + emission douce & cerveau hologramme cyan
    m_cyan = bpy.data.materials.new("Mat_Ruban_Cyan")
    m_cyan.use_nodes = True
    bsdf_c = m_cyan.node_tree.nodes["Principled BSDF"]
    set_bsdf_defaults(
        bsdf_c, (0.10, 0.68, 0.88), metallic=0.1, roughness=0.25,
        emission=(0.06, 0.72, 0.92), emission_strength=1.1
    )
    mats["cyan"] = m_cyan

    m_holo = bpy.data.materials.new("Mat_Cerveau_Hologramme")
    m_holo.use_nodes = True
    nt = m_holo.node_tree
    bsdf_h = nt.nodes["Principled BSDF"]
    set_bsdf_defaults(
        bsdf_h, (0.04, 0.74, 0.94), metallic=0.0, roughness=0.15,
        emission=(0.03, 0.78, 0.98), emission_strength=2.2, alpha=0.72
    )
    tc_h = nt.nodes.new("ShaderNodeTexCoord")
    scan = nt.nodes.new("ShaderNodeTexWave")
    scan.wave_type = "BANDS"
    scan.bands_direction = "Z"
    scan.inputs["Scale"].default_value = 18.0
    lw_node = nt.nodes.new("ShaderNodeLayerWeight")
    lw_node.inputs["Blend"].default_value = 0.45
    math_add = nt.nodes.new("ShaderNodeMath")
    math_add.operation = "MULTIPLY_ADD"
    math_add.inputs[1].default_value = 2.0
    math_add.inputs[2].default_value = 1.4
    nt.links.new(tc_h.outputs["Object"], scan.inputs["Vector"])
    nt.links.new(lw_node.outputs["Facing"], math_add.inputs[0])
    nt.links.new(math_add.outputs["Value"], bsdf_h.inputs["Emission Strength"])
    mats["hologram"] = m_holo

    m_holo_gold = bpy.data.materials.new("Mat_Hologramme_Or")
    m_holo_gold.use_nodes = True
    set_bsdf_defaults(
        m_holo_gold.node_tree.nodes["Principled BSDF"],
        (0.96, 0.74, 0.0), metallic=0.1, roughness=0.2,
        emission=(0.96, 0.72, 0.0), emission_strength=1.8, alpha=0.88
    )
    mats["holo_gold"] = m_holo_gold

    return mats


def build_floor(mats):
    # Dalle béton patiné + liserés de sécurité jaune & cyan
    make_box("Sol_Beton_Principal", (0.0, 0.0, -0.22), (11.5, 8.2, 0.44), mats["concrete"], bevel=0.03)
    make_box("Liseret_Jaune_Avant", (0.0, -2.15, 0.015), (7.6, 0.07, 0.02), mats["yellow"], bevel=0.004)
    make_box("Liseret_Jaune_Arriere", (0.0, 2.15, 0.015), (7.6, 0.07, 0.02), mats["yellow"], bevel=0.004)
    make_box("Liseret_Cyan_Centre", (0.0, 0.0, 0.012), (7.6, 0.06, 0.015), mats["cyan"], bevel=0.003)


def build_conveyor(mats):
    # (a) Tronçon de convoyeur à rouleaux centré sur Y = -0.35
    cy = -0.35
    rail_len = 6.8
    # Pieds de support + platines sol
    for sx in (-2.7, 0.0, 2.7):
        for sy in (cy - 0.68, cy + 0.68):
            make_box(f"Convoyeur_Pied_{sx}_{sy}", (sx, sy, 0.34), (0.14, 0.14, 0.68), mats["steel_dark"], bevel=0.01)
            make_box(f"Convoyeur_Platine_{sx}_{sy}", (sx, sy, 0.02), (0.28, 0.28, 0.04), mats["steel_dark"], bevel=0.006)

    # Longerons latéraux + ruban cyan et accent jaune
    for side, sy in (("G", cy - 0.68), ("D", cy + 0.68)):
        make_box(f"Convoyeur_Longeron_{side}", (0.0, sy, 0.72), (rail_len, 0.10, 0.24), mats["steel_dark"], bevel=0.014)
        make_box(f"Convoyeur_Ruban_Cyan_{side}", (0.0, sy + (-0.055 if side == "G" else 0.055), 0.76), (rail_len - 0.1, 0.018, 0.045), mats["cyan"], bevel=0.004)
        make_box(f"Convoyeur_Accent_Jaune_{side}", (-2.2, sy + (-0.052 if side == "G" else 0.052), 0.67), (1.4, 0.016, 0.035), mats["yellow"], bevel=0.004)

    # Traverse inférieure + 18 rouleaux cylindriques métalliques brossés
    make_box("Convoyeur_Chassis_Base", (0.0, cy, 0.63), (rail_len - 0.15, 1.24, 0.06), mats["steel_dark"], bevel=0.01)
    roller_count = 18
    for i in range(roller_count):
        rx = -3.05 + i * (6.1 / (roller_count - 1))
        make_cylinder(
            f"Convoyeur_Rouleau_{i:02d}",
            (rx, cy, 0.78),
            radius=0.072,
            depth=1.22,
            mat=mats["roller_chrome"],
            rot_deg=(90.0, 0.0, 0.0),
            vertices=20,
            bevel=0.006,
        )


def build_cartons(mats):
    # (b) 3 cartons biseautés avec texture carton procédurale et bande ruban
    specs = [
        ("Carton_01", (-2.05, -0.40, 1.15), (0.64, 0.56, 0.60), (0, 0, 8), mats["cyan"]),
        ("Carton_02", (0.05, -0.32, 1.20), (0.76, 0.64, 0.70), (0, 0, -5), mats["yellow"]),
        ("Carton_03", (2.15, -0.38, 1.13), (0.60, 0.54, 0.56), (0, 0, 14), mats["cyan"]),
    ]
    for name, loc, dim, rot, tape_mat in specs:
        make_box(name, loc, dim, mats["cardboard"], rot_deg=rot, bevel=0.025)
        # Ruban adhésif sur la face supérieure + rabat avant
        tape_loc = (loc[0], loc[1], loc[2] + dim[2] * 0.5 + 0.006)
        make_box(f"{name}_Ruban", tape_loc, (0.14, dim[1] * 0.96, 0.015), tape_mat, rot_deg=rot, bevel=0.004)


def build_robotic_arm(mats):
    # (c) Bras robotisé articulé simple posté à côté du convoyeur, pointant vers Carton_02
    bx, by = -0.35, 1.55
    make_box("Bras_Socle", (bx, by, 0.14), (0.96, 0.96, 0.28), mats["steel_dark"], bevel=0.025)
    make_cylinder("Bras_Embase_Jaune", (bx, by, 0.34), 0.38, 0.12, mats["yellow"], bevel=0.01)
    make_cylinder("Bras_Tourelle", (bx, by, 0.55), 0.30, 0.32, mats["arm_cobalt"], bevel=0.012)

    # Épaule pivotée vers le convoyeur
    p_shoulder = Vector((bx, by, 0.76))
    p_elbow = Vector((bx + 0.05, by - 0.65, 2.25))
    p_wrist = Vector((0.05, -0.10, 2.10))

    def connect_segment(name, p1, p2, dim_xy, mat):
        vec = p2 - p1
        mid = (p1 + p2) * 0.5
        rot_quat = vec.normalized().to_track_quat("Z", "Y")
        obj = make_box(name, tuple(mid), (dim_xy[0], dim_xy[1], vec.length), mat, bevel=0.02)
        obj.rotation_euler = rot_quat.to_euler()
        return obj

    connect_segment("Bras_Segment_Inferieur", p_shoulder, p_elbow, (0.24, 0.28), mats["arm_cobalt"])
    connect_segment("Bras_Segment_Superieur", p_elbow, p_wrist, (0.19, 0.22), mats["arm_teal"])

    # Articulations cylindriques (axe X) + capuchons jaunes
    for idx, pt in enumerate((p_shoulder, p_elbow, p_wrist)):
        make_cylinder(f"Bras_Articulation_{idx}", tuple(pt), 0.17 - idx * 0.025, 0.34 - idx * 0.04, mats["steel_dark"], rot_deg=(0, 90, 0), bevel=0.01)
        make_cylinder(f"Bras_Axe_Jaune_{idx}", (pt.x + (0.18 - idx * 0.02), pt.y, pt.z), 0.10, 0.04, mats["yellow"], rot_deg=(0, 90, 0), bevel=0.005)

    # Poignet vertical + pince double mâchoire au-dessus du carton central
    p_head = Vector((p_wrist.x, p_wrist.y, 1.72))
    connect_segment("Bras_Poignet", p_wrist, p_head, (0.12, 0.12), mats["steel_dark"])
    make_box("Bras_Pince_Base", (p_head.x, p_head.y, p_head.z), (0.34, 0.16, 0.08), mats["steel_dark"], bevel=0.01)
    make_box("Bras_Pince_Doigt_G", (p_head.x - 0.14, p_head.y, p_head.z - 0.11), (0.05, 0.12, 0.18), mats["yellow"], bevel=0.006)
    make_box("Bras_Pince_Doigt_D", (p_head.x + 0.14, p_head.y, p_head.z - 0.11), (0.05, 0.12, 0.18), mats["yellow"], bevel=0.006)


def build_brain_hologram(mats):
    # (d) Cerveau hologramme (volume émissif cyan) sur émetteur latéral droit
    hx, hy = 2.45, 1.55
    make_cylinder("Holo_Socle_Externe", (hx, hy, 0.10), 0.74, 0.20, mats["steel_dark"], vertices=32, bevel=0.015)
    make_cylinder("Holo_Emetteur_Anneau", (hx, hy, 0.22), 0.56, 0.06, mats["cyan"], vertices=32, bevel=0.006)

    # Deux hémisphères subdivisés formant le volume du cerveau
    for side, ox in (("Gauche", -0.22), ("Droit", 0.22)):
        bpy.ops.mesh.primitive_uv_sphere_add(segments=28, ring_count=18, radius=0.44, location=(hx + ox, hy, 1.48))
        hemi = bpy.context.active_object
        hemi.name = f"Cerveau_Hemisphere_{side}"
        hemi.scale = (0.72, 1.05, 0.82)
        bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
        sub = hemi.modifiers.new(name="Smooth", type="SUBSURF")
        sub.levels = 1
        hemi.data.materials.append(mats["hologram"])

    # Plis neuraux (tores fins) + anneaux orbitaux
    for idx, (tz, rx, tilt) in enumerate(((1.56, 0.46, 18), (1.36, 0.42, -22))):
        bpy.ops.mesh.primitive_torus_add(
            major_radius=rx, minor_radius=0.024, major_segments=32, minor_segments=12,
            location=(hx, hy, tz), rotation=(math.radians(tilt), math.radians(idx * 15 - 8), 0)
        )
        fold = bpy.context.active_object
        fold.name = f"Cerveau_Anneau_{idx}"
        fold.data.materials.append(mats["cyan"] if idx == 0 else mats["holo_gold"])

    # Halo orbital extérieur
    bpy.ops.mesh.primitive_torus_add(
        major_radius=0.78, minor_radius=0.016, major_segments=48, minor_segments=10,
        location=(hx, hy, 1.44), rotation=(math.radians(14), math.radians(-16), 0)
    )
    orbit = bpy.context.active_object
    orbit.name = "Cerveau_Orbite_Externe"
    orbit.data.materials.append(mats["holo_gold"])


def setup_lights_world_camera():
    scene = bpy.context.scene
    scene.render.engine = "BLENDER_EEVEE"
    scene.render.resolution_x = 1600
    scene.render.resolution_y = 1000
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = "PNG"

    # Fond sombre #0e1116 + léger volume atmosphérique
    world = bpy.data.worlds.new("World_Pilote")
    scene.world = world
    world.use_nodes = True
    nt = world.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputWorld")
    bg = nt.nodes.new("ShaderNodeBackground")
    # Convert #0e1116 sRGB -> linear approx (0.0044, 0.0056, 0.0086)
    bg.inputs["Color"].default_value = (0.0044, 0.0056, 0.0086, 1.0)
    bg.inputs["Strength"].default_value = 1.0
    vol = nt.nodes.new("ShaderNodeVolumeScatter")
    vol.inputs["Color"].default_value = (0.55, 0.82, 0.95, 1.0)
    vol.inputs["Density"].default_value = 0.010
    vol.inputs["Anisotropy"].default_value = 0.45
    nt.links.new(bg.outputs["Background"], out.inputs["Surface"])
    nt.links.new(vol.outputs["Volume"], out.inputs["Volume"])

    # EEVEE bloom/volumetric settings if exposed
    if hasattr(scene.eevee, "volumetric_tile_size"):
        scene.eevee.volumetric_tile_size = "4"
    if hasattr(scene.eevee, "taa_render_samples"):
        scene.eevee.taa_render_samples = 64

    # Cible commune au centre de la scène
    bpy.ops.object.empty_add(type="PLAIN_AXES", location=(0.25, 0.25, 1.05))
    target = bpy.context.active_object
    target.name = "Cam_Target"

    # 3 éclairages Area chauds / froids
    lights = [
        ("Area_Key_Froid_Cyan", (-5.5, -5.0, 6.2), 6.5, 420.0, (0.62, 0.88, 1.0)),
        ("Area_Fill_Chaud_Or", (6.2, -3.5, 4.8), 5.0, 320.0, (1.0, 0.82, 0.45)),
        ("Area_Rim_Contrejour", (0.5, 6.5, 5.5), 7.0, 260.0, (0.75, 0.86, 1.0)),
    ]
    for name, loc, size, energy, col in lights:
        ld = bpy.data.lights.new(name=name, type="AREA")
        ld.shape = "RECTANGLE"
        ld.size = size
        ld.size_y = size * 0.65
        ld.energy = energy
        ld.color = col
        lo = bpy.data.objects.new(name, ld)
        lo.location = loc
        scene.collection.objects.link(lo)
        trk = lo.constraints.new(type="TRACK_TO")
        trk.target = target
        trk.track_axis = "TRACK_NEGATIVE_Z"
        trk.up_axis = "UP_Y"

    # Lumière ponctuelle cyan douce au niveau du cerveau hologramme
    p_data = bpy.data.lights.new(name="Point_Holo_Cyan", type="POINT")
    p_data.energy = 65.0
    p_data.color = (0.34, 0.82, 0.94)
    p_data.shadow_soft_size = 0.6
    p_obj = bpy.data.objects.new("Point_Holo_Cyan", p_data)
    p_obj.location = (2.45, 1.55, 1.55)
    scene.collection.objects.link(p_obj)

    # Caméra orthographique isométrique ~30°
    cam_data = bpy.data.cameras.new("Cam_Iso")
    cam_data.type = "ORTHO"
    cam_data.ortho_scale = 11.4
    cam_data.clip_start = 0.1
    cam_data.clip_end = 100.0
    cam_obj = bpy.data.objects.new("Cam_Iso", cam_data)
    # Elev ~30° (atan(4.9 / sqrt(7^2 + 7^2)) = ~26.3°..30°), posée à iso diagonale
    cam_obj.location = (7.2, -7.2, 5.9)
    scene.collection.objects.link(cam_obj)
    trk_cam = cam_obj.constraints.new(type="TRACK_TO")
    trk_cam.target = target
    trk_cam.track_axis = "TRACK_NEGATIVE_Z"
    trk_cam.up_axis = "UP_Y"
    scene.camera = cam_obj


def prepare_materials_for_glb(mats):
    # Remplace les liens proceduraux Base Color / Roughness par leurs valeurs par defaut calibrees
    # afin que l'export glTF (.glb) conserve exactement les teintes et la rugosite dans Three.js
    # sans aucune texture image externe.
    for mat in mats.values():
        if not mat.use_nodes:
            continue
        nt = mat.node_tree
        bsdf = nt.nodes.get("Principled BSDF")
        if not bsdf:
            continue
        for sock_name in ("Base Color", "Roughness", "Normal", "Emission Strength"):
            sock = bsdf.inputs.get(sock_name)
            if sock and sock.is_linked:
                for link in list(sock.links):
                    nt.links.remove(link)


def main():
    PILOTE_DIR.mkdir(parents=True, exist_ok=True)
    clear_scene()
    mats = build_materials()
    build_floor(mats)
    build_conveyor(mats)
    build_cartons(mats)
    build_robotic_arm(mats)
    build_brain_hologram(mats)
    setup_lights_world_camera()

    # 1. Rendu preview 1600x1000 avec materiaux proceduraux complets + volume
    bpy.context.scene.render.filepath = str(PNG_OUT)
    bpy.ops.render.render(write_still=True)

    # 2. Export .glb propre pour Three.js (applies modifiers, keeps calibrated PBR & emission)
    prepare_materials_for_glb(mats)
    bpy.ops.object.select_all(action="SELECT")
    bpy.ops.export_scene.gltf(
        filepath=str(GLB_OUT),
        export_format="GLB",
        export_apply=True,
        export_lights=False,
        export_cameras=True,
        export_yup=True,
    )


if __name__ == "__main__":
    main()
