#include "src/PortalGeometry.h"
#include <iostream>
using namespace ward::portal_geometry;
#define CHECK(x) do {if(!(x)){std::cerr<<"check failed "<<__LINE__<<'\n';return 1;}}while(false)
int main(){
    Rect a{0,0,400,400}, b{0,425,400,400}, f{100,400,100,0};
    CHECK(fits(f,25,a,b));
    CHECK(!fits(f,24,a,b));CHECK(!fits(f,101,a,b));CHECK(!fits(f,25,b,a));
    CHECK(!fits({350,400,100,0},25,a,b));
    CHECK(farFace(f,25).y==425&&strip(f,25).d==25);
    CHECK(conflicts(f,25,{120,425,20,0},0));
    CHECK(conflicts(f,25,{120,400,20,0},25));
    CHECK(!conflicts(f,25,{200,400,100,0},25));
    CHECK(overlap(strip(f,25),{110,410,20,5}));
    CHECK(fits({400,100,0,100},25,a,{425,0,400,400}));
    CHECK(!fits({400,100,1,100},25,a,{425,0,400,400}));
    std::cout<<"Portal geometry, two faces and conflicts PASS\n";
}
