// Dunia jalan kota sore senja, renderer C++ v1 style: per-vertex lighting, supersampling 2x.
// Geometri sama dengan versi pagi, cahaya/langit/jendela/lampu diubah jadi senja.
// Langkah 1 pipeline_cpp_poly_haven: dunia saja, belum karakter, belum Poly Haven.
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <cmath>
#include <vector>
#include <algorithm>
#include <chrono>
#include <functional>
using namespace std;

struct Vec3{float x,y,z; Vec3(){} Vec3(float a,float b,float c):x(a),y(b),z(c){}
 Vec3 operator+(Vec3 o)const{return{x+o.x,y+o.y,z+o.z};}
 Vec3 operator-(Vec3 o)const{return{x-o.x,y-o.y,z-o.z};}
 Vec3 operator*(float s)const{return{x*s,y*s,z*s};}};
static float dot(Vec3 a,Vec3 b){return a.x*b.x+a.y*b.y+a.z*b.z;}
static Vec3 cross(Vec3 a,Vec3 b){return{a.y*b.z-a.z*b.y,a.z*b.x-a.x*b.z,a.x*b.y-a.y*b.x};}
static Vec3 norm(Vec3 a){float l=sqrtf(dot(a,a));return l>1e-9?a*(1.f/l):a;}
struct Col{float r,g,b;};
static Col C(int hex){return{((hex>>16)&255)/255.f,((hex>>8)&255)/255.f,(hex&255)/255.f};}
static Col mixc(Col a,Col b,float f){return{a.r+(b.r-a.r)*f,a.g+(b.g-a.g)*f,a.b+(b.b-a.b)*f};}

struct Tri{Vec3 p[3]; Vec3 n[3]; Col c[3]; float alpha; float uv[3][2]; int tex=-1;};
struct Image{int w=0,h=0; vector<unsigned char> px;};
static Image polyTex[3]; static Image polyHDRI; static bool polyMode=false;
static Image loadPPM(const char* path){FILE*f=fopen(path,"rb"); if(!f){perror(path);exit(1);} char magic[3]; int maxv; Image im; if(fscanf(f,"%2s %d %d %d",magic,&im.w,&im.h,&maxv)!=4){fprintf(stderr,"bad ppm %s\n",path);exit(1);} fgetc(f); im.px.resize((size_t)im.w*im.h*3); if(fread(im.px.data(),1,im.px.size(),f)!=im.px.size()){fprintf(stderr,"short ppm %s\n",path);exit(1);} fclose(f); return im;}
static void sampleImage(const Image&im,float u,float v,float rgb[3]){u-=floorf(u);v-=floorf(v);int x=min(im.w-1,(int)(u*im.w)),y=min(im.h-1,(int)(v*im.h));const unsigned char*p=&im.px[((size_t)y*im.w+x)*3];rgb[0]=p[0]/255.f;rgb[1]=p[1]/255.f;rgb[2]=p[2]/255.f;}
static vector<Tri> tris;
static const float WS=1.9f; // world scale vs character (door 3.3*1.9=6.3u, character 5.17u)
static void tri(Vec3 a,Vec3 b,Vec3 c,Col col,float alpha=1,int tex=-1){
 Tri t; t.p[0]=a*WS;t.p[1]=b*WS;t.p[2]=c*WS; Vec3 n=norm(cross(b-a,c-a));
 for(int i=0;i<3;i++){t.n[i]=n;t.c[i]=col;float us=tex==0?3.f:4.f;t.uv[i][0]=t.p[i].x/us;t.uv[i][1]=t.p[i].z/us;} t.alpha=alpha;t.tex=tex; tris.push_back(t);}
static void quad(Vec3 a,Vec3 b,Vec3 c,Vec3 d,Col col,float alpha=1,int tex=-1){tri(a,b,c,col,alpha,tex);tri(a,c,d,col,alpha,tex);}
// box with optional euler rotation (rx,ry,rz radians), center, full size
static Vec3 rot(Vec3 p,float rx,float ry,float rz){
 float cx=cosf(rx),sx=sinf(rx),cy=cosf(ry),sy=sinf(ry),cz=cosf(rz),sz=sinf(rz);
 p={p.x, cx*p.y-sx*p.z, sx*p.y+cx*p.z};
 p={cy*p.x+sy*p.z, p.y, -sy*p.x+cy*p.z};
 p={cz*p.x-sz*p.y, sz*p.x+cz*p.y, p.z}; return p;}
static void box(Vec3 ctr,Vec3 sz,Col col,float rx=0,float ry=0,float rz=0,int tex=-1){
 float x=sz.x/2,y=sz.y/2,z=sz.z/2;
 Vec3 v[8]={{-x,-y,-z},{x,-y,-z},{x,y,-z},{-x,y,-z},{-x,-y,z},{x,-y,z},{x,y,z},{-x,y,z}};
 for(auto&p:v)p=ctr+rot(p,rx,ry,rz);
 int f[6][4]={{0,1,2,3},{5,4,7,6},{4,0,3,7},{1,5,6,2},{3,2,6,7},{4,5,1,0}};
 for(auto&q:f)quad(v[q[0]],v[q[1]],v[q[2]],v[q[3]],col,1,tex);}
static void cyl(Vec3 base,float r,float h,Col col,int seg=14,float rTop=-1){
 if(rTop<0)rTop=r;
 for(int i=0;i<seg;i++){float a0=i*2*M_PI/seg,a1=(i+1)*2*M_PI/seg;
  Vec3 b0{base.x+r*cosf(a0),base.y,base.z+r*sinf(a0)},b1{base.x+r*cosf(a1),base.y,base.z+r*sinf(a1)};
  Vec3 t0{base.x+rTop*cosf(a0),base.y+h,base.z+rTop*sinf(a0)},t1{base.x+rTop*cosf(a1),base.y+h,base.z+rTop*sinf(a1)};
  quad(b0,b1,t1,t0,col);
  tri({base.x,base.y+h,base.z},t0,t1,col);}}
static void sphere(Vec3 ctr,Vec3 rad,Col col,int lat=10,int lon=16){
 for(int i=0;i<lat;i++){float p0=-M_PI/2+M_PI*i/lat,p1=-M_PI/2+M_PI*(i+1)/lat;
  for(int j=0;j<lon;j++){float t0=2*M_PI*j/lon,t1=2*M_PI*(j+1)/lon;
   auto P=[&](float p,float t){return Vec3{ctr.x+rad.x*cosf(p)*cosf(t),ctr.y+rad.y*sinf(p),ctr.z+rad.z*cosf(p)*sinf(t)};};
   // smooth normals approximated by tri normal; small facets ok stylized
   quad(P(p0,t0),P(p0,t1),P(p1,t1),P(p1,t0),col);}}}
