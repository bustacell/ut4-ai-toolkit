"""Original procedural preview renderer for layout JSON. No UE assets required."""
import math
from pathlib import Path
import numpy as np
import moderngl as gl
from PIL import Image

VERT = """#version 330
uniform mat4 vp;
uniform float time, build;
in vec3 p,n,origin;
in vec2 uv;
in float material,phase;
out vec3 pos,N;
out vec2 st;
flat out int mat;
void main(){
    float t=smoothstep(phase,phase+0.125,build);
    pos=origin+(p-origin)*t;
    N=n; st=uv; mat=int(material);
    if(mat>=10){
        float a=time*1.65;
        mat2 r=mat2(cos(a),sin(a),-sin(a),cos(a));
        pos.xy=origin.xy+r*(pos.xy-origin.xy);
        N.xy=r*N.xy;
        pos.z+=sin(time*2.7+origin.x*.01)*9.;
    }
    pos.z+=(1.-t)*520.;
    gl_Position=vp*vec4(pos,1.);
    if(t<.001)gl_Position=vec4(0.,0.,-2.,1.);
}"""
FRAG = """#version 330
uniform vec3 eye;
uniform sampler2D artwork;
uniform float time;
in vec3 pos,N;
in vec2 st;
flat in int mat;
out vec4 frag;
float sat(float v){return clamp(v,0.,1.);}
float hash(vec2 p){return fract(sin(dot(mod(p,1000.),vec2(12.32,34.87)))*672.23);}
float line(float d,float w){return 1.-smoothstep(w,w+max(fwidth(d),.15),abs(d));}
vec3 light(vec3 p,vec3 col,float range,vec3 V){
    vec3 L=p-pos;
    float d=length(L);L/=max(1.,d);
    vec3 H=normalize(L+V);
    float diffuse=max(0.,dot(N,L));
    float spec=pow(max(0.,dot(N,H)),36.);
    float att=pow(sat(1.-d/range),2.);
    return col*att*(diffuse+spec*1.15);
}
void main(){
    vec3 V=normalize(eye-pos);
    float dist=length(eye-pos);
    vec3 ice=vec3(.11,.72,1.35),sun=vec3(1.48,.46,.092);
    vec3 accent=pos.x<0.?ice:sun;
    vec3 albedo=vec3(.17,.24,.31);
    if(mat==0)albedo=vec3(.25,.33,.39);
    if(mat==1)albedo=vec3(.088,.125,.18);
    if(mat==2)albedo=vec3(.25,.31,.38);
    if(mat==3)albedo=vec3(.36,.44,.49);
    if(mat==4)albedo=vec3(.07,.105,.15);
    if(mat==8)albedo=vec3(.62,.10,.045);
    if(mat==9)albedo=vec3(.034,.27,.68);
    vec2 grid=mat==0?vec2(250.,275.):vec2(180.,210.);
    vec2 cell=mod(st,grid); vec2 q=min(cell,grid-cell);
    float edge=min(q.x,q.y);
    float ao=1.-.6*line(edge,1.4);
    ao*=1.-.23*line(edge-6.,.6);
    ao*=.89+.19*hash(floor(st/grid));
    ao*=1.-.7*line(length(q-vec2(12.)),2.2);
    if(mat==4)ao*=.54+.46*smoothstep(0.,3.,abs(mod(st.x,20.)-10.));
    float stripes=line(q.x-21.,1.4)*step(45.,q.y)*step(mod(st.y+st.x*.45,24.),14.);
    if(mat!=0)albedo+=vec3(.08)*stripes;
    vec3 lit=vec3(.25,.31,.41)*(.75+.25*N.z);
    lit+=light(vec3(0,0,990),vec3(.34,.85,1.25),2400.,V);
    lit+=light(vec3(0,0,1650),vec3(.9,.65,.3),2100.,V);
    vec2 s=sign(pos.xy);
    lit+=light(vec3(s*vec2(1750,840),780.),accent*2.1,1710.,V);
    lit+=light(vec3(s*vec2(2310,1480),1200.),accent*1.55,1900.,V);
    lit+=light(vec3(s*vec2(840,1740),1020.),vec3(.84,.9,1.1),1620.,V);
    float fres=pow(1.-sat(dot(V,N)),4.);
    vec3 c=albedo*lit*ao+.055*fres*accent;
    if(N.z>.9 && abs(pos.z)<5.){
        float d=length(pos.xy);
        c+=ice*.21*exp(-abs(d-650.)/34.);
        float r=length(max(abs(abs(pos.xy)-vec2(1280,720))-vec2(208,290),0.));
        c*=.42+.58*smoothstep(0.,185.,r);
        if(d>440.&&d<546.){
          float tick=smoothstep(.87,.91,cos(atan(pos.y,pos.x)*48.));
          c+=ice*.4*tick*line(d-520.,9.);
        }
        c+=vec3(.24,.28,.31)*line(abs(pos.y)-445.,3.)*step(780.,abs(pos.x));
    }
    if(mat==-2 && N.y<-.8){
        vec3 mark=texture(artwork,clamp(vec2(st.y,100.-st.x)/100.,0.,1.)).rgb;
        c=pow(mark,vec3(2.2))*.69+.018;
    }
    if(mat==-1)c=vec3(.77,.78,.8);
    if(mat==5)c=ice*3.1;
    if(mat==6)c=sun*3.;
    if(mat==7)c=vec3(2.3,2.7,3.2);
    if(mat>=10){
       vec3 glow=mat==10?vec3(.10,1.,.51):(mat==11?vec3(1.,.28,.05):vec3(.18,.7,1.));
       c=glow*(.42+1.6*abs(dot(N,normalize(vec3(.4,.55,.72))))+2.*fres);
    }
    if(mat==11){
        float scan=.5+.5*sin(pos.z*.45-time*4.);
        c*=.64+.42*scan;
        c+=vec3(.97,.64,.2)*pow(fres,.5);
    }
    if(mat<5 && pos.z>300. && pos.z<1600.)c+=.07*accent*pow(1.-sat(abs(pos.z-1100.)/800.),3.);
    c=mix(c,vec3(.035,.076,.133),smoothstep(1000.,10500.,dist)*.52);
    frag=vec4(c,1.);
}"""
POST = """#version 330
uniform sampler2D image;
out vec4 frag;
in vec2 coord;
void main(){
    vec2 uv=coord;
    vec3 c=textureLod(image,uv,0.).rgb;
    vec3 bloom=vec3(0.);
    for(int i=1;i<=6;++i){
        vec3 s=textureLod(image,uv,float(i)).rgb;
        bloom+=max(s-vec3(.25),vec3(0.))*.115;
    }
    c+=bloom;
    c*=1.-.28*dot(uv-.5,uv-.5);
    c=(c*(2.51*c+.03))/(c*(2.43*c+.59)+.14);
    c=pow(max(c,vec3(0.)),vec3(.5));
    frag=vec4(c,1.);
}"""
QUAD = """#version 330
out vec2 coord;
void main(){
    coord=vec2((gl_VertexID<<1)&2,gl_VertexID&2);
    gl_Position=vec4(coord*2.-1.,0.,1.);
}"""
PALETTE=['deck','metal','plate','panel','rib','cyan','amber','white','red','blue']


