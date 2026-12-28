#include <math.h>
#include <stdint.h>
static inline uint32_t h3(int x,int y,int z,uint32_t s){uint32_t h=s*374761393u+(uint32_t)x*668265263u+(uint32_t)y*2147483647u+(uint32_t)z*3266489917u;h=(h^(h>>13))*1274126177u;h^=h>>16;h*=2246822519u;return h^(h>>13);}
static inline float gd(uint32_t h,float x,float y,float z){static const float G[12][3]={{1,1,0},{-1,1,0},{1,-1,0},{-1,-1,0},{1,0,1},{-1,0,1},{1,0,-1},{-1,0,-1},{0,1,1},{0,-1,1},{0,1,-1},{0,-1,-1}};const float*g=G[h%12];return g[0]*x+g[1]*y+g[2]*z;}
static inline float f5(float t){return t*t*t*(t*(t*6-15)+10);}
static float pn(float x,float y,float z,uint32_t s){int X=floorf(x),Y=floorf(y),Z=floorf(z);x-=X;y-=Y;z-=Z;float u=f5(x),v=f5(y),w=f5(z);
#define K(a,b,c) gd(h3(X+a,Y+b,Z+c,s),x-a,y-b,z-c)
 float a=K(0,0,0),b=K(1,0,0),c=K(0,1,0),d=K(1,1,0),e=K(0,0,1),f=K(1,0,1),g=K(0,1,1),h=K(1,1,1);
 a+=u*(b-a);c+=u*(d-c);e+=u*(f-e);g+=u*(h-g);a+=v*(c-a);e+=v*(g-e);return a+w*(e-a);}
void fbm(const float*P,int n,float*o,float esc,int oit,float ganho,int seed){
 for(int i=0;i<n;i++){float s=0,a=1,k=esc,t=0;for(int j=0;j<oit;j++){s+=a*pn(P[3*i]*k,P[3*i+1]*k,P[3*i+2]*k,seed+j*17);t+=a*a;a*=ganho;k*=2.03f;}o[i]=s/sqrtf(t)*1.0f;}}
