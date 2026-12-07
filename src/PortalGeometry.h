#pragma once
#include <algorithm>
#include <cstdint>

namespace ward::portal_geometry {
struct Rect { int x,y,w,d; };
inline constexpr int maxDepthCm=100;
inline bool overlap(Rect a,Rect b) {
    return a.x<b.x+b.w && b.x<a.x+a.w && a.y<b.y+b.d && b.y<a.y+a.d;
}
inline Rect strip(Rect face,int depth) {
    return {face.x,face.y,face.w?face.w:depth,face.d?face.d:depth};
}
inline Rect farFace(Rect face,int depth) {
    if(face.w) face.y+=depth; else face.x+=depth;
    return face;
}
inline bool fits(Rect face,int depth,Rect lower,Rect upper) {
    if(depth<1||depth>maxDepthCm||face.w<0||face.d<0||(face.w==0)==(face.d==0))return false;
    if(face.w) return lower.y+lower.d==face.y && upper.y==face.y+depth &&
        face.x>=lower.x && face.x+face.w<=lower.x+lower.w &&
        face.x>=upper.x && face.x+face.w<=upper.x+upper.w;
    return lower.x+lower.w==face.x && upper.x==face.x+depth &&
        face.y>=lower.y && face.y+face.d<=lower.y+lower.d &&
        face.y>=upper.y && face.y+face.d<=upper.y+upper.d;
}
inline bool lineOverlap(Rect a,Rect b) {
    return (a.w&&b.w&&a.y==b.y&&a.x<b.x+b.w&&b.x<a.x+a.w) ||
           (a.d&&b.d&&a.x==b.x&&a.y<b.y+b.d&&b.y<a.y+a.d);
}
inline bool conflicts(Rect a,int ad,Rect b,int bd) {
    if(ad&&bd&&overlap(strip(a,ad),strip(b,bd))) return true;
    return lineOverlap(a,b) || (ad&&lineOverlap(farFace(a,ad),b)) ||
        (bd&&lineOverlap(a,farFace(b,bd))) ||
        (ad&&bd&&lineOverlap(farFace(a,ad),farFace(b,bd)));
}
} // namespace ward::portal_geometry
