/* Reproduce the untouched May 2026 application in a clean, offline browser. */
const fs=require('fs'),path=require('path'),crypto=require('crypto');
const {chromium}=require('playwright');
(async()=>{
 const file=path.resolve(__dirname,'../legacy/index.html'),html=fs.readFileSync(file,'utf8');
 const embedded=JSON.parse(html.match(/var PLAYERS = (\[.*\]);/)[1]);
 const browser=await chromium.launch();const page=await browser.newPage();const errors=[];
 page.on('pageerror',e=>errors.push(e.message));await page.route(/^https?:/,r=>r.abort());
 await page.goto('file://'+file);await page.waitForTimeout(300);
 const runtime=await page.evaluate(()=>PLAYERS.map(p=>({name:p.name,team:p.team,pos:p.pos,fit:p.fit,quality:p.v2_quality,ku_fit:p.v2_ku_fit,translation:p.v2_trans,confidence:p.v2_conf,need:p.v2_need,bpm:p.bpm,overall_ppp:p.overall_ppp,portal:!!p.portal,available_portal:!!p.portal&&!p.committed_to,manual:['Taylen Kinney','Tyran Stokes','Paul Mbiya'].includes(p.name)})));
 const keyed=new Map(embedded.map((p,i)=>[p.name+'|'+p.team,{index:i,fit:p.fit}]));
 for(const p of runtime){const old=keyed.get(p.name+'|'+p.team);if(!old)throw Error('Runtime identity changed');p.id=String(old.index);p.embedded_fit=old.fit;}
 const out={source_commit:'3648246',source_date:'2026-05-12',source_sha256:crypto.createHash('sha256').update(html).digest('hex'),method:'Original application initialization in clean browser with all HTTP requests blocked; weights, position engine, overrides and data unchanged.',browser_errors:errors,players:runtime};
 if(errors.length)throw Error('Legacy browser errors: '+errors.join('; '));
 fs.mkdirSync(path.join(__dirname,'data/legacy-audit'),{recursive:true});
 fs.writeFileSync(path.join(__dirname,'legacy-frozen.json'),JSON.stringify(out,null,2));
 console.log(JSON.stringify({players:runtime.length,score_changes_on_init:runtime.filter(p=>p.fit!==p.embedded_fit).length,top:runtime.slice(0,8).map(p=>({name:p.name,fit:p.fit,embedded:p.embedded_fit})),errors}));await browser.close();
})().catch(e=>{console.error(e);process.exit(1)});
