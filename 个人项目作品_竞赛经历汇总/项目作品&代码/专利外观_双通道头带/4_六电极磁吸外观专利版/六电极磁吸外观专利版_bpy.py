# -*- coding: utf-8 -*-
# 六电极磁吸连接头环：外观专利建模脚本（无文字标注）
# Blender 5.x；脚本以米为单位。运行后保存为独立 blend，并输出七视图 PNG。
import bpy, math, os
from mathutils import Vector
OUT=r'C:\Users\18244\Desktop\非侵入式脑机接口\专利外观_双通道头带\六电极磁吸外观专利版'
os.makedirs(OUT,exist_ok=True)
# 清空场景，生成独立模型
bpy.ops.object.select_all(action='SELECT'); bpy.ops.object.delete(use_global=False)
def material(n,c,metal=0,rough=.3):
 m=bpy.data.materials.new(n); m.diffuse_color=(*c,1); m.use_nodes=True; p=m.node_tree.nodes['Principled BSDF']; p.inputs['Base Color'].default_value=(*c,1); p.inputs['Metallic'].default_value=metal; p.inputs['Roughness'].default_value=rough; return m
body=material('雾银外壳',(.72,.76,.80),.35,.25); liner=material('深灰亲肤衬垫',(.18,.20,.22),0,.48); metal=material('金属触点',(.78,.80,.82),.85,.2); black=material('光学黑窗',(.015,.02,.025),.25,.15); recess=material('磁环凹槽',(.25,.28,.30),.6,.3)
def ball(n,loc,sc,ma):
 bpy.ops.mesh.primitive_uv_sphere_add(segments=48,ring_count=24,location=loc); o=bpy.context.object; o.name=n; o.scale=sc; bpy.ops.object.transform_apply(location=False,rotation=False,scale=True); o.data.materials.append(ma); bpy.ops.object.shade_smooth(); return o
def path(n,pts,r,ma):
 c=bpy.data.curves.new(n,'CURVE'); c.dimensions='3D'; c.bevel_depth=r; c.bevel_resolution=5; s=c.splines.new('POLY'); s.points.add(len(pts)-1)
 for p,v in zip(s.points,pts): p.co=(*v,1)
 o=bpy.data.objects.new(n,c); bpy.context.collection.objects.link(o); o.data.materials.append(ma)
# 圆润封闭头环，前额位于 -Y
pts=[]
for i in range(201):
 a=2*math.pi*i/200; pts.append((.082*math.cos(a),.055*math.sin(a),.035+.006*max(0,-math.sin(a))))
path('连续圆润头环',pts,.009,body)
front=[(-.075+.15*i/100,-.025,.045+.004*math.sin(math.pi*i/100)) for i in range(101)]
path('前额宽幅饰面',front,.014,body); path('内侧缓冲衬垫',[(x,y+.006,z-.012) for x,y,z in front],.006,liner)
# 六个均匀、镜像排列的电极：Fp1、F3/P3、REF、GND、F4/P4、Fp2；PPG在REF/GND之间
for label,x in [('Fp1',-.060),('F3_P3',-.036),('REF',-.014),('GND',.014),('F4_P4',.036),('Fp2',.060)]:
 z=.047+.003*(1-(x/.07)**2); ball('电极环座_'+label,(x,-.031,z),(.007,.003,.007),liner); ball('圆形金属电极_'+label,(x,-.034,z),(.005,.002,.005),metal)
# 中央 PPG 黑色窗口，避免与 REF/GND 接触点重叠
def rounded_box(n,loc,dim,ma,bevel):
 bpy.ops.mesh.primitive_cube_add(size=1,location=loc); o=bpy.context.object; o.name=n; o.dimensions=dim; bpy.ops.object.transform_apply(location=False,rotation=False,scale=True); o.data.materials.append(ma); b=o.modifiers.new('圆角','BEVEL'); b.width=bevel; b.segments=5; o.modifiers.new('法线','WEIGHTED_NORMAL'); return o
rounded_box('中央PPG窗框',(0,-.031,.055),(.013,.003,.008),body,.0025); rounded_box('中央PPG光学黑窗',(0,-.033,.055),(.008,.001,.0045),black,.0015)
for x in (-.002,.002): ball('PPG光学微窗',(x,-.034,.055),(.0007,.0004,.0007),metal)
# 后侧磁吸式电连接模块：环形凹槽内设置 3 个圆形 Pogo Pin，外观图不加文字
cx,cy,cz=0,.092,.035
ball('磁吸模块外壳',(cx,cy,cz),(.018,.006,.018),body); ball('磁吸环形凹槽',(cx,cy-.004,cz),(.013,.003,.013),recess); ball('凹槽内圈',(cx,cy-.006,cz),(.0095,.002,.0095),liner)
for x in (-.0055,0,.0055): ball('圆形PogoPin',(x,cy-.008,cz),(.002,.0015,.002),metal)
# 渲染背景、相机和灯光
world=bpy.context.scene.world; world.color=(.8,.8,.8)
def aim(o,t): o.rotation_euler=(Vector(t)-o.location).to_track_quat('-Z','Y').to_euler()
def area(n,loc,power,size):
 bpy.ops.object.light_add(type='AREA',location=loc); o=bpy.context.object; o.name=n; o.data.energy=power; o.data.shape='DISK'; o.data.size=size; aim(o,(0,0,.035))
area('柔光主灯',(.05,-.20,.22),28,.16); area('轮廓灯',(-.18,.08,.12),18,.12); area('顶光',(.12,.12,.20),22,.14)
scene=bpy.context.scene; scene.render.engine='CYCLES'; scene.cycles.samples=32; scene.render.resolution_x=1400; scene.render.resolution_y=1000; scene.view_settings.view_transform='AgX'; scene.render.image_settings.file_format='PNG'
views=[('01_主视图',(0,-.34,.09),(0,0,.035),'ORTHO'),('02_后视图',(0,.34,.09),(0,0,.035),'ORTHO'),('03_左视图',(-.34,0,.09),(0,0,.035),'ORTHO'),('04_右视图',(.34,0,.09),(0,0,.035),'ORTHO'),('05_俯视图',(0,0,.40),(0,0,.035),'ORTHO'),('06_仰视图',(0,0,-.34),(0,0,.035),'ORTHO'),('07_立体图',(-.22,-.28,.20),(0,0,.035),'PERSP')]
for name,loc,target,typ in views:
 bpy.ops.object.camera_add(location=loc); cam=bpy.context.object; cam.name='相机_'+name; aim(cam,target); cam.data.type=typ; cam.data.ortho_scale=.255 if typ=='ORTHO' else cam.data.ortho_scale; cam.data.lens=55; scene.camera=cam; scene.render.filepath=os.path.join(OUT,name+'.png'); bpy.ops.render.render(write_still=True); bpy.data.objects.remove(cam,do_unlink=True)
bpy.ops.object.camera_add(location=(-.22,-.28,.20)); cam=bpy.context.object; aim(cam,(0,0,.035)); cam.data.lens=55; scene.camera=cam; bpy.ops.wm.save_as_mainfile(filepath=os.path.join(OUT,'六电极磁吸头环_外观专利.blend')); print('完成：',OUT)
