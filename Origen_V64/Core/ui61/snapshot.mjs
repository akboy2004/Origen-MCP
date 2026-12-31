// Intentionally aggregate-only. Never copy job IDs, ports, paths or input/output text.
export function snapshot(state,now=new Date()){
 const jobs=state.jobs;
 const count=(...names)=>jobs.filter(j=>names.includes(j.state)).length;
 const label=n=>Number.isSafeInteger(n)&&n>=0?String(n):'0';
 const cells=[['Awaiting review',count('pending','review')],['In progress',count('approved','running')],['Uncertain',count('uncertain')],['Paired tools',state.paired],
              ['Preview inbox',state.previews],['Collected',count('collected')]];
 return '<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">'+
 '<meta http-equiv="Content-Security-Policy" content="default-src \'none\';style-src \'unsafe-inline\';base-uri \'none\';form-action \'none\'">'+
 '<title>Origen Studio · Offline report</title><style>body{background:#0e141b;color:#ecf3fa;font:16px/1.55 system-ui,sans-serif;margin:0 auto;padding:22px;max-width:700px}h1{line-height:1.2;margin:.4em 0}p{color:#b1bed0}strong{color:#86ebce}section{display:grid;grid-template-columns:repeat(auto-fit,minmax(128px,1fr));gap:12px;margin:25px 0}div{background:#17212c;border-radius:14px;border:1px solid #303a48;padding:14px;font-size:14px}b{display:block;font-size:28px}li{padding:7px 0}</style></head>'+
 '<body><strong>ORIGEN / STUDIO · V64</strong><h1>Offline status</h1><p>'+now.toISOString().slice(0,19).replace('T',' ')+' UTC · '+(state.paused?'Paused':'Open for requests')+'</p>'+
 '<section>'+cells.map(([title,n])=>'<div>'+title+'<b>'+label(n)+'</b></div>').join('')+'</section><h2>Requests by editor</h2><ul>'+
 ['Blender','Unity','Unreal','Paired'].map(engine=>'<li>'+engine+' · '+jobs.filter(j=>j.engine===engine.toLowerCase()).length+'</li>').join('')+
 '</ul><p>Counts cover unexpired Studio tickets at export time. This file does not connect to your computer. Review individual actions in the local Studio window.</p></body></html>';
}
