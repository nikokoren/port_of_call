import http from 'node:http';
import path from 'node:path';
import {readFile} from 'node:fs/promises';
import {render,layouts} from './render.mjs';
const types={'.css':'text/css','.js':'text/javascript','.ttf':'font/ttf','.woff2':'font/woff2','.png':'image/png'};
http.createServer(async(req,res)=>{
 try {
  const u=new URL(req.url,'http://localhost');
  if(u.pathname.startsWith('/assets/')||u.pathname.startsWith('/fonts/')) {
   const rel=u.pathname.startsWith('/fonts/')?u.pathname.slice(1):u.pathname.slice(8);
   const file=path.resolve('var/assets',rel);
   if(!file.startsWith(path.resolve('var/assets')+path.sep))throw new Error('path');
   res.setHeader('Content-Type',types[path.extname(file)]||'application/octet-stream');res.end(await readFile(file));return;
  }
  const layout=u.searchParams.get('layout')||'full';
  if(!layouts.includes(layout))throw new Error('layout');
  const fixture=u.searchParams.get('fixture')||'helsinki';
  if(!/^[a-z_-]+$/.test(fixture))throw new Error('fixture');
  let data=JSON.parse(await readFile('fixtures/'+fixture+'.json','utf8'));
  const approved=u.searchParams.get('framing')==='approved';
  const mapOnly=approved&&u.searchParams.has('port');
  if(approved){
   const registry=JSON.parse(await readFile('port_of_call/harbors.json','utf8'));
   const port=registry.find(p=>p.id===(u.searchParams.get('port')||data.port.id)&&p.verified);
   if(!port)throw new Error('Unknown reviewed harbor');
   const profiles=Object.fromEntries(Object.entries(port.cameras).map(([k,c])=>[k,{center:c.focus,zoom:c.zoom}]));
   const camera={...profiles.og,profiles};
   if(mapOnly){
    const fact=JSON.parse(await readFile('docs/port-fact-poi-review.json','utf8')).facts.find(f=>f.fact_id===port.id+':0');
    data={port,camera,viewport:port.bbox,status:'ok',message:'',source:'Map preview',vessels:[],total:0,landmarks:[],port_fact:{id:fact.fact_id,text:fact.text},demo:false};
   }else data.camera=camera;
  }
  // Controlled density comparison: subset the SAME archived source capture.
  // Coordinates, timestamps and the fixed camera remain untouched.
  const candidates=Number(u.searchParams.get('candidates'));
  if(candidates>0&&Number.isInteger(candidates)){
   data.vessels=data.vessels.slice(0,candidates);data.shown=data.vessels.length;data.omitted=data.total-data.shown;
  }
  // Current, independently sourced reference context may accompany archived
  // observations; this never changes their vessel positions or timestamps.
  if(!data.landmarks)data.landmarks=JSON.parse(await readFile('docs/landmark-sources.json','utf8')).landmarks[data.port?.id]||[];
  // Reference-only test: choose a reviewed static fact and its current POIs.
  // Archived vessel observations, their timestamps and camera stay untouched.
  const poiReview=u.searchParams.get('poi-review')==='true';
  if(poiReview){
   const id=data.port.id+':'+u.searchParams.get('fact');
   const row=JSON.parse(await readFile('docs/port-fact-poi-review.json','utf8')).facts.find(f=>f.fact_id===id);
   if(!row)throw new Error('Unknown reviewed fact');
   data.port_fact={id:row.fact_id,text:row.text,source_url:row.source_url};
   data.landmarks=JSON.parse(await readFile('docs/landmark-sources.json','utf8')).landmarks[data.port.id]
    .toSorted((a,b)=>Number(!a.fact_ids.includes(id))-Number(!b.fact_ids.includes(id))).slice(0,8)
    .map(r=>({...r,fact_related:r.fact_ids.includes(id)}));
  }
  if(mapOnly)data.landmarks=JSON.parse(await readFile('docs/landmark-sources.json','utf8')).landmarks[data.port.id].slice(0,8).map(r=>({...r,fact_related:r.fact_ids.includes(data.port_fact.id)}));
  // Fixtures are captured at the full observation box; optionally preview a nested framing.
  const factor=Number(u.searchParams.get('frame'));
  if(factor>0&&factor<=1&&data.viewport){const [w,s,e,n]=data.viewport,x=(w+e)/2,y=(s+n)/2;
   data.viewport=[x-(e-w)*factor/2,y-(n-s)*factor/2,x+(e-w)*factor/2,y+(n-s)*factor/2];}
  let markup=(await render(layout,data,{ship_labels:u.searchParams.get('labels')==='on',port_facts:u.searchParams.get('facts')==='true',map_legend:u.searchParams.get('legend')==='true'}))
   .replaceAll('https://trmnl.com/js/maplibre-gl/5.24.0/','/assets/');
  if(mapOnly)markup=markup.replace('</aside>','<span class="label label--small" data-editor-count>Map framing preview</span></aside>');
  let provenance='';
  if(mapOnly)provenance='<div class="description p--2">Approved framing review · no vessel data</div>';
  else if(!data.demo) {
    const date=new Date(data.snapshot_at).toLocaleDateString('en-GB',{day:'2-digit',month:'short',year:'numeric',timeZone:'UTC'});
    const tag=poiReview?'POI REFERENCE TEST · archive':(['stale','empty','unavailable','warming'].includes(fixture)||fixture.startsWith('spotlight-layout-test')||fixture==='spotlight-fallback')?'STATE TEST · archive':'Archive';
    provenance=`<div class="description p--2" data-preview-provenance>${tag} · ${date} · Historical test capture, not current traffic</div>`;
  }
  const device=u.searchParams.get('device')||'og';
  const x=device==='x'||device==='portrait';
  const portrait=device==='portrait'||device==='og-portrait';
  // TRMNL X is the framework's screen--v2: a 1040x780 CSS screen at UI scale 1,
  // rendered at 1.8x device pixels for the 1872x1404 panel.
  const [w,h]=device==='portrait'?[780,1040]:device==='og-portrait'?[480,800]:x?[1040,780]:[800,480];
  const dark=u.searchParams.get('dark')==='true';
  // Dimensions use the requested X panel; no assumption about evolving device aliases.
  const mashup=u.searchParams.get('mashup')==='true'&&layout!=='full';
  const width=!mashup&&(layout==='half_vertical'||layout==='quadrant')?w/2:w;
  const height=!mashup&&(layout==='half_horizontal'||layout==='quadrant')?h/2:h;
  const one=`<div class="${mashup?'':'preview-view '}view view--${layout}">${markup}</div>`;
  const kind={half_horizontal:'1Tx1B',half_vertical:'1Lx1R',quadrant:'2x2'}[layout];
  const inner=mashup?`<div class="mashup mashup--${kind}">${one.repeat(layout==='quadrant'?4:2)}</div>`:one;
  res.setHeader('Content-Type','text/html');res.end(`<!DOCTYPE html><html><head><meta charset="utf-8">
   <link rel="stylesheet" href="/assets/plugins.css"><script src="/assets/plugins.js"></script>
   <style>html,body{margin:0;padding:0;background:white}.screen{isolation:isolate;position:relative!important;width:${width}px!important;height:${height}px!important;--screen-w:${w}px;--screen-h:${h}px;--device-ui-scale:1;--ui-scale:1;--content-scale:1;--color-depth:${x?4:device==='onebit'?1:2}}
   .preview-view{position:absolute;inset:0;width:100%;height:100%}</style></head>
   <body class="trmnl">${provenance}<div class="screen screen--no-bleed screen--${x?'v2':'og'} screen--${x?'lg':'md'} screen--${x?'4':device==='onebit'?'1':'2'}bit ${dark?'screen--dark-mode':''} ${portrait?'screen--portrait':''}">${inner}</div></body></html>`);
 } catch(e) {res.statusCode=500;res.end(e.message);}
}).listen(8787,'127.0.0.1',()=>console.log('Preview renderer listening on port 8787'));
