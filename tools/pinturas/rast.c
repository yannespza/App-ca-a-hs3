#include <math.h>
#include <stdint.h>
#include <float.h>
// P: posições já na tela (x,y em pixel, w=profundidade de câmera >0). zb guarda 1/w (maior = mais perto)
void raster(const float*P,const int32_t*I,int nt,int W,int H,float*zb,int32_t*tid,float*bc,int base,int cull){
 for(int t=0;t<nt;t++){const float*a=P+3*I[3*t],*b=P+3*I[3*t+1],*c=P+3*I[3*t+2];
  if(a[2]<1||b[2]<1||c[2]<1)continue;
  float ar=(b[0]-a[0])*(c[1]-a[1])-(b[1]-a[1])*(c[0]-a[0]); if(fabsf(ar)<1e-9f)continue; if(cull&&ar*cull<0)continue;
  int x0=fmaxf(0,floorf(fminf(a[0],fminf(b[0],c[0])))),x1=fminf(W-1,ceilf(fmaxf(a[0],fmaxf(b[0],c[0]))));
  int y0=fmaxf(0,floorf(fminf(a[1],fminf(b[1],c[1])))),y1=fminf(H-1,ceilf(fmaxf(a[1],fmaxf(b[1],c[1]))));
  float ia=1/a[2],ib=1/b[2],ic=1/c[2],r=1/ar;
  for(int y=y0;y<=y1;y++)for(int x=x0;x<=x1;x++){float px=x+.5f,py=y+.5f;
   float u=((b[0]-px)*(c[1]-py)-(b[1]-py)*(c[0]-px))*r,v=((c[0]-px)*(a[1]-py)-(c[1]-py)*(a[0]-px))*r,w=1-u-v;
   if(u<-1e-5f||v<-1e-5f||w<-1e-5f)continue; float z=u*ia+v*ib+w*ic; int k=y*W+x; if(z<=zb[k])continue;
   zb[k]=z;tid[k]=t+base;bc[2*k]=u*ia/z;bc[2*k+1]=v*ib/z;}}}
// assa no espaço da pintura: UV em pixel, conservador dá para dilatar depois. cnt = quantos triângulos cobrem
void assa(const float*UV,const int32_t*I,int nt,int N,int32_t*tid,float*bc,uint8_t*cnt){
 for(int t=0;t<nt;t++){const float*a=UV+2*I[3*t],*b=UV+2*I[3*t+1],*c=UV+2*I[3*t+2];
  double ar=(double)(b[0]-a[0])*(c[1]-a[1])-(double)(b[1]-a[1])*(c[0]-a[0]); if(fabs(ar)<1e-9)continue; double r=1/ar;
  int x0=floorf(fminf(a[0],fminf(b[0],c[0]))),x1=ceilf(fmaxf(a[0],fmaxf(b[0],c[0]))),y0=floorf(fminf(a[1],fminf(b[1],c[1]))),y1=ceilf(fmaxf(a[1],fmaxf(b[1],c[1])));
  if(x0<0)x0=0;if(y0<0)y0=0;if(x1>N-1)x1=N-1;if(y1>N-1)y1=N-1;
  for(int y=y0;y<=y1;y++)for(int x=x0;x<=x1;x++){double px=x+.5,py=y+.5;
   double u=((b[0]-px)*(c[1]-py)-(b[1]-py)*(c[0]-px))*r,v=((c[0]-px)*(a[1]-py)-(c[1]-py)*(a[0]-px))*r,w=1-u-v;
   if(u<-1e-6||v<-1e-6||w<-1e-6)continue; int k=y*N+x; if(cnt[k]<255)cnt[k]++; if(tid[k]<0){tid[k]=t;bc[2*k]=u;bc[2*k+1]=v;}}}}
