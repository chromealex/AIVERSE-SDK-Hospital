#pragma once
#include "FloorElevation.h"
#include <cstdint>

namespace ward::vertical_travel {
struct Estimate { int seconds; std::int64_t riseCm; };
// Keep nominal per-level policy, scaled by the actual elevation difference.
// Lift wait is charged per graph edge (legacy behavior), not a car simulation.
inline Estimate estimate(const std::vector<floor_elevation::Anchor>& anchors,int from,int to,
                         int nominalCm,int secondsPerLevel,int waitSeconds=0) {
    if(from==to || secondsPerLevel<1 || secondsPerLevel>600 || waitSeconds<0 || waitSeconds>1800)
        throw std::invalid_argument("Invalid vertical travel policy");
    auto delta=floor_elevation::base(anchors,from,nominalCm)-floor_elevation::base(anchors,to,nominalCm);
    if(delta<0)delta=-delta;
    const auto travel=(delta*secondsPerLevel+nominalCm-1)/nominalCm;
    return {int(travel)+waitSeconds,delta};
}
inline bool allowed(bool stairs,bool imported,bool trolley) {
    return !trolley||(!stairs&&!imported);
}
} // namespace ward::vertical_travel
