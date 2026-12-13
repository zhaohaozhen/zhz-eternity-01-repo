"""Upgrade the supplied frontal dual-channel EEG/PPG headband model in Blender 5.x.
Run with: blender --background input.blend --python this_script.py
Saves an optimized .blend plus seven PNG views in the user's specified folder.
All geometry path dimensions are millimetres; model units are metres.
"""
import bpy, math, os
from mathutils import Vector

SOURCE_DIR = r"C:\Users\18244\Desktop\专利外观_双通道头带"
OUT_DIR = os.path.join(SOURCE_DIR, "优化版")
BLEND_OUT = os.path.join(OUT_DIR, "额部双通道采集头带_优化版.blend")
S = 0.001
def m(v): return v*S

def clear_geom():
    # Preserve the opened document's original file on disk; replace only scene objects in this new save.
    for obj in list(bpy.context.scene.objects):
        bpy.data.objects.remove(obj, do_unlink=True)
    for coll in list(bpy.data.collections):
        if coll.name != bpy.context.scene.collection.name:
            bpy.data.collections.remove(coll)

clear_geom()
scene=bpy.context.scene
model=bpy.data.collections.new("优化头带｜连续壳体与嵌入式传感器")
scene.collection.children.link(model)
rig=bpy.data.collections.new("专利视图相机与柔光")
scene.collection.children.link(rig)

def link(obj, coll=model):
    for c in list(obj.users_collection): c.objects.unlink(obj)
    coll.objects.link(obj)
    return obj

# Matte, restrained materials keep the shape legible in shaded views and in grayscale.
def material(name, color, metallic=0.0, rough=0.36):
    mat=bpy.data.materials.new(name); mat.diffuse_color=(*color,1)
    mat.use_nodes=True; bsdf=mat.node_tree.nodes.get("Principled BSDF")
    bsdf.inputs["Base Color"].default_value=(*color,1)
    bsdf.inputs["Metallic"].default_value=metallic
    bsdf.inputs["Roughness"].default_value=rough
    return mat

shell=material("主壳｜石墨蓝灰哑光",(0.022,0.034,0.041),0.10,0.34)
fascia=material("饰面｜雾银灰",(0.24,0.28,0.30),0.24,0.30)
silicone=material("接触垫｜深灰软胶",(0.085,0.105,0.115),0.0,0.48)
electrode=material("EEG电极｜导电石墨",(0.012,0.017,0.020),0.08,0.32)
glass=material("PPG窗口｜烟黑玻璃",(0.004,0.008,0.011),0.18,0.16)
textile=material("后部弹性带｜深灰织物",(0.045,0.055,0.06),0.0,0.73)

# Create a softly squared swept ribbon. Cross-section is wide in Z and shallow through the head.
def sweep(name, pts_mm, half_height, half_depth, mat, exponent=3.2, sides=16):
    pts=[Vector(tuple(m(v) for v in p)) for p in pts_mm]
    verts=[]; faces=[]
    for i,p in enumerate(pts):
        tangent=(pts[min(i+1,len(pts)-1)]-pts[max(i-1,0)]).normalized()
        normal=Vector((-tangent.y,tangent.x,0)).normalized()
        for j in range(sides):
            a=2*math.pi*j/sides
            c,sn=math.cos(a),math.sin(a)
            # Superellipse produces a smooth slab with fuller faces and rounded margins.
            u=math.copysign(abs(c)**(2.0/exponent),c)*m(half_depth)
            v=math.copysign(abs(sn)**(2.0/exponent),sn)*m(half_height)
            q=p+normal*u+Vector((0,0,v)); verts.append(tuple(q))
    for i in range(len(pts)-1):
        for j in range(sides):
            a=i*sides+j; b=i*sides+(j+1)%sides
            faces.append((a,b,b+sides,a+sides))
    faces.extend([tuple(range(sides-1,-1,-1)),tuple((len(pts)-1)*sides+j for j in range(sides))])
    mesh=bpy.data.meshes.new(name+"网格"); mesh.from_pydata(verts,[],faces); mesh.update()
    obj=bpy.data.objects.new(name,mesh); model.objects.link(obj); obj.data.materials.append(mat)
    for p in mesh.polygons: p.use_smooth=True
    bevel=obj.modifiers.new("圆润模边",'BEVEL'); bevel.width=m(1.1); bevel.segments=3
    bevel.affect='EDGES' if hasattr(bevel,'affect') else getattr(bevel,'affect','EDGES')
    return obj

def uv(name, loc_mm, scale_mm, mat, seg=40, rings=24):
    bpy.ops.mesh.primitive_uv_sphere_add(segments=seg, ring_count=rings, radius=1,location=tuple(m(v) for v in loc_mm))
    o=bpy.context.object; o.name=name; o.scale=tuple(m(v) for v in scale_mm)
    bpy.ops.object.transform_apply(location=False,rotation=False,scale=True)
    for p in o.data.polygons:p.use_smooth=True
    o.data.materials.append(mat); return link(o)