static void cone(Vec3 base,float r,float h,Col col,int seg=14){cyl(base,r,h,col,seg,0.01f);}

// ground shadow: long dusk shadow toward camera (+x,+z), sun low ahead-left
static void shadowQuad(float cx,float cz,float w,float d,float alpha=0.28f){
 float ox=2.4f,oz=3.0f;
 quad({cx-w/2,0.03f,cz-d/2},{cx+w/2,0.03f,cz-d/2},{cx+w/2+ox,0.03f,cz+d/2+oz},{cx-w/2+ox,0.03f,cz+d/2+oz},C(0x2a2438),alpha);}

static unsigned rngState=12345;
static float rnd(){rngState=rngState*1664525+1013904223;return ((rngState>>8)&0xffffff)/16777216.f;}

static void buildWorld(){
 // ---- ground: road, sidewalks with tiles, curbs
 box({0,-0.06f,-28},{8.4f,0.12f,110},C(0x4b5058),0,0,0,0);                    // asphalt, Poly Haven tex0 in poly mode
 for(int side=-1;side<=1;side+=2){
   box({side*5.75f,0.02f,-28},{3.1f,0.24f,110},C(0x9aa0a3),0,0,0,1);        // sidewalk base, Poly Haven tex1 in poly mode
   box({side*4.28f,0.05f,-28},{0.22f,0.3f,110},C(0xc9cdd0));        // curb
   // tile grooves
   for(float z=24;z>-80;z-=2.0f) box({side*5.75f,0.145f,z},{3.0f,0.012f,0.07f},C(0x7e858a));
   box({side*5.75f,0.145f,-28},{0.07f,0.012f,110},C(0x7e858a));
   // tactile paving strip
   box({side*5.0f,0.15f,-28},{0.32f,0.014f,110},C(0xc7a44d));
 }
 // center dashes + edge lines
 for(float z=22;z>-78;z-=4.5f) box({0,0.015f,z},{0.22f,0.03f,2.2f},C(0xf2e6b8));
 box({-3.85f,0.012f,-28},{0.14f,0.024f,110},C(0xe8e8e2));
 box({ 3.85f,0.012f,-28},{0.14f,0.024f,110},C(0xe8e8e2));
 // zebra crossing foreground
 for(int i=0;i<7;i++) box({-3.3f+i*1.1f,0.02f,11.5f},{0.75f,0.04f,3.4f},C(0xf4f4ee));
 // manhole + drain grates
 cyl({1.6f,0.005f,4},0.55f,0.03f,C(0x2f333a),20);
 cyl({-2.2f,0.005f,-16},0.55f,0.03f,C(0x2f333a),20);
 box({-1.8f,0.008f,-6},{2.6f,0.016f,5.5f},C(0x565c64));
 box({2.1f,0.008f,-24},{3.0f,0.016f,7.0f},C(0x53585f));
 box({-0.6f,0.008f,-40},{2.4f,0.016f,6.0f},C(0x565c64));
 cyl({-2.4f,0.01f,2.5f},1.15f,0.02f,C(0xe89a5e),22);
 cyl({2.6f,0.01f,-13},0.9f,0.02f,C(0xd98a63),22);
 for(float z=8;z>-60;z-=17){box({-4.0f,0.02f,z},{0.5f,0.04f,1.4f},C(0x2c3036));box({4.0f,0.02f,z-8},{0.5f,0.04f,1.4f},C(0x2c3036));}

 // ---- shops both sides
 Col facades[]={C(0xf3e2c7),C(0xe8b4a0),C(0xbcd3c0),C(0xf6ead2),C(0xd9c6e8),C(0xaecfe0),C(0xf2c9c9),C(0xe6d7b8),C(0xc4d8b8),C(0xf0dcc0)};
 Col accents[]={C(0xb5533c),C(0x2e6f6a),C(0xc9862b),C(0x74553a),C(0x8a4a6b),C(0x33566e),C(0xa03d3d),C(0x4a6b3a),C(0xb56a32),C(0x5a4a7a)};
 int shopIdx=0;
 for(int side=-1;side<=1;side+=2){
  float z=15;
  while(z>-72){
   float w=10+rnd()*4;              // width along z
   float h=9.5f+rnd()*5.5f;         // height
   float cz=z-w/2;
   Col fac=facades[shopIdx%10], acc=accents[shopIdx%10];
   float fx=side*7.3f;              // facade plane x
   float cx=side*(7.3f+4.0f);
   box({cx,h/2,cz},{8,h,w},fac);
   // cornice + roof parapet + roof slab
   box({side*7.15f,h-0.25f,cz},{0.5f,0.5f,w+0.3f},mixc(fac,C(0xffffff),0.35f));
   box({cx,h+0.18f,cz},{8.4f,0.36f,w+0.4f},C(0x8a6a55));
   if(rnd()<0.6f) box({cx,h+0.75f,cz+(rnd()-0.5f)*3},{2.2f,0.9f,2.6f},C(0xb9bcbe)); // rooftop box / AC housing
   // floor bands
   for(float y=4.6f;y<h-1;y+=3.1f) box({side*7.22f,y,cz},{0.24f,0.28f,w},mixc(fac,C(0x000000),0.12f));
   // ground floor storefront: recess dark, glass, door, sign, awning
   float gw=w-2.4f;
   box({fx-side*0.06f,1.9f,cz},{0.18f,3.8f,gw},C(0x2c2c30));
   // glass panes with warm morning interior variation
   int panes=max(2,(int)(gw/2.2f));
   for(int i=0;i<panes;i++){
     float pz=cz-gw/2+gw*(i+0.5f)/panes;
     Col glass=(i%4==3)?C(0x7d84b5):C(0xffbe78);
     box({fx-side*0.18f,1.95f,pz},{0.1f,3.3f,gw/panes-0.35f},glass);
     box({fx-side*0.24f,3.62f,pz},{0.08f,0.14f,gw/panes-0.2f},acc);
   }
   // door at one end
   float dz=cz+(side>0?-1:1)*(gw/2-0.9f);
   box({fx-side*0.2f,1.65f,dz},{0.12f,3.3f,1.5f},acc);
   box({fx-side*0.28f,2.1f,dz},{0.06f,1.6f,1.0f},C(0xffc98a));
   cyl({fx-side*0.38f,1.55f,dz+0.5f},0.06f,0.5f,C(0xd8c98a),8);
   // sign board above storefront
   box({fx-side*0.35f,4.35f,cz},{0.35f,0.95f,gw+0.6f},acc);
   // sign letter blocks (abstract)
   int letters=4+(int)(rnd()*4);
   for(int i=0;i<letters;i++){
     float lz=cz-gw/2+0.8f+i*(gw-1.2f)/max(1,letters-1);
     box({fx-side*0.56f,4.35f,lz},{0.08f,0.5f,0.55f},C(0xfff6e0));
   }
   // striped awning, sloped toward street
   int stripes=8;
   for(int i=0;i<stripes;i++){
     float az=cz-gw/2+gw*(i+0.5f)/stripes;
     Col sc=(i%2==0)?acc:C(0xf7efe0);
     box({fx-side*1.05f,3.95f,az},{2.3f,0.1f,gw/stripes-0.04f},sc,0,0,side*0.42f);
   }
   // hanging perpendicular sign
   if(rnd()<0.75f){
     float hz=cz+(rnd()-0.5f)*(w-4);
     box({fx-side*0.85f,5.6f,hz},{1.7f,0.08f,0.08f},C(0x333333));
     box({fx-side*1.45f,4.95f,hz},{0.95f,1.25f,0.12f},acc);
     box({fx-side*1.45f,4.95f,hz+side*0.08f},{0.6f,0.8f,0.05f},C(0xfff6e0));
   }
   // upper windows with frames, sills, some shutters / AC
   for(float y=6.3f;y<h-1.2f;y+=3.1f){
     int cols=max(2,(int)(w/3.2f));
     for(int i=0;i<cols;i++){
       float wz=cz-w/2+w*(i+0.5f)/cols;
       box({fx-side*0.08f,y,wz},{0.16f,1.9f,1.5f},C(0xf5f0e6));
       Col glass=(rnd()<0.58f)?C(0xffc27d):C(0x6f76a8);
       box({fx-side*0.18f,y,wz},{0.1f,1.65f,1.25f},glass);
       box({fx-side*0.24f,y,wz},{0.06f,1.65f,0.09f},C(0xf5f0e6));
       box({fx-side*0.2f,y-1.05f,wz},{0.3f,0.14f,1.7f},mixc(fac,C(0xffffff),0.3f));
       if(rnd()<0.35f){ // shutters
         box({fx-side*0.14f,y,wz-1.0f},{0.08f,1.8f,0.45f},acc);
         box({fx-side*0.14f,y,wz+1.0f},{0.08f,1.8f,0.45f},acc);
       }
       if(rnd()<0.3f) box({fx-side*0.45f,y-1.45f,wz+0.4f},{0.7f,0.55f,0.9f},C(0xc9ccce)); // AC unit
     }
   }
   // planter + crates in front of some shops
   if(rnd()<0.7f){
     float pz=cz+(rnd()-0.5f)*(w-4);
     box({side*6.55f,0.45f,pz},{0.9f,0.65f,1.8f},C(0x9a6a4a));
     sphere({side*6.55f,1.05f,pz-0.45f},{0.5f,0.42f,0.5f},C(0x4e7d3a),8,12);
     sphere({side*6.55f,1.1f,pz+0.45f},{0.55f,0.45f,0.55f},C(0x5d8f45),8,12);
   }
   if(rnd()<0.5f){
     float pz=cz+(rnd()-0.5f)*(w-5);
     box({side*6.7f,0.4f,pz},{0.85f,0.8f,0.85f},C(0xb08954),0,rnd()*0.5f,0);
     box({side*6.7f,1.15f,pz+0.1f},{0.7f,0.65f,0.7f},C(0xc09a63),0,rnd()*0.6f,0);
   }
   shadowQuad(side*5.6f,cz,3.4f,w*0.9f,0.16f);
   z-=w+0.15f; shopIdx++;
  }
 }

 // ---- street lamps both sides
 for(int side=-1;side<=1;side+=2){
  for(float z=7;z>-70;z-=13){
   float x=side*4.65f, zz=z+(side>0?-6.5f:0);
   cyl({x,0.14f,zz},0.34f,0.35f,C(0x3a4048),12);
   cyl({x,0.14f,zz},0.11f,6.4f,C(0x454c55),10);
   // arm toward road + head
   box({x-side*0.85f,6.55f,zz},{1.9f,0.14f,0.14f},C(0x454c55),0,0,side*0.1f);
   box({x-side*1.75f,6.42f,zz},{0.85f,0.22f,0.42f},C(0x333a42));
   box({x-side*1.75f,6.28f,zz},{0.65f,0.1f,0.3f},C(0xffd98a));
   {int keep=(int)tris.size(); sphere({x-side*1.75f,6.28f,zz},{0.55f,0.42f,0.55f},C(0xffc978),8,12); for(size_t k=keep;k<tris.size();k++)tris[k].alpha=0.10f;}
   quad({x-side*3.4f,0.04f,zz-2.6f},{x+side*0.2f,0.04f,zz-2.6f},{x+side*0.2f,0.04f,zz+2.6f},{x-side*3.4f,0.04f,zz+2.6f},C(0xffb45e),0.13f);
   shadowQuad(x-0.9f,zz,0.5f,0.5f,0.3f);
  }
 }
 // ---- trees in sidewalk pits
 for(int side=-1;side<=1;side+=2){
  for(float z=1;z>-68;z-=15.5f){
   float x=side*6.15f, zz=z+(side>0?-7.5f:0);
   box({x,0.16f,zz},{1.5f,0.06f,1.5f},C(0x6b5138));
   cyl({x,0.14f,zz},0.2f,2.6f,C(0x6e4f33),10,0.13f);
   // branches
   box({x+0.45f,3.0f,zz},{1.3f,0.16f,0.16f},C(0x6e4f33),0,0,0.6f);
   box({x-0.45f,3.1f,zz+0.2f},{1.3f,0.16f,0.16f},C(0x6e4f33),0.4f,0,-0.6f);
   sphere({x,4.35f,zz},{1.65f,1.45f,1.65f},C(0x4e7d3a),10,16);
   sphere({x+0.95f,3.85f,zz+0.4f},{1.05f,0.9f,1.05f},C(0x5d8f45),9,14);
   sphere({x-0.95f,3.95f,zz-0.35f},{1.0f,0.88f,1.0f},C(0x447033),9,14);
   sphere({x+0.2f,5.15f,zz-0.5f},{1.05f,0.85f,1.05f},C(0x679a4e),9,14);
   shadowQuad(x-1.1f,zz-0.4f,3.2f,3.2f,0.3f);
  }
 }
 // ---- bench, bin, crossing sign, bike rack-ish bollards
 for(float z=-2;z>-55;z-=26){
   float x=-6.3f;
   box({x,0.62f,z},{0.65f,0.12f,2.6f},C(0x9a6a4a));
   box({x-0.28f,1.15f,z},{0.12f,0.85f,2.6f},C(0x9a6a4a),0,0,0.18f);
   box({x,0.3f,z-1.05f},{0.55f,0.6f,0.14f},C(0x3a4048));
   box({x,0.3f,z+1.05f},{0.55f,0.6f,0.14f},C(0x3a4048));
   cyl({6.35f,0.14f,z-9},0.42f,1.05f,C(0x2e6f6a),14,0.36f);
   cyl({6.35f,1.19f,z-9},0.46f,0.1f,C(0x265a56),14);
 }
 // crossing sign near zebra
 cyl({-4.7f,0.14f,12.8f},0.07f,3.6f,C(0x8a9096),8);
 box({-4.7f,3.85f,12.8f},{0.1f,1.05f,1.05f},C(0x2a5fa8));
 box({-4.62f,3.85f,12.8f},{0.06f,0.72f,0.72f},C(0xf4f4ee));
 for(float z=18;z>-60;z-=9){ // bollards
   cyl({-4.45f,0.14f,z},0.13f,0.85f,C(0x3a4048),10);
   cyl({-4.45f,0.82f,z},0.14f,0.14f,C(0xf2e6b8),10);
   cyl({4.45f,0.14f,z-4.5f},0.13f,0.85f,C(0x3a4048),10);
   cyl({4.45f,0.82f,z-4.5f},0.14f,0.14f,C(0xf2e6b8),10);
 }
 // ---- end of street: closing building + skyline behind
 box({0,8,-80},{34,16,8},C(0xe3d3b8));
 box({0,16.3f,-80},{35,0.6f,8.6f},C(0x8a6a55));
 for(int i=0;i<7;i++)for(int j=0;j<4;j++){
   float wx=-13.5f+i*4.5f, wy=3.2f+j*3.4f;
   box({wx,wy,-75.9f},{2.2f,2.0f,0.2f},(i+j)%3!=0?C(0xffbe78):C(0x6f76a8));
 }
 box({0,2.2f,-75.85f},{5.5f,4.4f,0.25f},C(0x74553a));
 box({0,4.9f,-75.8f},{8.5f,0.9f,0.3f},C(0xb5533c));
 for(int i=0;i<8;i++) box({-15.75f+i*4.5f,8,-75.85f},{0.55f,16,0.3f},mixc(C(0xe3d3b8),C(0xffffff),0.35f));
 box({0,12.6f,-75.8f},{34,0.5f,0.35f},mixc(C(0xe3d3b8),C(0x000000),0.1f));
 for(int i=0;i<6;i++){
   float ax=-12.5f+i*5.0f;
   box({ax,4.55f,-75.1f},{4.2f,0.14f,1.9f},i%2?C(0x2e6f6a):C(0xb5533c),0.42f,0,0);
   box({ax,2.0f,-75.82f},{3.4f,4.0f,0.22f},C(0xffbe78));
 }
 for(int i=0;i<5;i++) box({-3.2f+i*1.6f,5.55f,-75.62f},{0.9f,0.62f,0.1f},C(0xfff6e0));
 // skyline silhouettes
 float skyX[]={-30,-21,-13,14,22,31};
 float skyH[]={24,31,20,27,35,22};
 for(int i=0;i<6;i++){
   box({skyX[i],skyH[i]/2,-96},{9,skyH[i],8},C(0x3f3a5c));
   for(int wy=4;wy<skyH[i]-2;wy+=3.2f)for(int wx=-2;wx<=2;wx+=2)
     if(rnd()<0.6f)box({skyX[i]+wx*1.6f,(float)wy,-91.9f},{1.1f,1.5f,0.15f},C(0xffc98a));
 }
 // morning birds: small dark chevrons high over the street
 for(int i=0;i<7;i++){
   float bx=-14+i*4.5f+(i%2)*1.5f, by=30+(i%3)*2.2f, bz=-85-i*3;
   box({bx-0.55f,by,bz},{1.3f,0.09f,0.09f},C(0x2a2438),0,0,0.45f);
   box({bx+0.55f,by,bz},{1.3f,0.09f,0.09f},C(0x2a2438),0,0,-0.45f);
 }
}


