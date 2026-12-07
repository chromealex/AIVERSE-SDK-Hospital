"""Bounded axis-aligned wall construction for explicit two-face portals.

Coordinates in centimetres (plan x,y, vertical z). Pure preflight and geometry,
no bpy, no room footprint changes. This reconstructs the common wall strip,
not the original IFC wall solid.
"""
from collections import defaultdict

MAX_PORTALS = 4096


def has_portal(o):
    return any(k in o for k in ('portalDepthCm','portalRooms','portalHeightCm','portalWallHeightCm'))


def integer(o, key, lo, hi):
    v = o.get(key)
    if type(v) is not int or not lo <= v <= hi:
        raise ValueError('Invalid portal ' + key)
    return v


def box(o):
    return tuple(integer(o,k,-50000 if k in ('x','y') else 0,
                         50000 if k in ('x','y') else 5000) for k in ('x','y','w','d'))


def overlap(a,b):
    return a[0]<b[0]+b[2] and b[0]<a[0]+a[2] and a[1]<b[1]+b[3] and b[1]<a[1]+a[3]


def build_portal_walls(items):
    portals=[o for o in items if has_portal(o)]
    if not portals:
        return []
    if len(portals)>MAX_PORTALS:
        raise ValueError('Portal budget exceeded')
    rooms={r['id']:r for r in items if r['kind']=='room'}
    if len(rooms)!=sum(o['kind']=='room' for o in items):
        raise ValueError('Duplicate room ID')
    groups=defaultdict(list)
    for p in portals:
        if p['kind']!='door':
            raise ValueError('Portal metadata requires door')
        pair=p.get('portalRooms')
        if not isinstance(pair,list) or len(pair)!=2 or not all(isinstance(s,str) for s in pair) or pair[0]==pair[1] or any(s not in rooms for s in pair):
            raise ValueError('Invalid portal room pair')
        a,b=(rooms[s] for s in pair)
        if any((r.get('building','main'),r.get('level',1))!=(p.get('building','main'),p.get('level',1)) for r in (a,b)):
            raise ValueError('Portal crosses building or level')
        x,y,w,d=box(p); ax,ay,aw,ad=box(a); bx,by,bw,bd=box(b)
        depth=integer(p,'portalDepthCm',1,100)
        if (w==0)==(d==0) or not all(v>0 for v in (aw,ad,bw,bd)):
            raise ValueError('Invalid portal footprint')
        vertical=not w
        if vertical:
            face,lo,hi=x,y,y+d
            if ax+aw!=face or bx!=face+depth:
                raise ValueError('Portal face mismatch')
            start,end=max(ay,by),min(ay+ad,by+bd)
        else:
            face,lo,hi=y,x,x+w
            if ay+ad!=face or by!=face+depth:
                raise ValueError('Portal face mismatch')
            start,end=max(ax,bx),min(ax+aw,bx+bw)
        # Keep legacy perpendicular wall return outside clear opening.
        if lo<start+14 or hi>end-14:
            raise ValueError('Portal too near shared wall end')
        if ('portalHeightCm' in p)!=('portalWallHeightCm' in p):
            raise ValueError('Portal height pair required')
        opening=p.get('portalHeightCm',200)
        wall=p.get('portalWallHeightCm',240)
        if type(opening) is not int or type(wall) is not int or not 1<=opening<wall<=1000:
            raise ValueError('Invalid portal height')
        if a.get('shell') or b.get('shell'):
            raise ValueError('Portal wall with shell room not supported')
        groups[(pair[0],pair[1],vertical,face,depth,start,end)].append((lo,hi,opening,wall,p))
    result=[]
    for key,doors in sorted(groups.items()):
        lower,upper,vertical,face,depth,start,end=key
        doors.sort(key=lambda t:(t[0],t[1],t[4]['id']))
        wall=doors[0][3]
        if any(t[3]!=wall for t in doors):
            raise ValueError('Conflicting wall heights')
        strip=(face,start,depth,end-start) if vertical else (start,face,end-start,depth)
        if any(overlap(strip,box(r)) for rid,r in rooms.items() if rid not in (lower,upper)):
            raise ValueError('Wall strip intersects third room')
        if any(overlap(strip,g['strip']) for g in result):
            raise ValueError('Intersecting thick wall strips')
        # Ordinary openings on either removed face cannot silently disappear.
        for q in items:
            if q['kind'] not in ('door','window','entrance','wall') or has_portal(q):
                continue
            x,y,w,d=box(q)
            across,along,length=(x,y,d) if vertical else (y,x,w)
            if length and face<=across<=face+depth and along<end and along+length>start:
                raise ValueError('Legacy wall or opening overlaps thick wall run')
            # Reject perpendicular explicit lines entering the reconstructed
            # strip. A line ending at the strip face is not an intersection.
            cross_length=w if vertical else d
            cross_start=x if vertical else y
            cross_constant=y if vertical else x
            if cross_length and start<cross_constant<end and cross_start<face+depth and cross_start+cross_length>face:
                raise ValueError('Legacy wall or opening crosses thick wall run')
        segments=[]; at=start; openings=[]
        for lo,hi,height,_,p in doors:
            if lo<at:
                raise ValueError('Overlapping portal openings')
            if lo>at:
                segments.append((at,lo,0,wall))
            openings.append(dict(id=p['id'],code=p['code'],lo=lo,hi=hi,height=height))
            at=hi
        if at<end:
            segments.append((at,end,0,wall))
        result.append(dict(lower=lower,upper=upper,vertical=vertical,face=face,depth=depth,start=start,end=end,
                           wallHeight=wall,strip=strip,segments=segments,openings=openings))
    return result


def face_cuts(walls, vertical, constant):
    """Intervals replaced by the thick wall; remove both legacy face walls."""
    return [(g['start'],g['end']) for g in walls if g['vertical']==vertical and constant in (g['face'],g['face']+g['depth'])]


def solid_boxes(group):
    """World-plan boxes (x,y,zmin,w,d,h), with stable owning IDs and parts.

    Full-depth wall piers, one doorway assembly per portal (lintel and floor
    threshold). Reveals are exposed faces of the piers/lintel; no extra trim
    intrudes into the clear opening. Threshold top is exactly z=0.
    """
    vertical,face,depth=group['vertical'],group['face'],group['depth']
    def prism(lo,hi,z0,z1):
        return (face,lo,z0,depth,hi-lo,z1-z0) if vertical else (lo,face,z0,hi-lo,depth,z1-z0)
    out=[]
    for lo,hi,z0,z1 in group['segments']:
        out.append(dict(id=group['lower'],part=f"portal-wall:{int(vertical)}:{face}:{lo}:{hi}",
                        boxes=[prism(lo,hi,z0-12,z1)],primary=False))
    for p in group['openings']:
        lo,hi=p['lo'],p['hi']
        out.append(dict(id=p['id'],part='door',code=p['code'],primary=True,
                        boxes=[prism(lo,hi,-12,0),prism(lo,hi,p['height'],group['wallHeight'])]))
    return out