def cube(name, loc_mm, dims_mm, mat, radius=2.0):
    bpy.ops.mesh.primitive_cube_add(size=1,location=tuple(m(v) for v in loc_mm))
    o=bpy.context.object; o.name=name; o.dimensions=tuple(m(v) for v in dims_mm)
    bpy.ops.object.transform_apply(location=False,rotation=False,scale=True)
    b=o.modifiers.new("连续圆角",'BEVEL'); b.width=m(radius); b.segments=5
    o.modifiers.new("法线平滑",'WEIGHTED_NORMAL'); o.data.materials.append(mat)
    return link(o)

def disc_y(name, loc_mm, radius_mm, depth_mm, mat, verts=64):
    bpy.ops.mesh.primitive_cylinder_add(vertices=verts,radius=m(radius_mm),depth=m(depth_mm),
        location=tuple(m(v) for v in loc_mm),rotation=(math.pi/2,0,0))
    o=bpy.context.object; o.name=name
    b=o.modifiers.new("倒圆边",'BEVEL'); b.width=m(min(1.2,depth_mm*.22)); b.segments=3
    o.modifiers.new("法线平滑",'WEIGHTED_NORMAL'); o.data.materials.append(mat)
    for p in o.data.polygons:p.use_smooth=True
    return link(o)

# Front shell: a broad, uninterrupted, softly rectangular arch; front-to-back depth is modest.
front=[]
for i in range(49):
    t=-1+2*i/48
    front.append((84*t, -16+11*t*t, 61+11*(1-t*t)))
sweep("01 前额流线一体壳带",front,10.5,5.2,shell,3.5,20)
# Fine inset perimeter line that follows the front lower edge; restrained, not a light strip.
line=[]
for i in range(45):
    t=-.96+1.92*i/44
    line.append((84*t,-21+11*t*t,54+11*(1-t*t)))
sweep("02 前缘雾银细饰线",line,0.55,0.45,fascia,2.4,12)
# Side arms are broad tapered bands instead of round rods. Both start inside the shell and overlap it.
for s,side in [(-1,"左"),(1,"右")]:
    pts=[(s*74,-8,62),(s*82,5,58),(s*86,26,51),(s*83,49,44),(s*77,72,39),(s*70,88,37)]
    sweep(f"03 {side}侧弧形连接臂",pts,5.2,3.2,shell,3.0,16)
    # Slim silver accent along outer arm, ending before the adjuster.
    acc=[(s*80,9,62),(s*83,27,56),(s*80,48,49),(s*75,67,44)]
    sweep(f"04 {side}臂外侧短饰线",acc,.45,.5,fascia,2.5,12)
    # Hinge/adjuster is a compact integrated cuff at the rear arm termination.
    cube(f"05 {side}后端调节套",(s*70,87,37),(13,9,8),silicone,3.2)
# Broad low-profile textile rear bridge with overlapping molded end fittings.
rear=[]
for i in range(31):
    t=-1+2*i/30
    rear.append((70*t, 88+16*(1-t*t), 36.8+1.3*(1-t*t)))
sweep("06 后部柔性织带",rear,5.0,1.9,textile,2.7,16)
for s,side in [(-1,"左"),(1,"右")]:
    cube(f"07 {side}后带压扣",(s*61,92,37),(13,6,8),silicone,3.0)
# Small central rear sizing slider, seated on the strap (no floating parts).
cube("08 后带长度调节扣",(0,103,37),(20,5,7),fascia,2.5)
cube("09 调节扣内槽",(0,99.9,37),(10,1.2,3),shell,1.2)

# Sensor bases are set on the inner side of the broad shell and overlap it physically.
# Their support pads make the signal contact elements visibly integrated, not detached.
for x,side in [(-40,"左 EEG / Fp1"),(40,"右 EEG / Fp2")]:
    zc=61+11*(1-(x/84)**2)
    base_z=zc-8.7
    uv(f"10 {side}浮动座软胶环",(x,-5.7,base_z),(10.2,5.4,8.0),silicone)
    # Short integrated web links lower electrode module to the inner shell edge.
    uv(f"11 {side}电极颈座",(x,-0.4,base_z-4.0),(6.2,4.6,4.2),shell)
    disc_y(f"12 {side}双通道干电极",(x,3.3,base_z-5.5),5.6,3.4,electrode)
    disc_y(f"13 {side}电极外圈",(x,1.3,base_z-5.5),7.0,1.3,fascia)