// ---- character loader/draw (C++ v1 skinning + textured rasterizer, adapted from karakter-9-10/render.cpp)
struct Mat4{float m[16];};
static Mat4 mulM(const Mat4&A,const Mat4&B){Mat4 C;for(int c=0;c<4;c++)for(int r=0;r<4;r++){float s=0;for(int k=0;k<4;k++)s+=A.m[k*4+r]*B.m[c*4+k];C.m[c*4+r]=s;}return C;}
static Mat4 identM(){Mat4 M{};M.m[0]=M.m[5]=M.m[10]=M.m[15]=1;return M;}
static Mat4 trsM(Vec3 t,const float q[4],Vec3 s){float x=q[0],y=q[1],z=q[2],w=q[3];float r[9]={1-2*(y*y+z*z),2*(x*y-z*w),2*(x*z+y*w),2*(x*y+z*w),1-2*(x*x+z*z),2*(y*z-x*w),2*(x*z-y*w),2*(y*z+x*w),1-2*(x*x+y*y)};Mat4 M=identM();float sc[3]={s.x,s.y,s.z};for(int c=0;c<3;c++)for(int row=0;row<3;row++)M.m[c*4+row]=r[row*3+c]*sc[c];M.m[12]=t.x;M.m[13]=t.y;M.m[14]=t.z;return M;}
static Vec3 xformP(const Mat4&M,Vec3 p){return{M.m[0]*p.x+M.m[4]*p.y+M.m[8]*p.z+M.m[12],M.m[1]*p.x+M.m[5]*p.y+M.m[9]*p.z+M.m[13],M.m[2]*p.x+M.m[6]*p.y+M.m[10]*p.z+M.m[14]};}
static Vec3 xformD(const Mat4&M,Vec3 p){return{M.m[0]*p.x+M.m[4]*p.y+M.m[8]*p.z,M.m[1]*p.x+M.m[5]*p.y+M.m[9]*p.z,M.m[2]*p.x+M.m[6]*p.y+M.m[10]*p.z};}
struct CTex{int w,h;vector<unsigned char> px;}; struct CMat{int tex;float col[4];};
struct CNode{int parent,mesh;Vec3 t,s;float q[4];vector<float> weights;};
struct CPrim{int nv,mat;vector<float> pos,nor,uv,wgt;vector<unsigned char> jnt;vector<unsigned> idx;vector<vector<float>> tpos,tnor;};
struct CChan{int node,path,interp,comp;vector<float> times,vals;};
struct Character{vector<CTex> texs;vector<CMat> mats;vector<CNode> nodes;vector<CPrim> prims;vector<int> jointNode;vector<Mat4> ibm;vector<CChan> chans;};
static Character chars[1];
template<typename T> static vector<T> readVec(FILE*F,size_t n){vector<T> v(n);if(n&&fread(v.data(),sizeof(T),n,F)!=n)exit(1);return v;}
static void loadChar(const char* path,Character&C){FILE*F=fopen(path,"rb");if(!F){perror(path);exit(1);}
 auto rdI=[&](){int v;if(fread(&v,4,1,F)!=1)exit(1);return v;}; auto rdF=[&](){float v;if(fread(&v,4,1,F)!=1)exit(1);return v;};
 char magic[5];if(fread(magic,1,5,F)!=5||memcmp(magic,"CPPR1",5))exit(1);
 int nt=rdI();C.texs.resize(nt);for(auto&t:C.texs){t.w=rdI();t.h=rdI();t.px=readVec<unsigned char>(F,(size_t)t.w*t.h*4);}
 int nm=rdI();C.mats.resize(nm);for(auto&m:C.mats){m.tex=rdI();for(int i=0;i<4;i++)m.col[i]=rdF();}
 int nn=rdI();C.nodes.resize(nn);for(auto&n:C.nodes){n.parent=rdI();n.mesh=rdI();n.t={rdF(),rdF(),rdF()};for(int i=0;i<4;i++)n.q[i]=rdF();n.s={rdF(),rdF(),rdF()};int nw=rdI();n.weights=readVec<float>(F,nw);}
 int np=rdI();C.prims.resize(np);for(auto&p:C.prims){p.nv=rdI();int ni=rdI();p.mat=rdI();int ntg=rdI();p.pos=readVec<float>(F,p.nv*3);p.nor=readVec<float>(F,p.nv*3);p.uv=readVec<float>(F,p.nv*2);p.jnt=readVec<unsigned char>(F,p.nv*4);p.wgt=readVec<float>(F,p.nv*4);p.idx=readVec<unsigned>(F,ni);for(int i=0;i<ntg;i++){p.tpos.push_back(readVec<float>(F,p.nv*3));p.tnor.push_back(readVec<float>(F,p.nv*3));}}
 int nj=rdI();C.jointNode=readVec<int>(F,nj);vector<float> ib=readVec<float>(F,nj*16);C.ibm.resize(nj);for(int i=0;i<nj;i++)memcpy(C.ibm[i].m,&ib[i*16],64);
 int nc=rdI();C.chans.resize(nc);for(auto&c:C.chans){c.node=rdI();c.path=rdI();c.interp=rdI();int nk=rdI();c.comp=rdI();c.times=readVec<float>(F,nk);c.vals=readVec<float>(F,(size_t)nk*c.comp);}
 fclose(F);}