def unit(a):
    return a/np.linalg.norm(a)


def camera(eye,look,aspect,fov):
    eye=np.array(eye,dtype=float)
    f=unit(np.array(look)-eye)
    r=unit(np.cross(f,[0.,0.,1.]))
    u=np.cross(r,f)
    view=np.eye(4)
    view[:3,:3]=np.stack([r,u,-f])
    view[:3,3]=-view[:3,:3]@eye
    k=1/math.tan(math.radians(fov/2))
    proj=np.array([[k/aspect,0,0,0],[0,k,0,0],[0,0,-1.0008,-12],[0,0,-1,0]])
    return (proj@view).T.astype('f4').tobytes()


def basis(rot):
    p,y,r=map(math.radians,rot)
    C,S=math.cos,math.sin
    return np.array([[C(y),-S(y),0],[S(y),C(y),0],[0,0,1]])@np.array(
        [[C(p),0,-S(p)],[0,1,0],[S(p),0,C(p)]])@np.array(
        [[1,0,0],[0,C(r),S(r)],[0,-S(r),C(r)]])


def artwork_image(actors, logo=None):
    # Only use a local texture when the source matches this specific layout.
    import hashlib
    import json
    digest=next((a['artworkHash'] for a in actors if 'artworkHash' in a),None)
    if not digest:
        return None
    if not logo:
        cfg=Path(__file__).resolve().parents[2]/'config.json'
        if cfg.is_file():
            logo=json.loads(cfg.read_text('utf-8-sig')).get('brandLogo')
    if not logo or not Path(logo).is_file():
        return None
    if hashlib.sha256(Path(logo).read_bytes()).hexdigest()!=digest:
        return None
    with Image.open(logo) as src:
        return src.convert('RGB')


