// Deterministic artificial bars; timestamps are illustrative, NOT exchange sessions.
export function fixture(ticker, frame, count) {
  if (!["NVDA","AMD"].includes(ticker) || !["1D","1H"].includes(frame) || ![1000,10000].includes(count)) throw new Error("Invalid fixture context");
  const step = frame === "1D" ? 86400 : 3600;
  const origin = 1704067200;
  let prev = ticker === "NVDA" ? 120 : 75;
  return Array.from({length:count}, (_,i) => {
    const close = Math.max(10, prev + Math.sin(i*1.73)*1.2 + Math.cos(i*.19)*.45 + .012);
    const bar = {time:origin+i*step,open:prev,high:Math.max(prev,close)+.4,low:Math.min(prev,close)-.4,close,volume:Math.round(100000+90000*Math.abs(Math.sin(i*2.7)))};
    prev=close; return bar;
  });
}
export function mean20(rows) {
  let sum=0;
  return rows.flatMap((row,i) => {
    sum+=row.close;
    if(i>=20) sum-=rows[i-20].close;
    return i>=19?[{time:row.time,value:sum/20}]:[];
  });
}
export const contextKey=(ticker,frame,count)=>"quant-poc-v1:"+ticker+":"+frame+":"+count;