// ---- renderer (v1 style)
const int SS=2, OW=640, OH=360, W=OW*SS, H=OH*SS;
static vector<unsigned char> fb(W*H*3);
static vector<float> zb(W*H);
static float srgb2lin(float c){return powf(c,2.2f);}
static unsigned char lin2srgb(float c){c=max(0.f,min(1.f,c));return (unsigned char)(powf(c,1.f/2.2f)*255.f+0.5f);}

struct Vert{float sx,sy,iz,r,g,b,dist,u,v,nx,ny,nz;int tex;};

struct CVert{float sx,sy,iz,r,g,b,u,v;};
static void drawCharacter(Character&C,float time,Vec3 offset,Vec3 cam,Vec3 fwd,Vec3 right,Vec3 up,float focal){
 struct State{Vec3 t,s;float q[4];vector<float> weights;}; vector<State> st(C.nodes.size());
 for(size_t i=0;i<C.nodes.size();i++){st[i].t=C.nodes[i].t;st[i].s=C.nodes[i].s;memcpy(st[i].q,C.nodes[i].q,16);st[i].weights=C.nodes[i].weights;}
 for(auto&c:C.chans){int nk=c.times.size();if(!nk)continue;int k=0;while(k+1<nk&&c.times[k+1]<=time)k++;int k2=min(k+1,nk-1);float f=0;if(c.interp==0&&k2>k&&c.times[k2]>c.times[k])f=(time-c.times[k])/(c.times[k2]-c.times[k]);f=max(0.f,min(1.f,f));const float*a=&c.vals[(size_t)k*c.comp];const float*b=&c.vals[(size_t)k2*c.comp];float v[16];if(c.path==1){float d=a[0]*b[0]+a[1]*b[1]+a[2]*b[2]+a[3]*b[3];float sgn=d<0?-1.f:1.f;float l=0;for(int i=0;i<4;i++){v[i]=a[i]+(sgn*b[i]-a[i])*f;l+=v[i]*v[i];}l=sqrtf(l);for(int i=0;i<4;i++)v[i]/=l;}else for(int i=0;i<c.comp;i++)v[i]=a[i]+(b[i]-a[i])*f;State&S=st[c.node];if(c.path==0)S.t={v[0],v[1],v[2]};else if(c.path==1)memcpy(S.q,v,16);else if(c.path==2)S.s={v[0],v[1],v[2]};else S.weights.assign(v,v+c.comp);}
 vector<Mat4> world(C.nodes.size()),jointMat(C.jointNode.size());vector<char> done(C.nodes.size(),0);
 function<Mat4(int)> solve=[&](int i)->Mat4{if(done[i])return world[i];Mat4 local=trsM(st[i].t,st[i].q,st[i].s);world[i]=C.nodes[i].parent>=0?mulM(solve(C.nodes[i].parent),local):local;done[i]=1;return world[i];};
 for(size_t i=0;i<C.nodes.size();i++)solve((int)i);
 for(size_t j=0;j<C.jointNode.size();j++)jointMat[j]=mulM(world[C.jointNode[j]],C.ibm[j]);
 auto project=[&](Vec3 p,float&sx,float&sy,float&iz){Vec3 d=p-cam;float z=dot(d,fwd);iz=1.f/max(z,0.05f);sx=W/2.f+dot(d,right)*focal*iz;sy=H/2.f-dot(d,up)*focal*iz;};
 // long soft contact shadow toward camera-right, drawn before character
 {float cx,cy,iz,x2,y2,iz2,x3,y3,iz3;Vec3 base=offset+Vec3{0,0.16f,1.8f*time};project(base,cx,cy,iz);project(base+Vec3{1.55f,0,0},x2,y2,iz2);project(base+Vec3{0.55f,0,2.3f},x3,y3,iz3);float rx=fabsf(x2-cx)+fabsf(x3-cx)*0.45f,ry=fabsf(y3-cy)+8;int x0=max(0,(int)(cx-rx)),x1=min(W-1,(int)(cx+rx)),y0=max(0,(int)(cy-ry)),y1=min(H-1,(int)(cy+ry));for(int y=y0;y<=y1;y++)for(int x=x0;x<=x1;x++){float dx=(x-cx)/rx,dy=(y-cy)/ry,d2=dx*dx+dy*dy;if(d2>=1)continue;int pi=y*W+x;if(iz<zb[pi])continue;float a=0.34f*(1-d2);unsigned char*px=&fb[pi*3];px[0]=px[0]*(1-a)+24*a;px[1]=px[1]*(1-a)+18*a;px[2]=px[2]*(1-a)+34*a;}}
 Vec3 Lkey=norm(Vec3{-0.45f,0.55f,0.75f}),Lfill=norm(Vec3{0.65f,0.35f,0.55f}),Lrim=norm(Vec3{-0.25f,0.5f,-0.85f});
 vector<CVert> verts;
 for(size_t ni=0;ni<C.nodes.size();ni++){int mi=C.nodes[ni].mesh;if(mi<0)continue;CPrim&p=C.prims[mi];CMat&mat=C.mats[p.mat];const vector<float>&mw=st[ni].weights;verts.resize(p.nv);
  for(int i=0;i<p.nv;i++){Vec3 pos{p.pos[i*3],p.pos[i*3+1],p.pos[i*3+2]},nor{p.nor[i*3],p.nor[i*3+1],p.nor[i*3+2]};
   for(size_t t=0;t<p.tpos.size()&&t<mw.size();t++){float w=mw[t];if(!w)continue;pos.x+=p.tpos[t][i*3]*w;pos.y+=p.tpos[t][i*3+1]*w;pos.z+=p.tpos[t][i*3+2]*w;nor.x+=p.tnor[t][i*3]*w;nor.y+=p.tnor[t][i*3+1]*w;nor.z+=p.tnor[t][i*3+2]*w;}
   Vec3 sp{0,0,0},sn{0,0,0};float wsum=0;for(int k=0;k<4;k++){float w=p.wgt[i*4+k];wsum+=w;if(!w)continue;Mat4&jm=jointMat[p.jnt[i*4+k]];sp=sp+xformP(jm,pos)*w;sn=sn+xformD(jm,nor)*w;}
   if(wsum<1e-6f){sp=xformP(world[ni],pos);sn=xformD(world[ni],nor);}
   sn=norm(sn);CVert&v=verts[i];project(sp+offset,v.sx,v.sy,v.iz);v.u=p.uv[i*2];v.v=p.uv[i*2+1];
   float hemi=0.5f+0.5f*sn.y;float amb=0.24f+0.20f*hemi;float key=max(0.f,dot(sn,Lkey)),fill=max(0.f,dot(sn,Lfill)),rim=max(0.f,dot(sn,Lrim));
   float lr=amb*0.82f+key*0.78f+fill*0.20f+rim*0.30f;float lg=amb*0.78f+key*0.55f+fill*0.22f+rim*0.18f;float lb=amb*1.05f+key*0.38f+fill*0.34f+rim*0.10f;
   if(polyMode){lr=lr*0.92f+0.05f;lg=lg*0.90f+0.035f;lb=lb*0.98f+0.06f;}
   v.r=mat.col[0]*lr;v.g=mat.col[1]*lg;v.b=mat.col[2]*lb;}
  const CTex*tex=mat.tex>=0?&C.texs[mat.tex]:nullptr;
  for(size_t ti=0;ti+2<p.idx.size();ti+=3){CVert a=verts[p.idx[ti]],b=verts[p.idx[ti+1]],c=verts[p.idx[ti+2]];float area=(b.sx-a.sx)*(c.sy-a.sy)-(b.sy-a.sy)*(c.sx-a.sx);if(fabsf(area)<1e-6f)continue;
   int x0=max(0,(int)floorf(min({a.sx,b.sx,c.sx}))),x1=min(W-1,(int)ceilf(max({a.sx,b.sx,c.sx})));int y0=max(0,(int)floorf(min({a.sy,b.sy,c.sy}))),y1=min(H-1,(int)ceilf(max({a.sy,b.sy,c.sy})));float ia=1.f/area;
   for(int y=y0;y<=y1;y++)for(int x=x0;x<=x1;x++){float px=x+0.5f,py=y+0.5f;float w0=((b.sx-px)*(c.sy-py)-(b.sy-py)*(c.sx-px))*ia;float w1=((c.sx-px)*(a.sy-py)-(c.sy-py)*(a.sx-px))*ia;float w2=1-w0-w1;if(w0<0||w1<0||w2<0)continue;float iz=w0*a.iz+w1*b.iz+w2*c.iz;int pi=y*W+x;if(iz<=zb[pi])continue;
    float r=(w0*a.r*a.iz+w1*b.r*b.iz+w2*c.r*c.iz)/iz,g=(w0*a.g*a.iz+w1*b.g*b.iz+w2*c.g*c.iz)/iz,bl=(w0*a.b*a.iz+w1*b.b*b.iz+w2*c.b*c.iz)/iz;
    if(tex){float u=(w0*a.u*a.iz+w1*b.u*b.iz+w2*c.u*c.iz)/iz,v=(w0*a.v*a.iz+w1*b.v*b.iz+w2*c.v*c.iz)/iz;u-=floorf(u);v-=floorf(v);int tx=min(tex->w-1,(int)(u*tex->w)),ty=min(tex->h-1,(int)(v*tex->h));const unsigned char*tp=&tex->px[((size_t)ty*tex->w+tx)*4];if(tp[3]<128)continue;r*=srgb2lin(tp[0]/255.f);g*=srgb2lin(tp[1]/255.f);bl*=srgb2lin(tp[2]/255.f);}
    zb[pi]=iz;unsigned char*out=&fb[pi*3];out[0]=lin2srgb(r);out[1]=lin2srgb(g);out[2]=lin2srgb(bl);}}}
}

