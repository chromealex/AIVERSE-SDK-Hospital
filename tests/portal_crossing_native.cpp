#include "src/PortalCrossing.h"
#include <iostream>
using namespace ward::portal_crossing;
#define CHECK(x) do {if(!(x)){std::cerr<<"check failed "<<__LINE__<<'\n';return 1;}}while(false)
int main(){
    Rect door{100,400,100,0},a{0,0,400,400},b{0,425,400,400};
    auto f=ends(door,25,false),r=ends(door,25,true);
    CHECK((f.fromFace==Point{150,400}&&f.toFace==Point{150,425}&&f.mid==Point{150,412}));
    CHECK(r.fromFace==f.toFace&&r.toFace==f.fromFace&&r.mid==f.mid);
    CHECK(inward(door,a,f.fromFace).y==-1&&inward(door,b,f.toFace).y==1);
    auto v=ends({400,100,0,100},25,false);
    CHECK((v.mid==Point{412,150}&&v.toFace==Point{425,150}));
    CHECK(inward({400,100,0,100},a,v.fromFace).x==-1);
    CHECK(inward({400,100,0,100},{425,0,400,400},v.toFace).x==1);
    auto old=ends(door,0,false);CHECK(old.fromFace==old.toFace&&old.mid==old.fromFace);
    auto reject=[](auto fn){try{fn();}catch(const std::invalid_argument&){return true;}return false;};
    CHECK(reject([&]{(void)ends(door,101,false);}));
    CHECK(reject([&]{(void)inward(door,b,f.fromFace);}));
    std::cout<<"Portal crossing faces, directions and legacy midpoint PASS\n";
}
