import { group, readCity, nextDay, time, escapeHTML } from './observer.js';
function check(value) { if (!value) throw Error('观察台契约不符'); }
const agents = Array.from({ length: 120 }, (_,id) => ({id,place:'park',spot:id?'tree':null}));
const view = group({agents,places:{places:{park:{spots:[{id:'tree',x:.2,y:.3}]},bar:{spots:[]}}}});
check(view.park.people.length===120 && view.park.queue.length===1 && view.park.spots[0].people.length===119 && !view.bar.people.length);
check(nextDay(0)===288 && nextDay(287)===1 && time(425)==='07:05');
check(escapeHTML('<a"&')==='&lt;a&quot;&amp;');
const calls=[];
const mock=async (url,options)=>{ calls.push([url,options?.method]); return {ok:true,json:async()=>url==='/events'?[]:{clock:{tick:5}}}; };
await readCity(0,mock);
await readCity(10,mock);
check(JSON.stringify(calls)===JSON.stringify([['/snapshot',undefined],['/events',undefined],['/advance?ticks=10','POST'],['/events',undefined]]));
let failed=false;
try { await readCity(1,async()=>({ok:false,status:503})); } catch {failed=true;}
check(failed);