static void render(Vec3 cam,Vec3 tgt,float fovDeg,const char* outPath,float animTime,float totalTime){
 Vec3 fwd=norm(tgt-cam), right=norm(cross(fwd,{0,1,0})), up=cross(right,fwd);
 float focal=(H/2.f)/tanf(fovDeg*0.5f*M_PI/180.f);
 auto project=[&](Vec3 p,float&sx,float&sy,float&iz,float&dist){
   Vec3 d=p-cam; float z=dot(d,fwd); dist=z; iz=1.f/max(z,0.05f);
   sx=W/2.f+dot(d,right)*focal*iz; sy=H/2.f-dot(d,up)*focal*iz;};
 if(polyMode){
   for(int y=0;y<H;y++)for(int x=0;x<W;x++){
     Vec3 dir=norm(fwd+right*((x-W/2.f)/focal)+up*(-(y-H/2.f)/focal));
     float u=atan2f(dir.x,-dir.z)/(2.f*(float)M_PI)+0.68f;
     float v=acosf(max(-1.f,min(1.f,dir.y)))/(float)M_PI;
     float rgb[3];sampleImage(polyHDRI,u,v,rgb);
     unsigned char*px=&fb[(y*W+x)*3];px[0]=rgb[0]*255;px[1]=rgb[1]*255;px[2]=rgb[2]*255;}
 } else {
 // dusk sky gradient: indigo top, purple, pink, orange horizon
 struct Stop{float p;int r,g,b;};
 Stop stops[]={{0,0x56,0x54,0x8c},{0.25f,0x9a,0x5f,0x8a},{0.42f,0xe0,0x7a,0x6b},{0.58f,0xf7,0xa6,0x5c},{1,0xff,0xd2,0x9a}};
 for(int y=0;y<H;y++){float p=(float)y/(H-1);int i=0;while(i<3&&p>stops[i+1].p)i++;
   float f=(p-stops[i].p)/(stops[i+1].p-stops[i].p);
   unsigned char r=stops[i].r+(stops[i+1].r-stops[i].r)*f;
   unsigned char g=stops[i].g+(stops[i+1].g-stops[i].g)*f;
   unsigned char b=stops[i].b+(stops[i+1].b-stops[i].b)*f;
   for(int x=0;x<W;x++){unsigned char*px=&fb[(y*W+x)*3];px[0]=r;px[1]=g;px[2]=b;}}
 // low sun glow disc ahead-left, near horizon at end of street
 {
   float sx,sy,iz,dist; project(cam+fwd*180+right*-24+up*17,sx,sy,iz,dist);
   float rad=H*0.075f;
   int x0=max(0,(int)(sx-rad*2.4f)),x1=min(W-1,(int)(sx+rad*2.4f));
   int y0=max(0,(int)(sy-rad*2.4f)),y1=min(H-1,(int)(sy+rad*2.4f));
   for(int y=y0;y<=y1;y++)for(int x=x0;x<=x1;x++){
     float d=sqrtf((x-sx)*(x-sx)+(y-sy)*(y-sy))/rad; if(d>2.4f)continue;
     float a=d<1?0.95f:0.35f*(1-(d-1)/1.4f);
     unsigned char*px=&fb[(y*W+x)*3];
     px[0]=px[0]*(1-a)+255*a;px[1]=px[1]*(1-a)+176*a;px[2]=px[2]*(1-a)+102*a;}
 }
 }
 fill(zb.begin(),zb.end(),0.f);
 Vec3 Lsun=norm({-0.38f,0.20f,-0.90f});     // low dusk sun ahead-left, end of street
 Vec3 Lfill=norm({0.5f,0.45f,0.65f});
 Col fog=C(0xb87a72);
 struct CV{float x,y,z,r,g,b,u,v,nx,ny,nz;}; // view space + shaded color, for near-plane clipping
 auto drawPass=[&](bool transparent){
  for(auto&t:tris){
   if((t.alpha<0.999f)!=transparent)continue;
   CV in[3];
   for(int i=0;i<3;i++){
     Vec3 d=t.p[i]-cam;
     in[i].x=dot(d,right); in[i].y=dot(d,up); in[i].z=dot(d,fwd);
     Vec3 n=t.n[i]; if(dot(n,fwd)>0 && t.alpha>=0.999f) n=n*(-1.f);
     float hemi=0.5f+0.5f*n.y;
     float amb=0.23f+0.22f*hemi;
     float sun=1.25f*max(0.f,dot(n,Lsun));
     float fill=0.14f*max(0.f,dot(n,Lfill));
     Col base=t.c[i];
     in[i].r=srgb2lin(base.r)*(amb*0.82f+sun*1.35f+fill*0.55f);
     in[i].g=srgb2lin(base.g)*(amb*0.78f+sun*0.82f+fill*0.62f);
     in[i].b=srgb2lin(base.b)*(amb*1.05f+sun*0.52f+fill*1.0f);
     in[i].u=t.uv[i][0];in[i].v=t.uv[i][1];in[i].nx=n.x;in[i].ny=n.y;in[i].nz=n.z;
   }
   // clip polygon against near plane z>=0.35 (Sutherland-Hodgman)
   vector<CV> poly(in,in+3), clipped;
   for(size_t i=0;i<poly.size();i++){
     CV cur=poly[i], prv=poly[(i+poly.size()-1)%poly.size()];
     bool curIn=cur.z>=0.35f, prvIn=prv.z>=0.35f;
     if(curIn!=prvIn){
       float f=(0.35f-prv.z)/(cur.z-prv.z);
       clipped.push_back({prv.x+(cur.x-prv.x)*f,prv.y+(cur.y-prv.y)*f,0.35f,
                          prv.r+(cur.r-prv.r)*f,prv.g+(cur.g-prv.g)*f,prv.b+(cur.b-prv.b)*f,
                          prv.u+(cur.u-prv.u)*f,prv.v+(cur.v-prv.v)*f,prv.nx,prv.ny,prv.nz});
     }
     if(curIn)clipped.push_back(cur);
   }
   if(clipped.size()<3)continue;
   for(size_t k=1;k+1<clipped.size();k++){
     CV cv[3]={clipped[0],clipped[k],clipped[k+1]};
     Vert v[3];
     for(int i=0;i<3;i++){
       v[i].iz=1.f/cv[i].z; v[i].dist=cv[i].z;
       v[i].sx=W/2.f+cv[i].x*focal*v[i].iz; v[i].sy=H/2.f-cv[i].y*focal*v[i].iz;
       v[i].r=cv[i].r; v[i].g=cv[i].g; v[i].b=cv[i].b; v[i].u=cv[i].u;v[i].v=cv[i].v;v[i].nx=cv[i].nx;v[i].ny=cv[i].ny;v[i].nz=cv[i].nz;v[i].tex=t.tex;
     }
     float area=(v[1].sx-v[0].sx)*(v[2].sy-v[0].sy)-(v[1].sy-v[0].sy)*(v[2].sx-v[0].sx);
     if(fabsf(area)<1e-6f)continue;
     int x0=max(0,(int)floorf(min({v[0].sx,v[1].sx,v[2].sx}))),x1=min(W-1,(int)ceilf(max({v[0].sx,v[1].sx,v[2].sx})));
     int y0=max(0,(int)floorf(min({v[0].sy,v[1].sy,v[2].sy}))),y1=min(H-1,(int)ceilf(max({v[0].sy,v[1].sy,v[2].sy})));
     if(x1<x0||y1<y0)continue;
     float ia=1.f/area;
     for(int y=y0;y<=y1;y++)for(int x=x0;x<=x1;x++){
       float px=x+0.5f,py=y+0.5f;
       float w0=((v[1].sx-px)*(v[2].sy-py)-(v[1].sy-py)*(v[2].sx-px))*ia;
       float w1=((v[2].sx-px)*(v[0].sy-py)-(v[2].sy-py)*(v[0].sx-px))*ia;
       float w2=1-w0-w1; if(w0<0||w1<0||w2<0)continue;
       float iz=w0*v[0].iz+w1*v[1].iz+w2*v[2].iz;
       int pi=y*W+x;
       if(transparent){ if(iz<zb[pi]-1e-6f)continue; }
       else { if(iz<=zb[pi])continue; }
       float r=(w0*v[0].r*v[0].iz+w1*v[1].r*v[1].iz+w2*v[2].r*v[2].iz)/iz;
       float g=(w0*v[0].g*v[0].iz+w1*v[1].g*v[1].iz+w2*v[2].g*v[2].iz)/iz;
       float b=(w0*v[0].b*v[0].iz+w1*v[1].b*v[1].iz+w2*v[2].b*v[2].iz)/iz;
       if(polyMode&&v[0].tex>=0){
         float u=(w0*v[0].u*v[0].iz+w1*v[1].u*v[1].iz+w2*v[2].u*v[2].iz)/iz;
         float vv=(w0*v[0].v*v[0].iz+w1*v[1].v*v[1].iz+w2*v[2].v*v[2].iz)/iz;
         float rgb[3];sampleImage(polyTex[v[0].tex],u,vv,rgb);
         float tr=srgb2lin(rgb[0]),tg=srgb2lin(rgb[1]),tb=srgb2lin(rgb[2]);
         if(v[0].tex==0){float rough[3];sampleImage(polyTex[2],u,vv,rough);float sheen=(1.f-rough[0])*0.20f;r=r*tr*3.4f+sheen*0.55f;g=g*tg*3.4f+sheen*0.34f;b=b*tb*3.4f+sheen*0.22f;}
         else {r*=tr*2.0f;g*=tg*2.0f;b*=tb*2.0f;}
       }
       float dist=1.f/iz;
       float ff=max(0.f,min(1.f,(dist-104.f)/(285.f-104.f))); ff*=0.58f;
       r=r*(1-ff)+srgb2lin(fog.r)*ff; g=g*(1-ff)+srgb2lin(fog.g)*ff; b=b*(1-ff)+srgb2lin(fog.b)*ff;
       unsigned char*out=&fb[pi*3];
       if(transparent){
         float a=t.alpha;
         out[0]=out[0]*(1-a)+lin2srgb(r)*a; out[1]=out[1]*(1-a)+lin2srgb(g)*a; out[2]=out[2]*(1-a)+lin2srgb(b)*a;
       }else{
         zb[pi]=iz; out[0]=lin2srgb(r);out[1]=lin2srgb(g);out[2]=lin2srgb(b);
       }
     }
   }
  }
 };
 drawPass(false); drawPass(true);
 drawCharacter(chars[0],animTime,{0,0,-6.0f+1.8f*(totalTime-animTime)},cam,fwd,right,up,focal);
 vector<unsigned char> out(OW*OH*3);
 for(int y=0;y<OH;y++)for(int x=0;x<OW;x++)for(int c=0;c<3;c++){
   int sum=0;for(int dy=0;dy<SS;dy++)for(int dx=0;dx<SS;dx++)sum+=fb[((y*SS+dy)*W+x*SS+dx)*3+c];
   out[(y*OW+x)*3+c]=(unsigned char)(sum/(SS*SS));}
 FILE*o=fopen(outPath,"wb");fprintf(o,"P6\n%d %d\n255\n",OW,OH);fwrite(out.data(),1,out.size(),o);fclose(o);
}
int main(int argc,char**argv){
 if(argc<3){fprintf(stderr,"usage: senja_video plain|poly outdir [frames]\n");return 1;}
 polyMode=strcmp(argv[1],"poly")==0;
 auto load0=chrono::steady_clock::now();
 buildWorld();
 loadChar("male-r4-walk.bin",chars[0]);
 if(polyMode){
   polyTex[0]=loadPPM("../../../../pipeline-cpp-polyhaven/senja-9-10/polyhaven/asphalt_02_diff_1k.ppm");
   polyTex[1]=loadPPM("../../../../pipeline-cpp-polyhaven/senja-9-10/polyhaven/concrete_floor_01_diff_1k.ppm");
   polyTex[2]=loadPPM("../../../../pipeline-cpp-polyhaven/senja-9-10/polyhaven/asphalt_02_rough_1k.ppm");
   polyHDRI=loadPPM("../../../../pipeline-cpp-polyhaven/senja-9-10/polyhaven/the_sky_is_on_fire_2k_tonemapped.ppm");
 }
 auto t0=chrono::steady_clock::now();
 printf("LOAD_SECONDS %.3f TRIS %zu MODE %s\n",chrono::duration<double>(t0-load0).count(),tris.size(),argv[1]);
 int nframes=argc>3?atoi(argv[3]):240;
 for(int frame=0;frame<nframes;frame++){
   float time=frame/24.f;
   float animTime=fmodf(time,4.f);
   float charZ=-6.0f+1.8f*time;
   float u=nframes>1?(float)frame/(nframes-1):0;
   float ease=u*u*(3.f-2.f*u);
   float ang=-0.30f+0.60f*ease;
   float dist=14.0f-1.4f*ease;
   float camH=5.2f-0.6f*ease;
   Vec3 cam{sinf(ang)*dist,camH,charZ+cosf(ang)*dist};
   Vec3 tgt{0,3.0f,charZ};
   char path[1024]; snprintf(path,sizeof path,"%s/f-%04d.ppm",argv[2],frame+1);
   render(cam,tgt,38,path,animTime,time);
   if((frame+1)%60==0){printf("FRAME %d/%d\n",frame+1,nframes);fflush(stdout);}
 }
 auto t1=chrono::steady_clock::now();
 printf("RENDER_SECONDS %.3f FRAMES %d\n",chrono::duration<double>(t1-t0).count(),nframes);
 return 0;
}
