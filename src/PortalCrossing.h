#pragma once
#include "PortalGeometry.h"
#include <stdexcept>

namespace ward::portal_crossing {
using portal_geometry::Rect;
struct Point { int x,y; bool operator==(const Point&) const = default; };
struct Ends { Point fromFace,toFace,mid; };
// Positive-coordinate near and far faces, in traversal order. The
// legacy line is a zero-depth portal; its two faces coincide.
inline Ends ends(Rect door,int depth,bool reverse) {
    if ((door.w==0)==(door.d==0)||door.w<0||door.d<0||depth<0||depth>portal_geometry::maxDepthCm)
        throw std::invalid_argument("Invalid crossing portal");
    Point a{door.x+door.w/2,door.y+door.d/2};
    Point b{a.x+(door.d?depth:0),a.y+(door.w?depth:0)};
    Point mid{a.x+(door.d?depth/2:0),a.y+(door.w?depth/2:0)};
    return reverse?Ends{b,a,mid}:Ends{a,b,mid};
}
struct Direction { int x,y; };
inline Direction inward(Rect door,Rect room,Point face) {
    if(door.w) {
        if(face.x<room.x||face.x>room.x+room.w) throw std::invalid_argument("Crossing outside room");
        if(face.y==room.y) return {0,1};
        if(face.y==room.y+room.d) return {0,-1};
    } else {
        if(face.y<room.y||face.y>room.y+room.d) throw std::invalid_argument("Crossing outside room");
        if(face.x==room.x) return {1,0};
        if(face.x==room.x+room.w) return {-1,0};
    }
    throw std::invalid_argument("Crossing face not on room boundary");
}
} // namespace ward::portal_crossing
