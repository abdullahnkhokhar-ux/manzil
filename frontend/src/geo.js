export const CITIES = [
 ["Islamabad","Pakistan",33.68,73.05],["Rawalpindi","Pakistan",33.6,73.04],["Lahore","Pakistan",31.52,74.36],
 ["Karachi","Pakistan",24.86,67.01],["Peshawar","Pakistan",34.01,71.52],["Quetta","Pakistan",30.18,66.99],
 ["Multan","Pakistan",30.2,71.47],["Skardu","Pakistan",35.3,75.63],["Hunza","Pakistan",36.32,74.65],
 ["Dubai","UAE",25.2,55.27],["Istanbul","Turkey",41.01,28.98],["London","United Kingdom",51.51,-0.13],
 ["Paris","France",48.86,2.35],["New York","USA",40.71,-74.0],["Toronto","Canada",43.65,-79.38],
 ["Delhi","India",28.61,77.21],["Kuala Lumpur","Malaysia",3.14,101.69],["Bangkok","Thailand",13.75,100.5],
 ["Tokyo","Japan",35.68,139.69],["Sydney","Australia",-33.87,151.21],["Cairo","Egypt",30.04,31.24],
 ["Riyadh","Saudi Arabia",24.71,46.68],["Baku","Azerbaijan",40.41,49.87],["Tashkent","Uzbekistan",41.3,69.24],
].map(([name,country,lat,lng])=>({name,country,lat,lng,id:name}));

// Main Pakistan rail line, north to south (extend with OpenStreetMap data later)
export const RAIL = ["Peshawar","Rawalpindi","Lahore","Multan","Karachi"];
const RAIL_STATIONS = { Islamabad:"Rawalpindi" };

export const dist = (a,b)=>{const R=6371,r=Math.PI/180,dLa=(b.lat-a.lat)*r,dLo=(b.lng-a.lng)*r;
 const h=Math.sin(dLa/2)**2+Math.cos(a.lat*r)*Math.cos(b.lat*r)*Math.sin(dLo/2)**2;return 2*R*Math.asin(Math.sqrt(h));};
export const nearest = (lat,lng)=>CITIES.reduce((m,c)=>dist({lat,lng},c)<dist({lat,lng},m)?c:m,CITIES[0]);

const lerp=(a,b,n,alt)=>Array.from({length:n+1},(_,i)=>{const t=i/n;
 return [a.lat+(b.lat-a.lat)*t, a.lng+(b.lng-a.lng)*t, alt?alt*Math.sin(Math.PI*t):0.002];});

export async function buildRoute(mode,from,to){
 if(mode==="plane"){
  const km=dist(from,to); return {ok:true,pts:lerp(from,to,80,Math.min(0.5,km/9000+0.05)),km,hours:km/800+0.5};
 }
 if(mode==="train"){
  const f=RAIL.indexOf(RAIL_STATIONS[from.name]||from.name), t=RAIL.indexOf(RAIL_STATIONS[to.name]||to.name);
  if(f<0||t<0) return {ok:false,why:"No train line in the data for this trip. Only main Pakistan lines are included so far."};
  const names=f<=t?RAIL.slice(f,t+1):RAIL.slice(t,f+1).reverse();
  const st=names.map(n=>CITIES.find(c=>c.name===n)); let pts=[],km=0;
  for(let i=0;i<st.length-1;i++){pts=pts.concat(lerp(st[i],st[i+1],25));km+=dist(st[i],st[i+1]);}
  return {ok:true,pts,km:km*1.15,hours:km/55+0.5,stops:names};
 }
 try{
  const u=`https://router.project-osrm.org/route/v1/driving/${from.lng},${from.lat};${to.lng},${to.lat}?overview=simplified&geometries=geojson`;
  const j=await (await fetch(u)).json(); if(j.code!=="Ok") throw 0;
  const r=j.routes[0]; return {ok:true,pts:r.geometry.coordinates.map(([lo,la])=>[la,lo,0.002]),km:r.distance/1000,hours:r.duration/3600};
 }catch{return {ok:false,why:"No road route found between these cities."};}
}
