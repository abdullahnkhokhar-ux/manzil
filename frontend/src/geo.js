import { API } from "./config.js";

// Great-circle distance in km between two {lat, lng} points
export const dist = (a,b)=>{const R=6371,r=Math.PI/180,dLa=(b.lat-a.lat)*r,dLo=(b.lng-a.lng)*r;
 const h=Math.sin(dLa/2)**2+Math.cos(a.lat*r)*Math.cos(b.lat*r)*Math.sin(dLo/2)**2;return 2*R*Math.asin(Math.sqrt(h));};

// Real cities only. Areas (district averages from the tourist files) are never used to say where the user is.
export const isCity = d => d.kind !== "area";
export const nearestCity = (q, dests) => {
  let best = null, bk = Infinity;
  for (const d of dests) { if (!isCity(d)) continue; const k = dist(q, d); if (k < bk) { bk = k; best = d; } }
  return best && { city: best, km: bk };
};

const lerp=(a,b,n,alt)=>Array.from({length:n+1},(_,i)=>{const t=i/n;
 return [a.lat+(b.lat-a.lat)*t, a.lng+(b.lng-a.lng)*t, alt?alt*Math.sin(Math.PI*t):0.002];});

export async function buildRoute(mode,from,to){
 if(mode==="plane"){
  const km=dist(from,to); return {ok:true,pts:lerp(from,to,80,Math.min(0.5,km/9000+0.05)),km,hours:km/800+0.75};
 }
 if(mode==="train"){
  // The rail network lives in the backend (backend/geo.py), so the drawn line and the price use the same stations and distance
  try{
   const q=new URLSearchParams({lat1:from.lat,lng1:from.lng,c1:from.country,lat2:to.lat,lng2:to.lng,c2:to.country});
   const j=await (await fetch(`${API}/rail-route?${q}`)).json();
   if(!j.ok) return {ok:false,why:"No train line in the data for this trip. Only the main Pakistan lines are included so far."};
   let pts=[]; for(let i=0;i<j.pts.length-1;i++){const a={lat:j.pts[i][0],lng:j.pts[i][1]},b={lat:j.pts[i+1][0],lng:j.pts[i+1][1]}; pts=pts.concat(lerp(a,b,25));}
   return {ok:true,pts,km:j.km,hours:j.hours,stops:j.stops};
  }catch{return {ok:false,why:"Could not load the rail route. Is the backend running?"};}
 }
 try{
  const u=`https://router.project-osrm.org/route/v1/driving/${from.lng},${from.lat};${to.lng},${to.lat}?overview=simplified&geometries=geojson`;
  const j=await (await fetch(u)).json(); if(j.code!=="Ok") throw 0;
  const r=j.routes[0]; return {ok:true,pts:r.geometry.coordinates.map(([lo,la])=>[la,lo,0.002]),km:r.distance/1000,hours:r.duration/3600};
 }catch{return {ok:false,why:"No road route found between these cities."};}
}