def geometry(actors,cut=False,textured=False):
    rows=[]
    for i,a in enumerate(actors):
        loc=np.array(a['loc'],float)
        if a['kind']=='pickup':
            material=10 if a['item'] in ('health','vial') else 11 if a['item'] in ('chest','pads') else 12
            size=np.ones(3)*(31 if a['item']=='vial' else 58)
            rot=basis((35,45,45))
            phase=.81
            if a['item']=='chest':
                # Faceted shield marker, with a raised center and mirrored back.
                rim=[(-38,24),(0,39),(38,24),(31,-12),(0,-44),(-31,-12)]
                for side in (-1,1):
                    for j,(x,z) in enumerate(rim):
                        u,v=rim[(j+1)%len(rim)]
                        tri=np.array([(x,0,z),(u,0,v),(0,side*16,6)],float)
                        normal=unit(np.cross(tri[1]-tri[0],tri[2]-tri[0]))
                        if normal[1]*side<0:
                            normal=-normal
                        for point in tri:
                            rows.append([*(point+loc),*normal,*loc,0,0,material,phase])
                continue
        elif a['kind']=='mesh':
            group=a['group']
            if cut and (group in ('Wall','Roof','Truss','Corner') or
                        (group=='Trim' and (abs(loc[1])>2000 or abs(loc[0])>2800 or loc[2]>1800))):
                continue
            size=np.array(a['size'],float)
            rot=basis(a['rot'])
            material=PALETTE.index(a['material'])
            if group=='Badge' and material==7:
                if textured:
                    continue
                material=-1  # Avoid bloom across the engraved lines.
            if textured and 'artworkHash' in a:
                material=-2
            phase={'Badge':.55,'Floor':0,'Deck':.18,'Ramp':.31,'Pier':.44,'Reactor':.635,
                   'Trim':.54}.get(group,.24)+.1*(i%20)/20
        else:
            continue
        for axis in range(3):
            u,v=(axis+1)%3,(axis+2)%3
            for sign in (-1,1):
                normal=rot[:,axis]*sign
                for x,y in [(0,0),(1,0),(1,1),(0,0),(1,1),(0,1)]:
                    point=loc+normal*size[axis]*.5+rot[:,u]*(x-.5)*size[u]+rot[:,v]*(y-.5)*size[v]
                    rows.append([*point,*normal,*loc,x*size[u],y*size[v],material,phase])
    return np.asarray(rows,'f4')


class Renderer:
    def __init__(self,ctx,actors,w=1920,h=1080,logo=None):
        self.ctx=ctx
        self.size=(w,h)
        self.program=ctx.program(vertex_shader=VERT,fragment_shader=FRAG)
        image=artwork_image(actors,logo)
        self.artwork=None
        self.program['artwork'].value=1
        if image is not None:
            self.artwork=ctx.texture(image.size,3,image.tobytes(),alignment=1)
            self.artwork.repeat_x=self.artwork.repeat_y=False
            self.artwork.build_mipmaps()
            self.artwork.anisotropy=min(8.,ctx.max_anisotropy)
        self.mesh=[]
        for cut in (False,True):
            buf=ctx.buffer(geometry(actors,cut,image is not None).tobytes())
            self.mesh.append(ctx.vertex_array(self.program,[(buf,'3f 3f 3f 2f 1f 1f','p','n','origin','uv','material','phase')]))
        self.tex=ctx.texture(self.size,4,dtype='f2')
        self.surface=ctx.framebuffer([self.tex],ctx.depth_renderbuffer(self.size))
        self.output=ctx.simple_framebuffer(self.size,components=3)
        self.post=ctx.vertex_array(ctx.program(vertex_shader=QUAD,fragment_shader=POST),[])

    def draw(self,eye,look,t=0,cut=False,build=1,fov=68,screen=False):
        self.surface.use()
        self.ctx.enable(gl.DEPTH_TEST)
        self.surface.clear(.006,.013,.024,1.)
        self.program['vp'].write(camera(eye,look,self.size[0]/self.size[1],fov))
        self.program['time']=float(t)
        self.program['build']=float(build)
        self.program['eye']=tuple(eye)
        if self.artwork is not None:
            self.artwork.use(1)
        self.mesh[int(cut)].render()
        self.ctx.disable(gl.DEPTH_TEST)
        self.tex.build_mipmaps(0,6)
        self.tex.use(0)
        (self.ctx.screen if screen else self.output).use()
        self.post.render(vertices=3)

    def frame(self):
        return Image.frombytes('RGB',self.size,self.output.read(components=3)).transpose(Image.Transpose.FLIP_TOP_BOTTOM)
