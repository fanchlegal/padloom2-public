// Les programmes GLSL du moteur, extraits tels quels du prototype (`prototype/index.html`).
// geo : couleurs et normales ; dep : carte d'ombre ; emi : sources visibles ; spot : un projecteur,
// son ombre et son faisceau dans le brouillard ; amb : ampoules et rebonds ; acc : moyenne des
// images ; dn/up : halo ; out : exposition et conversion des couleurs.

export const VQ = `#version 300 es
out vec2 u;void main(){vec2 p=vec2(gl_VertexID==1?3.:-1.,gl_VertexID==2?3.:-1.);u=p*.5+.5;gl_Position=vec4(p,0,1);}`,
	FH = `#version 300 es
precision highp float;precision highp sampler2DShadow;precision highp int;in vec2 u;out vec4 o;`;
export const GB =
	FH +
	`uniform sampler2D A,N,Z;uniform mat4 iVP;uniform vec3 eye;
vec3 wp(){vec4 h=iVP*vec4(vec3(u,texture(Z,u).r)*2.-1.,1);return h.xyz/h.w;}
vec3 brdf(vec3 a,float r,vec3 n,vec3 l,vec3 v){float nl=max(dot(n,l),0.);vec3 h=normalize(l+v);float nh=max(dot(n,h),0.),a2=r*r*r*r,d=nh*nh*(a2-1.)+1.;float f=.04+.96*pow(1.-max(dot(h,v),0.),5.);return (a+f*a2/(4.*d*d*max(.12,max(dot(n,v),nl))))*nl/3.14159;}`;
export const SH: Record<string, [string, string]> = {
	geo: [
		`#version 300 es
layout(location=0)in vec3 p;layout(location=1)in vec3 n;layout(location=2)in vec4 w;uniform mat4 VP,M;out vec3 P,N;out vec4 W;void main(){vec4 q=M*vec4(p,1);P=q.xyz;N=mat3(M)*n;W=w;gl_Position=VP*q;}`,
		`#version 300 es
precision highp float;in vec3 P,N;in vec4 W;uniform vec3 col[4];uniform float rough;uniform int mat;layout(location=0)out vec4 a;layout(location=1)out vec4 b;
float hs(vec2 p){return fract(sin(dot(p,vec2(12.98,78.23)))*43758.5);}
void main(){vec4 w=W*W*W;w/=w.x+w.y+w.z+w.w+1e-5;vec3 c=col[0]*w.x+col[1]*w.y+col[2]*w.z+col[3]*w.w;vec3 n=normalize(N);if(!gl_FrontFacing&&mat==2)n=-n;float r=rough;
if(mat==1&&n.y>.5){float k=floor(P.x/.14),s=P.z/2.4+hs(vec2(k,3.));vec2 f=vec2(fract(P.x/.14),fract(s));float g=hs(vec2(k,floor(s)));c*=.7+.5*g+.12*sin(P.z*9.+g*40.+sin(P.x*90.)*1.5);float e=min(min(f.x,1.-f.x)*.14,min(f.y,1.-f.y)*2.4);c*=mix(.3,1.,smoothstep(0.,.006,e));r+=.1*g;}
a=vec4(sqrt(c),r);b=vec4(n*.5+.5,1);}`
	],
	dep: [
		`#version 300 es
layout(location=0)in vec3 p;uniform mat4 VP,M;void main(){gl_Position=VP*M*vec4(p,1);}`,
		`#version 300 es
precision highp float;void main(){}`
	],
	emi: [
		`#version 300 es
layout(location=0)in vec3 p;uniform mat4 VP,M;void main(){gl_Position=VP*M*vec4(p,1);}`,
		`#version 300 es
precision highp float;uniform vec3 e;out vec4 o;void main(){o=vec4(e,1);}`
	],
	spot: [
		VQ,
		GB +
			`uniform sampler2DShadow S;uniform mat4 LM;uniform vec3 lp,lq,ax,ay,az,I;uniform float tn,ext,net,haze,sd,seed;uniform vec4 cut;uniform vec2 rot;uniform int kind;
float beam(vec3 p){vec3 d=p-lp;float z=dot(d,-az);if(z<.02)return 0.;vec2 q=vec2(dot(d,ax),dot(d,ay))/(z*tn);q=vec2(q.x*rot.x-q.y*rot.y,q.x*rot.y+q.y*rot.x);float r=length(q),e=net;
if(kind==0)return smoothstep(1.,1.-e,r);
if(kind==1){r=length(q*vec2(1.,1.75));return 1.75*exp(-1.9*r*r)*smoothstep(ext,ext*.6,length(q));}
if(kind==3)return exp(-1.7*r*r)*smoothstep(ext,ext*.6,r);
float k=smoothstep(1.+e*.12,1.-e,r);k*=smoothstep(-e,e,q.x+1.-cut.x*2.)*smoothstep(-e,e,1.-cut.y*2.-q.x)*smoothstep(-e,e,1.-cut.z*2.-q.y)*smoothstep(-e,e,q.y+1.-cut.w*2.);return k;}
float shd(vec3 p){vec4 h=LM*vec4(p,1);if(h.w<=0.)return 1.;vec3 s=h.xyz/h.w*.5+.5;return texture(S,vec3(s.xy,s.z-.00006*h.w));}
void main(){vec3 P=wp(),t=texture(N,u).xyz*2.-1.,n=normalize(t),v=eye-P;float dv=length(v);v/=dv;vec4 a=texture(A,u);vec3 c=vec3(0);vec3 l=lq-P;float d2=dot(l,l);l/=sqrt(d2);float b=beam(P);
if(b>0.&&dot(n,l)>0.)c=brdf(a.rgb*a.rgb,a.a,n,l,v)*b/max(d2,.05)*shd(P+n*.018+l*.012);
if(haze>0.){vec3 w=-v,co=eye-lp,D=-az;float m=tn*ext,c2=1./(1.+m*m),vd=dot(w,D),cd=dot(co,D),qa=vd*vd-c2,qb=vd*cd-dot(w,co)*c2,qc=cd*cd-dot(co,co)*c2,ds=qb*qb-qa*qc,t0=0.,t1=dv;bool ok=true;
if(ds>0.){float q=sqrt(ds),r0=(-qb-q)/qa,r1=(-qb+q)/qa,lo=min(r0,r1),hi=max(r0,r1);if(qa<0.){t0=max(0.,lo);t1=min(dv,hi);}else if(vd>0.)t0=max(0.,hi);else t1=min(dv,lo);}else if(qa<0.)ok=false;
if(ok&&t1>t0){float j=fract(52.98*fract(dot(gl_FragCoord.xy,vec2(.0671,.00584)))+seed),st=(t1-t0)/8.,s=0.;for(int i=0;i<8;i++){vec3 p=eye+w*(t0+(float(i)+j)*st);float bb=beam(p);if(bb>0.){vec3 q=lq-p;float ct=dot(normalize(q),w);s+=bb*shd(p)/max(dot(q,q),.12)*(.06+.1*pow(max(0.,.5+.5*ct),4.));}}c+=s*st*haze;}}
o=vec4(c*I,1);}`
	],
	amb: [
		VQ,
		GB +
			`uniform vec4 Bp[20],Bc[20],Bn[20],Gp[64],Gc[64],Oc[8];uniform int nb,ng,no;uniform vec3 base;
float occ(vec3 p,vec3 l,float d){float k=1.;for(int i=0;i<no;i++){vec4 c=Oc[i];vec2 q=c.xz-p.xz;float lh=max(dot(l.xz,l.xz),1e-4),t=clamp(dot(q,l.xz)/lh,0.,d);if(t<.12)continue;float y=p.y+l.y*t,r=length(q-l.xz*t);if(y<c.y)k*=1.-.85*smoothstep(.36,.12,r)*smoothstep(c.y,c.y-.25,y);}return k;}
void main(){vec3 P=wp(),n=normalize(texture(N,u).xyz*2.-1.),v=normalize(eye-P);vec4 a=texture(A,u);a.rgb*=a.rgb;vec3 c=a.rgb*base*(.6+.4*n.y);
for(int i=0;i<nb;i++){vec3 l=Bp[i].xyz-P;float d2=dot(l,l);l/=sqrt(d2+1e-4);float w=.5*max(dot(n,l),0.)+.5*max(0.,dot(n,l)*.5+.5);c+=a.rgb*Bc[i].rgb*w*(.25+.75*max(0.,dot(-l,Bn[i].xyz)))/(d2+1.2)/3.14159;}
for(int i=0;i<ng;i++){vec3 l=Gp[i].xyz-P;float d2=dot(l,l),d=sqrt(d2);l/=d;if(dot(n,l)>0.)c+=Gc[i].rgb*brdf(a.rgb,max(a.a,.3),n,l,v)/max(d2,.02)*occ(P,l,d);}
o=vec4(c,1);}`
	],
	acc: [
		VQ,
		FH +
			`uniform sampler2D A,B;uniform float k;void main(){o=mix(texture(A,u),min(texture(B,u),vec4(3e4)),k);}`
	],
	dn: [
		VQ,
		FH +
			`uniform sampler2D A;uniform vec2 px;uniform float cp;void main(){vec4 s=vec4(0);for(int i=0;i<4;i++){s+=min(texture(A,u+px*(vec2(i&1,i>>1)*2.-1.)),vec4(cp));}o=s*.25;}`
	],
	up: [
		VQ,
		FH +
			`uniform sampler2D A;uniform vec2 px;void main(){vec4 s=texture(A,u)*4.;for(int i=0;i<4;i++){vec2 d=vec2(i&1,i>>1)*2.-1.;s+=texture(A,u+px*d)+2.*texture(A,u+px*(i<2?vec2(d.x,0)*(i==0?1.:1.)+vec2(i==0?0.:2.,0)*0.:vec2(0,d.x)));}o=vec4(s.rgb/16.,1);}`
	],
	out: [
		VQ,
		FH +
			`uniform sampler2D A,B;uniform float ex;vec3 tm(vec3 x){x*=.72;return clamp((x*(2.51*x+.03))/(x*(2.43*x+.59)+.14),0.,1.);}
void main(){vec3 c=(texture(A,u).rgb+texture(B,u).rgb*.07)*ex;float l=dot(c,vec3(.2126,.7152,.0722));c=mix(c,vec3(l),smoothstep(2.,14.,l)*.55);c=max(mix(c,vec3(l),.04),0.);c=pow(tm(c),vec3(1./2.2));o=vec4(c+(fract(52.98*fract(dot(gl_FragCoord.xy,vec2(.0671,.00584))))-.5)/255.,1);}`
	]
};
