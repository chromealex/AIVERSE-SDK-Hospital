#pragma once
#include <algorithm>
#include <cstdint>
#include <stdexcept>
#include <vector>

namespace ward::floor_elevation {
struct Anchor { int level, elevationCm; };
// Integer centimetres; legacy level 1 is zero. Explicit anchors use the
// common campus datum. Missing levels interpolate or extrapolate nominally.
inline void validate(std::vector<Anchor>& anchors) {
    std::sort(anchors.begin(),anchors.end(),[](auto a,auto b){return a.level<b.level;});
    for(std::size_t i=0;i<anchors.size();++i) {
        const auto a=anchors[i];
        if(a.level<0||a.level>31||a.elevationCm<0||a.elevationCm>100000)
            throw std::invalid_argument("Invalid floor elevation");
        if(i) {
            const auto p=anchors[i-1];
            if(a.level==p.level||a.elevationCm-p.elevationCm<200*(a.level-p.level))
                throw std::invalid_argument("Floor elevations must increase by at least 2m per level");
        }
    }
}
inline std::int64_t base(const std::vector<Anchor>& sorted,int level,int nominalCm) {
    if(level<0||level>32||nominalCm<200||nominalCm>1000)
        throw std::invalid_argument("Invalid floor elevation query");
    if(sorted.empty()) return std::int64_t(level-1)*nominalCm;
    const auto hi=std::lower_bound(sorted.begin(),sorted.end(),level,[](auto a,int l){return a.level<l;});
    if(hi!=sorted.end()&&hi->level==level) return hi->elevationCm;
    if(hi==sorted.begin()) return std::int64_t(hi->elevationCm)+(level-hi->level)*nominalCm;
    const auto lo=hi-1;
    if(hi==sorted.end()) return std::int64_t(lo->elevationCm)+(level-lo->level)*nominalCm;
    return lo->elevationCm+std::int64_t(hi->elevationCm-lo->elevationCm)*(level-lo->level)/(hi->level-lo->level);
}
} // namespace ward::floor_elevation
