import {readFileSync} from 'node:fs';
import assert from 'node:assert/strict';
import {runInNewContext} from 'node:vm';
const html=readFileSync(new URL('index.html',import.meta.url),'utf8');
const js=html.split('<script>')[1].split('</script>')[0];
const forecast=runInNewContext('('+js.match(/function forecast[^]*?\n\}/)[0]+')');
const campus=[[12,2,1],[24,1.5,.05],[20,.15,.05],[2,.1,6]];
const example=forecast(104,24,25,campus);
assert.equal(example.fit,false);
assert.equal(example.later,true);
assert.equal(example.extra,0);
assert.equal(example.after,3);
let count=0;
for(const d of [1,10,60,104,150,500])
for(const u of [2,10,24,48,120])
for(const reserve of [0,10,25,50,90])
for(const calls of [0,1,12,35])
for(const backups of [0,1,2,5]){
 const jobs=[[calls,2,1],campus[1],campus[2],[backups,.1,6]];
 const result=forecast(d,u,reserve,jobs);
 for(const shifted of [true,false]){
  const b=shifted?0:backups;
  const feasible=n=> (calls+n)*200+3900+10*b<=d*(100-reserve)
       && (calls+n)*100+220+600*b<=u*(100-reserve);
  const slots=shifted?result.after:result.extra;
  assert.equal(shifted?result.later:result.fit,feasible(0));
  assert.ok(!feasible(slots+1));
  if(slots>0)assert.ok(feasible(slots));
 }
 count++;
}
console.log(count+' workload scenarios passed');
