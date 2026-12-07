#include "src/FloorElevation.h"
#include <iostream>
using namespace ward::floor_elevation;
#define CHECK(x) do { if(!(x)) {std::cerr<<"check failed at "<<__LINE__<<'\n';return 1;} } while(false)
int main() {
    std::vector<Anchor> a{{3,811},{1,150}};
    validate(a);
    CHECK(base(a,0,360)==-210 && base(a,1,360)==150);
    CHECK(base(a,2,360)==480 && base(a,3,360)==811 && base(a,4,360)==1171);
    CHECK(base({},0,360)==-360 && base({},1,360)==0 && base({},3,360)==720);
    for(auto invalid:std::vector<std::vector<Anchor>>{{{1,0},{1,300}},{{1,0},{2,199}},{{1,-1}},{{32,0}}}) {
        bool rejected=false;try{validate(invalid);}catch(const std::invalid_argument&){rejected=true;}CHECK(rejected);
    }
    std::cout<<"Floor elevation anchor, legacy, interpolation and limits PASS\n";
}
