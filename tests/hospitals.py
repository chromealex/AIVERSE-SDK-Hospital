"""Run both hospital examples with the installed native packages."""
from pathlib import Path
import json
import sys
import tempfile

root = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(root/'tools'))
from headless import Ward

for name in ['valley', 'ocean-b']:
    plan = json.loads((root/'examples'/(name+'.json')).read_text())
    with tempfile.TemporaryDirectory() as scratch:
        service = Ward(Path(sys.argv[1]).resolve(), Path(scratch))
        validated = service(dict(action='validate', plan=plan))
        assert not validated['issues'], validated['issues']
        state = service(dict(action='start', role='tester', revision=0, plan=plan))['state']
        assert service(dict(action='read',role='tester'))['draft']['plan'] == plan
        assert state['plan'] == plan
        graph = {}
        for edge in state['links']:
            a, b = edge['from'], edge['to']
            graph.setdefault(a,set()).add(b)
            graph.setdefault(b,set()).add(a)
        assert state['ward'] in graph[state['hall']]
        assert set(graph)=={q['code'] for q in plan['items'] if q['kind']=='room'}
        if name=='valley':
            assert 'LOBBY' in graph['ENTRY'] and 'CHECK' in graph['LOBBY']
            assert 'L-LIFT' in graph['LIFT'] and 'L-STAIR' in graph['STAIR']
            assert 'LEFT' in graph['ER']
            for code, expected in {'LOBBY':{'sofa','coffee','berry','visitor'},
                                   'CAFE':{'cafe','dining','stool'},'CONF':{'meeting','swivel'},
                                   'MRI':{'mri'},'XR':{'xray'},'CT':{'scanner'},'RX':{'dispensary'},
                                   'GYM':{'treadmill'},'KITCHEN':{'galley'}}.items():
                room=next(q for q in plan['items'] if q['code']==code)
                kinds={q['kind'] for q in plan['items'] if q['level']==room['level']
                       and room['x']<=q['x']<room['x']+room['w'] and room['y']<=q['y']<room['y']+room['d']}
                assert expected<=kinds,(code,expected-kinds)
            entrance=next(q for q in plan['items'] if q['kind']=='entrance' and q['name']=='Главный вход')
            entrance['y']-=280
            assert any(e['id']==entrance['id'] for e in service(dict(action='validate',plan=plan))['issues'])
            entrance['y']+=280
            next(q for q in plan['items'] if q.get('connector')=='stairs').pop('connector')
            assert service(dict(action='validate',plan=plan))['issues']
        print(name, len(graph), 'connected rooms,',len(state['links']),'links, shift and draft passed')
