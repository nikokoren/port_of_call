// Static, local-draft-only editor. Never changes the live harbor registry.
import {readFile,writeFile,mkdir,cp} from 'node:fs/promises';
import {execFileSync} from 'node:child_process';
import {render} from './render.mjs';
const harbors=JSON.parse(await readFile('port_of_call/harbors.json','utf8')).filter(p=>p.verified);
const candidates=JSON.parse(await readFile('scripts/candidate_ports.json','utf8')).map(p=>({...p,candidate:true}));
const landmarks=JSON.parse(await readFile('docs/landmark-sources.json','utf8')).landmarks;
const review=JSON.parse(await readFile('docs/port-fact-poi-review.json','utf8')).facts;
const facts=Object.fromEntries(harbors.map(p=>[p.id,review.filter(f=>f.fact_id.startsWith(p.id+':'))]));
// Candidates have no reviewed POIs yet, so their cards preview draft facts.
const sanFrancisco=await readFile('docs/san-francisco.md','utf8');
const draftDoc=await readFile('docs/candidate-facts.md','utf8');
const draftFacts=id=>{
 const text=id==='san-francisco'?sanFrancisco:draftDoc.split(/^## /m).find(part=>part.split('\n')[0].toLowerCase()===id)||'';
 const rows=[...text.matchAll(/^\| (\d+) \| (.+?) \| \[Source\]/gm)].map(m=>({fact_id:id+':'+m[1],text:m[2]}));
 if(!rows.length)throw Error('No draft facts for candidate port '+id);
 return rows;
};
for(const p of candidates){
 landmarks[p.id]=[];
 facts[p.id]=draftFacts(p.id);
}
harbors.push(...candidates);
const markup={};
for(const port of harbors){
 const html=await render('full',{port,viewport:port.bbox,camera:{center:port.focus||port.center,zoom:port.zoom??11},status:'ok',message:'',total:0,vessels:[],landmarks:[],source:'Map preview',port_fact:{text:facts[port.id][0].text}},{port_facts:true});
 markup[port.id]=html.replaceAll('https://trmnl.com/js/maplibre-gl/5.24.0/','assets/').replace('</aside>','<span class="label label--small" data-editor-count>Map framing preview</span></aside>');
}
const dest='site/framing';await mkdir(dest+'/assets',{recursive:true});
for(const name of ['index.html','editor.css','editor.mjs','bridge.mjs','draft.mjs'])await cp('editor/'+name,dest+'/'+name);
for(const name of ['plugins.js','maplibre-gl.js','maplibre-gl.css'])await cp('var/assets/'+name,dest+'/assets/'+name);
const css=(await readFile('var/assets/plugins.css','utf8')).replaceAll('/fonts/','fonts/');await writeFile(dest+'/assets/plugins.css',css);
await cp('var/assets/fonts',dest+'/assets/fonts',{recursive:true});
await cp('var/assets/licenses',dest+'/licenses',{recursive:true});
const revision=execFileSync('git',['rev-parse','HEAD'],{encoding:'utf8'}).trim();
await writeFile(dest+'/data.json',JSON.stringify({revision,harbors,landmarks:Object.fromEntries(harbors.map(p=>[p.id,landmarks[p.id]])),facts,markup}));
console.log(`Built framing editor for ${harbors.length} harbors / ${Object.values(landmarks).flat().length} POIs; live registry unchanged.`);
