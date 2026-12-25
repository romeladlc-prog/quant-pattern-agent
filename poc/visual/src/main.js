import {createChart,CandlestickSeries,HistogramSeries,LineSeries,ColorType} from "lightweight-charts";
import {replaySlice,nextReplayIndex,previousReplayIndex} from "./vendor/replay.ts";
import {createDrawing,normalizeStoredDrawingCollection,serializeDrawingCollection} from "./vendor/drawingEngine.ts";
import {fixture,mean20,contextKey} from "./fixtures.js";
import "./style.css";

const el=id=>document.getElementById(id);
const host=el("chart");
const chart=createChart(host,{autoSize:true,layout:{background:{type:ColorType.Solid,color:"#10151d"},textColor:"#aab8c9"},grid:{vertLines:{color:"#222e3d"},horzLines:{color:"#222e3d"}},timeScale:{timeVisible:true}});
const candles=chart.addSeries(CandlestickSeries,{upColor:"#35b79b",downColor:"#e27480",borderVisible:false,wickUpColor:"#35b79b",wickDownColor:"#e27480"});
const volume=chart.addSeries(HistogramSeries,{priceFormat:{type:"volume"}},1);
const average=chart.addSeries(LineSeries,{color:"#e6bb69",lineWidth:1,priceLineVisible:false,lastValueVisible:false});
let rows=[],index=0,replay=false,drawings=[],rendered=[],mode=null,anchor=null,visible=[];
const key=()=>contextKey(el("ticker").value,el("frame").value,Number(el("count").value));
const pages=["Resumen","Estructuras y patrones","Laboratorio estadístico","Históricos similares","Probabilidades y riesgo","Intermercado","Macro y fundamentales","Inteligencia artificial"];
let page=0;
function showPage(i){
  page=i;
  [...el("nav").children].forEach((b,j)=>b.setAttribute("aria-current",String(j===i)));
  el("workspace").hidden=i!==0;
  el("pending").hidden=i===0;
  el("pending").textContent=pages[i]+" · "+el("ticker").value+" · "+el("frame").value+" — pendiente de integración y validación. No se muestran resultados inventados.";
}
pages.forEach((p,i)=>{const b=document.createElement("button");b.textContent=p;b.onclick=()=>showPage(i);el("nav").append(b)});
function persist(){
  try{localStorage.setItem(key(),JSON.stringify(serializeDrawingCollection(drawings)))}catch{el("status").textContent+=" · almacenamiento no disponible"}
}
function clearRendered(){
  for(const item of rendered){if(item.kind==="level") candles.removePriceLine(item.handle);else chart.removeSeries(item.handle)}
  rendered=[];
}
function paintDrawings(){
  clearRendered();
  if(replay) return; // User drawings may encode hindsight; never display in replay.
  for(const d of drawings){
    if(!d.visible) continue;
    if(d.tool.type==="hline"&&d.anchors[0]){
      rendered.push({kind:"level",handle:candles.createPriceLine({price:d.anchors[0].price,color:"#87a9df",lineWidth:1,axisLabelVisible:true,title:"Nivel"})});
    }else if(d.tool.type==="trendline"&&d.anchors.length===2){
      const pts=d.anchors.map(a=>({time:a.time,value:a.price})).sort((a,b)=>a.time-b.time);
      if(pts[0].time===pts[1].time)continue;
      const line=chart.addSeries(LineSeries,{color:"#87a9df",lineWidth:2,priceLineVisible:false,lastValueVisible:false});
      line.setData(pts);rendered.push({kind:"series",handle:line});
    }
  }
}
function render(fit=false){
  visible=replaySlice(rows,replay,index);
  candles.setData(visible);
  volume.setData(visible.map(b=>({time:b.time,value:b.volume,color:b.close>=b.open?"#267865":"#984c59"})));
  average.setData(el("average").checked?mean20(visible):[]);
  paintDrawings();
  const last=visible.at(-1);
  el("status").textContent=el("ticker").value+" · "+el("frame").value+" · "+visible.length+"/"+rows.length+" barras · "+(replay?"REPLAY sintético":"Histórico sintético")+" · cierre "+last.close.toFixed(2)+" · "+new Date(last.time*1000).toISOString()+(mode?" · Selecciona "+(mode==="trendline"&&!anchor?"primer punto":"punto"):"");
  for(const id of ["horizontal","trend","clear"])el(id).disabled=replay;
  el("back").disabled=!replay||index===0;el("next").disabled=!replay||index===rows.length-1;el("replay").disabled=replay;
  if(fit)chart.timeScale().fitContent();
}
function load(){
  replay=false;mode=null;anchor=null;
  rows=fixture(el("ticker").value,el("frame").value,Number(el("count").value));
  index=rows.length-1;drawings=[];
  try{drawings=normalizeStoredDrawingCollection(JSON.parse(localStorage.getItem(key())||"[]"),{timeframe:el("frame").value,workspaceId:key()})}catch{drawings=[]}
  showPage(page);render(true);
}
for(const id of ["ticker","frame","count"])el(id).onchange=load;
el("replay").onclick=()=>{replay=true;mode=null;anchor=null;index=Math.min(99,rows.length-1);render(true)};
el("back").onclick=()=>{index=previousReplayIndex(index,rows.length);render()};
el("next").onclick=()=>{index=nextReplayIndex(index,rows.length);render()};
el("reset").onclick=()=>{replay=false;index=rows.length-1;render(true)};
el("average").onchange=()=>render();
el("horizontal").onclick=()=>{mode="hline";anchor=null;render()};
el("trend").onclick=()=>{mode="trendline";anchor=null;render()};
el("clear").onclick=()=>{drawings=[];mode=null;anchor=null;persist();render()};
chart.subscribeClick(p=>{
  if(replay||!mode||typeof p.time!=="number"||!p.point)return;
  const price=candles.coordinateToPrice(p.point.y);
  if(price===null||!Number.isFinite(price)||!visible.some(b=>b.time===p.time))return;
  const point={time:p.time,price};
  if(mode==="trendline"&&!anchor){anchor=point;render();return}
  if(anchor&&anchor.time===point.time)return;
  const drawing=createDrawing(mode,anchor?[anchor,point]:[point],{timeframe:el("frame").value,workspaceId:key()},{id:crypto.randomUUID(),order:drawings.length});
  if(drawing){drawings.push(drawing);persist()}
  mode=null;anchor=null;render();
});
load();