# Central PPG pod is a flush, softly oval housing on the same inner sensor plane.
uv("14 中央PPG嵌入式传感座",(0,-4.6,57.0),(12.2,5.5,10.5),silicone)
disc_y("15 PPG遮光环",(0,1.2,57.0),8.3,3.0,electrode)
disc_y("16 PPG烟黑光学窗",(0,3.0,57.0),6.2,1.4,glass)
# Two tiny optical apertures sit behind the single dark window surface.
for dx in (-2.25,2.25):
    uv(f"17 PPG发射接收微窗 {dx:+.2f}",(dx,3.85,57.0),(.55,.18,.68),fascia,24,16)
# Reference/common-mode contact is bridged to the central lower shell edge.
cube("18 中央参考电极连接颈",(0,-1.0,47.0),(5.0,4.0,14.0),silicone,2.0)
disc_y("19 中央参考接触点",(0,2.0,40.8),3.3,2.4,electrode,40)

# A shallow, clean front faceplate emphasizes a recognizable center-to-wing silhouette.
# Two separate short facets avoid a bright continuous band or brand-like light strip.
for s,side in [(-1,"左"),(1,"右")]:
    pts=[]
    for t in (.18,.38,.58,.78,.92):
        x=s*84*t; pts.append((x,-21+11*t*t,66+11*(1-t*t)))
    sweep(f"20 {side}上缘短面板刻线",pts,.38,.42,fascia,2.6,12)

# -------- Camera, lighting, and consistent close framing --------
# Remove stale camera/light datablocks via object removal already done.
world=scene.world or bpy.data.worlds.new("洁白背景")
scene.world=world; world.use_nodes=True
bg=world.node_tree.nodes.get("Background")
bg.inputs["Color"].default_value=(1,1,1,1); bg.inputs["Strength"].default_value=2.2
scene.render.film_transparent=False
engine_ids=set(bpy.types.RenderSettings.bl_rna.properties['engine'].enum_items.keys())
scene.render.engine='BLENDER_EEVEE_NEXT' if 'BLENDER_EEVEE_NEXT' in engine_ids else 'BLENDER_EEVEE'
if hasattr(scene,'eevee'):
    scene.eevee.taa_render_samples=96
scene.render.resolution_x=1800; scene.render.resolution_y=1350; scene.render.resolution_percentage=100
scene.render.image_settings.file_format='PNG'; scene.render.image_settings.color_mode='RGB'; scene.render.image_settings.color_depth='8'
scene.view_settings.view_transform='AgX'; scene.view_settings.look='AgX - Medium High Contrast'; scene.view_settings.exposure=-0.2; scene.view_settings.gamma=1.0
# Ambient occlusion settings differ across Blender releases; use supported properties only.
if hasattr(scene, 'eevee') and hasattr(scene.eevee,'use_gtao'):
    scene.eevee.use_gtao=True; scene.eevee.gtao_distance=.045; scene.eevee.gtao_factor=1.15

def area(name, xyz, watts, size):
    d=bpy.data.lights.new(name,'AREA'); d.energy=watts; d.shape='DISK'; d.size=m(size)
    o=bpy.data.objects.new(name,d); rig.objects.link(o); o.location=tuple(m(v) for v in xyz)
    o.rotation_euler=(Vector((0,0,m(58)))-o.location).to_track_quat('-Z','Y').to_euler()
area("主柔光",(-220,-260,245),6,210)
area("正面补光",(210,-190,115),4,190)
area("后缘轮廓光",(0,200,185),5,160)

def cam(name, loc, target, scale):
    d=bpy.data.cameras.new(name); o=bpy.data.objects.new(name,d); rig.objects.link(o)
    o.location=tuple(m(v) for v in loc)
    o.rotation_euler=(Vector(tuple(m(v) for v in target))-o.location).to_track_quat('-Z','Y').to_euler()
    d.type='ORTHO'; d.ortho_scale=m(scale); return o

views=[
    ("01_主视图",(0,-420,58),(0,25,58),225),
    ("02_后视图",(0,420,58),(0,25,58),225),
    ("03_左视图",(-430,24,58),(0,24,58),225),
    ("04_右视图",(430,24,58),(0,24,58),225),
    ("05_俯视图",(0,15,430),(0,40,46),235),
    ("06_仰视图",(0,15,-330),(0,40,46),235),
    ("07_立体图",(340,-390,265),(0,30,57),255),
]
os.makedirs(OUT_DIR,exist_ok=True)
for name,loc,target,scale in views:
    camera=cam("相机_"+name,loc,target,scale); scene.camera=camera
    scene.render.filepath=os.path.join(OUT_DIR,name+"_优化版.png")
    bpy.ops.render.render(write_still=True)
scene.camera=next(o for o in rig.objects if o.name=="相机_07_立体图")
scene.render.filepath=os.path.join(OUT_DIR,"07_立体图_优化版.png")
# Save with a descriptive file name so the original file and .blend1 backup remain untouched.
bpy.ops.wm.save_as_mainfile(filepath=BLEND_OUT, check_existing=False)
print("OPTIMIZED_OUTPUT",OUT_DIR)







