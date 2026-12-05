import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { runInNewContext } from 'node:vm';

const html=readFileSync(new URL('../preview/preview.html',import.meta.url),'utf8');
const policy=html.split('// BEGIN PREVIEW QUALITY POLICY')[1]?.split('// END PREVIEW QUALITY POLICY')[0];
assert.ok(policy,'inline policy markers');
const {qualityExtent,needsRefresh}=runInNewContext(policy+'\n({qualityExtent,needsRefresh})');
const dims=(...args)=>{const r=qualityExtent(...args);return [r.width,r.height];};

test('independent quality caps match engine presentation policy',()=>{
  for(const [quality,idle,motion] of [['performance',192,96],['balanced',384,192],['detail',768,384]]){
    assert.deepEqual(dims(2000,2000,false,quality),[idle,idle]);
    assert.deepEqual(dims(2000,2000,true,quality),[motion,motion]);
  }
  assert.deepEqual(dims(2000,1000,false,'detail'),[1024,512]);
  assert.deepEqual(dims(100,50,false,'detail'),[100,50]);
  assert.deepEqual(dims(Infinity,50,false,'detail'),[2,2]);
  assert.deepEqual(dims(2000,2000,false,'__proto__'),[384,384]);
});
test('settled resolution updates even without periodic refresh',()=>{
  const moving={width:192,height:192}, settled={width:384,height:384};
  assert.equal(needsRefresh(500,moving,settled,false,true,0,0),true);
  assert.equal(needsRefresh(500,moving,settled,false,true,0,501),false);
  assert.equal(needsRefresh(500,null,settled,true,false,0,0),false);
});
test('periodic refresh respects hover, toggle and retry delay',()=>{
  const frame={width:384,height:384};
  assert.equal(needsRefresh(1199,frame,frame,true,false,0,0),false);
  assert.equal(needsRefresh(1200,frame,frame,true,false,0,0),true);
  assert.equal(needsRefresh(1200,frame,frame,false,false,0,0),false);
  assert.equal(needsRefresh(1200,frame,frame,true,true,0,0),false);
  assert.equal(needsRefresh(1200,frame,frame,true,false,0,1201),false);
});
test('two panel controls and timer cleanup are present',()=>{
  assert.equal((html.match(/<select data-quality /g)||[]).length,2);
  assert.equal((html.match(/<input data-live /g)||[]).length,2);
  assert.ok(html.includes('clearInterval(v.refreshTimer)'));
});
