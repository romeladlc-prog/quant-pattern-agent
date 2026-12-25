import test from "node:test";
import assert from "node:assert/strict";
import {fixture,mean20,contextKey} from "../src/fixtures.js";
import {replaySlice,nextReplayIndex,previousReplayIndex} from "../src/vendor/replay.ts";
import {createDrawing,serializeDrawingCollection,normalizeStoredDrawingCollection} from "../src/vendor/drawingEngine.ts";
test("deterministic distinct fixtures and ordered timestamps",()=>{
 const a=fixture("NVDA","1D",1000);assert.deepEqual(a,fixture("NVDA","1D",1000));assert.notDeepEqual(a,fixture("AMD","1D",1000));assert.ok(a.every((b,i)=>!i||b.time>a[i-1].time));assert.equal(fixture("AMD","1H",10000).length,10000);
});
test("replay and moving average ignore future",()=>{
 const a=fixture("NVDA","1D",1000), prefix=replaySlice(a,true,99);assert.equal(prefix.length,100);assert.deepEqual(mean20(prefix),mean20(a).filter(p=>p.time<=prefix.at(-1).time));assert.equal(nextReplayIndex(999,1000),999);assert.equal(previousReplayIndex(0,1000),0);
});
test("drawing serialization and context isolation",()=>{
 const scope={timeframe:"1D",workspaceId:contextKey("NVDA","1D",1000)};
 const d=createDrawing("hline",[{time:1704067200,price:123}],scope,{id:"level-1"});assert.ok(d);const restored=normalizeStoredDrawingCollection(serializeDrawingCollection([d]),scope);assert.equal(restored.length,1);assert.equal(restored[0].anchors[0].price,123);assert.notEqual(scope.workspaceId,contextKey("AMD","1D",1000));
});
