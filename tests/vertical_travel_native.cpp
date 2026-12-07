#include "src/VerticalTravel.h"
#include <iostream>
using namespace ward::vertical_travel;
#define CHECK(x) do {if(!(x)){std::cerr<<"check failed "<<__LINE__<<'\n';return 1;}}while(false)
int main(){
    std::vector<ward::floor_elevation::Anchor> a{{1,0},{2,330},{3,780}};
    ward::floor_elevation::validate(a);
    CHECK(estimate(a,1,2,360,20).seconds==19);
    CHECK(estimate(a,2,3,360,20).seconds==25);
    CHECK(estimate(a,3,1,360,8,30).seconds==48);
    CHECK(estimate(a,1,3,360,8,30).riseCm==780);
    CHECK(estimate({},1,3,360,8,30).seconds==46);
    CHECK(estimate({},3,1,360,20).seconds==40);
    CHECK(allowed(true,true,false)&&allowed(false,true,false));
    CHECK(!allowed(true,false,true)&&!allowed(false,true,true)&&allowed(false,false,true));
    bool bad=false;try{(void)estimate(a,2,2,360,20);}catch(const std::invalid_argument&){bad=true;}
    CHECK(bad);
    std::cout<<"Vertical travel elevations, legacy timing and trolley policy PASS\n";
}
