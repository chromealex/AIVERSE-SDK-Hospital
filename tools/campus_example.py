"""Write examples/campus.json: a fictional two-building campus for site tests.

Every name, size and profile value is synthetic. Clearances and speeds are
project parameters of the model, not regulations.
"""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def campus():
    ward = json.loads((ROOT / 'examples/ward.json').read_text())
    items = []
    hubs = [10]

    def add(o):
        items.append({'angle': 0, **o})
        return o

    def hub(room, building, level):
        hubs[0] += 1
        code = f'HUB-{hubs[0]}'
        extra = {} if building == 'main' else dict(building=building)
        add(dict(id=code, code=code, kind='hub', name='Шлюз', x=room['x'] + 30, y=room['y'] + 30, w=25, d=25,
                 level=level, **extra))

    # Emergency building ("main"): the H01 ward on level 1 plus a lift and a level 2 for the skybridge.
    for o in ward['items']:
        o = dict(o, level=1)
        if o['id'] == 'C1':
            o.update(name='Приёмное', passageId='PATH')
        add(o)
    add(dict(id='ENTRANCE-1', code='ENTRANCE-1', kind='entrance', name='Вход', x=160, y=790, w=220, d=0, level=1))
    for level in (1, 2):
        add(dict(id=f'LA{level}', code=f'LA{level}', kind='room', name='Лифт A', use='other', x=540, y=450, w=250,
                 d=340, level=level, connector='lift', connectorId='LA'))
        hub(dict(x=540, y=450), 'main', level)
        add(dict(id=f'DOOR-LA{level}', code=f'DOOR-LA{level}', kind='door', name='Дверь', x=540, y=560, w=0, d=110,
                 level=level))
    add(dict(id='W301', code='W301', kind='room', name='Палата 301', use='ward', x=0, y=0, w=540, d=450, level=2))
    add(dict(id='C2', code='C2', kind='room', name='Коридор 2', use='hall', x=0, y=450, w=540, d=340, level=2,
             passageId='SKY'))
    add(dict(id='DOOR-W301', code='DOOR-W301', kind='door', name='Дверь', x=315, y=450, w=110, d=0, level=2))
    hub(dict(x=0, y=0), 'main', 2)
    hub(dict(x=0, y=450), 'main', 2)

    # Diagnostics building B2: a 24 x 24 m hall per level, a lift on every level, roof lobby on level 3.
    for level in (1, 2, 3):
        hall = add(dict(id=f'H{level}-B', code=f'H{level}-B', kind='room', name=f'Холл {level}', use='hall', x=0,
                        y=0, w=2400, d=2400, level=level, building='B2',
                        **({'passageId': 'PATH'} if level == 1 else {'passageId': 'SKY'} if level == 2 else {})))
        hub(hall, 'B2', level)
        lift = add(dict(id=f'LB{level}', code=f'LB{level}', kind='room', name='Лифт B', use='other', x=2400, y=0,
                        w=250, d=300, level=level, building='B2', connector='lift', connectorId='LB'))
        hub(lift, 'B2', level)
        add(dict(id=f'DOOR-LB{level}', code=f'DOOR-LB{level}', kind='door', name='Дверь', x=2400, y=80, w=0, d=110,
                 level=level, building='B2'))
    add(dict(id='ENTRANCE-B', code='ENTRANCE-B', kind='entrance', name='Вход', x=1000, y=2400, w=220, d=0, level=1,
             building='B2'))

    network = dict(
        nodes=[dict(id=1, x=-40, z=4), dict(id=2, x=-10, z=4), dict(id=3, x=-10, z=40)],
        edges=[dict(id=1, a=1, b=2, type='street_2'), dict(id=2, a=2, b=3, type='street_2')])
    return dict(
        schema=1, seed=204,
        buildings=[dict(id='main', name='Приёмный корпус', site=dict(x=0, y=0, angle=0)),
                   dict(id='B2', name='Диагностический корпус', site=dict(x=5000, y=0, angle=1), roofLoadT=8)],
        levels=[dict(level=2), dict(building='B2', level=2), dict(building='B2', level=3)],
        items=items,
        site=dict(
            profiles=dict(walkCmS=130, trolleyCmS=90, liftWaitS=30, liftSPerLevel=8, levelHeightCm=360,
                          vehicle=dict(lengthCm=700, widthCm=240, turnRadiusCm=600, speedCmS=500, handoverS=180),
                          helipad=dict(safetyMarginCm=300, approachLengthCm=4000, approachSlopePct=12, handoverS=120)),
            connections=[dict(id='PATH', kind='path', widthCm=300),
                         dict(id='SKY', kind='skybridge', widthCm=300)],
            helipads=[dict(id='HP-G', code='HP-G', name='Наземная площадка', placement='ground', x=1500, y=6000,
                           sizeCm=1500, loadT=6, approachDeg=180, room='C1'),
                      dict(id='HP-R', code='HP-R', name='Площадка на кровле', placement='roof', building='B2',
                           x=1200, y=1200, sizeCm=1500, loadT=6, approachDeg=90, room='LB3')],
            roads=dict(network=network),
            gates=[dict(id='GATE-W', name='Въезд с улицы', node=1)],
            dropoffs=[dict(id='AMB-1', code='AMB-1', kind='ambulance', edge=2, at=100, side=-1, canopy=True,
                           room='C1')],
            parking=[dict(id='P-STAFF', code='P-STAFF', name='Персонал', kind='staff', x=-3500, y=1200, w=1800,
                          d=1600, spaces=12, accessible=1, access=2),
                     dict(id='P-AMB', code='P-AMB', name='Скорая', kind='ambulance', x=-3000, y=3200, w=700, d=1500,
                          spaces=2, access=3)]))


if __name__ == '__main__':
    (ROOT / 'examples/campus.json').write_text(json.dumps(campus(), ensure_ascii=False, indent=1) + '\n')
