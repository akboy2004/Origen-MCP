(() => {
  const $=s=>document.querySelector(s);
  const $$=s=>[...document.querySelectorAll(s)];
  const root=document.documentElement;
  function applyTheme(theme) {
    root.dataset.theme=theme;
    $('.theme').setAttribute('aria-label','Switch to '+(theme==='light'?'dark':'light')+' theme');
    $('meta[name=theme-color]').content=theme==='light'?'#f5f6f9':'#08090b';
    window.dispatchEvent(new Event('origen-theme'));
  }
  applyTheme(root.dataset.theme);
  $('.theme').onclick=()=>{
    applyTheme(root.dataset.theme==='dark'?'light':'dark');
    try{localStorage.setItem('origen-theme',root.dataset.theme)}catch{}
  };
  const nav=$('nav'), menu=$('#menu');
  function openMenu(open) {
    nav.classList.toggle('open',open);
    menu.setAttribute('aria-expanded',open);
    menu.setAttribute('aria-label',open?'Close navigation':'Open navigation');
  }
  menu.onclick=()=>openMenu(!nav.classList.contains('open'));
  document.addEventListener('click',e=>{if(!menu.contains(e.target))openMenu(false)});
  document.addEventListener('focusin',e=>{if(!e.target.closest('header'))openMenu(false)});
  document.addEventListener('keydown',e=>{
    if(e.key==='Escape'&&nav.classList.contains('open')){openMenu(false);menu.focus()}
  });
  const links=$$('nav a'), sections=links.map(a=>$(a.hash));
  function current() {
    let i=sections.findLastIndex(el=>el.getBoundingClientRect().top<=innerHeight*.32);
    if(scrollY+innerHeight>=root.scrollHeight-3)i=links.length-1;
    links.forEach((el,n)=>n===Math.max(i,0)?el.setAttribute('aria-current','location'):el.removeAttribute('aria-current'));
  }
  window.addEventListener('scroll',current,{passive:true});current();
  for(const btn of $$('.command button'))btn.onclick=async()=>{
    const code=btn.previousElementSibling;
    try{await navigator.clipboard.writeText(code.textContent);$('#copied').textContent='Copied to clipboard.'}
    catch{
      const range=document.createRange();range.selectNodeContents(code);
      const s=getSelection();s.removeAllRanges();s.addRange(range);
      $('#copied').textContent='Text selected. Use Copy to save it.';
    }
    setTimeout(()=>$('#copied').textContent='',2600);
  };
  // Project the same solids exported to glTF and to the local V64 adapter.
  const scene=$('#scene'), g=scene.getContext('2d');
  const spec={gates:3,accent:'orange'}, colors={orange:'#ff6300',ice:'#29caff',mint:'#37f5b0'};
  const initialAngle=-.53;
  let angle=initialAngle,wire=false,drag,raf;
  function draw() {
    raf=null;
    const w=scene.clientWidth,h=scene.clientHeight;
    if(!w||!h)return;
    const scale=Math.min(2,devicePixelRatio+0.5);
    scene.width=Math.round(w*scale);scene.height=Math.round(h*scale);
    g.scale(scale,scale);
    const sn=Math.sin(angle),cs=Math.cos(angle),rise=.355,cos=Math.sqrt(1-rise*rise);
    const parts=OrigenScene.plan(spec),depth=parts[0].size[2],ink=colors[spec.accent];
    const width=Math.abs(cs)*4700+Math.abs(sn)*depth;
    const height=(Math.abs(sn)*4700+Math.abs(cs)*depth)*rise+3440*cos;
    const zoom=.85*Math.min(w/width,h/height);
    function project(x,y,z){
      const d=z*cs+x*sn;
      return [w/2+(x*cs-z*sn)*zoom,h/2+(d*rise-(y-1720)*cos)*zoom,d*cos+y*rise];
    }
    function path(pts){
      g.beginPath();pts.forEach(([x,y])=>g.lineTo(x,y));
    }
    for(let k=-12;k<=12;k++){
      for(const edge of [[[k*600,0,-7200],[k*600,0,7200]],[[-7200,0,k*600],[7200,0,k*600]]]){
        path(edge.map(v=>project(...v)));g.strokeStyle='#ccddee19';g.lineWidth=.7;g.stroke();
      }
    }
    const faces=[];
    for(const {size,center,material} of parts){
      const active=material===spec.accent;
      const palette=active?[ink,ink,ink]:material==='steel'?['#717988','#e4e7ed','#adb5c1']:['#292f38','#626974','#393f49'];
      for(let a=0;a<3;a++){
        const side=Math.sign([sn,rise,cs][a]);
        const vertices=[[-1,-1],[1,-1],[1,1],[-1,1]].map(([u,v])=>{
          const p=[...center];
          for(const [i,n] of [side,u,v].entries()){
            const j=(a+i)%3;p[j]+=n*size[j]/2;
          }
          return project(...p);
        });
        faces.push({vertices,z:vertices.reduce((sum,p)=>sum+p[2],0)/4,active,color:palette[a]});
      }
    }
    // Painter's order plus a depth buffer for intersecting projections.
    // Shaded triangles use orthographic depth, so long rails can run behind a post.
    faces.sort((a,b)=>a.z-b.z);
    if(!wire) {
      const W=scene.width,H=scene.height;
      const pixels=g.getImageData(0,0,W,H),buf=pixels.data,depths=new Float32Array(W*H).fill(-Infinity);
      for(const {vertices,color} of faces){
        const rgb=parseInt(color.slice(1),16);
        const v=vertices.map(([x,y,z])=>[x*scale,y*scale,z]);
        const [x,y,z]=v[0],ax=v[1][0]-x,ay=v[1][1]-y,bx=v[3][0]-x,by=v[3][1]-y;
        const det=ax*by-ay*bx;
        if(Math.abs(det)<.0001)continue;
        const xs=v.map(p=>p[0]),ys=v.map(p=>p[1]);
        const xmin=Math.max(0,Math.floor(Math.min(...xs))),xmax=Math.min(W-1,Math.ceil(Math.max(...xs)));
        const ymin=Math.max(0,Math.floor(Math.min(...ys))),ymax=Math.min(H-1,Math.ceil(Math.max(...ys)));
        for(let j=ymin;j<=ymax;j++)for(let i=xmin;i<=xmax;i++){
          const u=((i-x)*by-(j-y)*bx)/det,t=((j-y)*ax-(i-x)*ay)/det;
          if(u<0||t<0||u>1||t>1)continue;
          const D=z+u*(v[1][2]-z)+t*(v[3][2]-z),index=j*W+i;
          if(D<depths[index])continue;
          depths[index]=D;
          const f=Math.min(u,1-u)*Math.hypot(ax,ay)<1.5||Math.min(t,1-t)*Math.hypot(bx,by)<1.5?1.26:.95+.1*u;
          const k=index*4;
          buf[k]=(rgb>>16)*f;buf[k+1]=((rgb>>8)&255)*f;buf[k+2]=(rgb&255)*f;buf[k+3]=255;
        }
      }
      g.putImageData(pixels,0,0);
    }else for(const {vertices,active} of faces) {
      path(vertices);g.closePath();g.strokeStyle=active?ink:'#d5e0f174';g.lineWidth=.88;g.stroke();
    }
  }
  function render(){if(!raf)raf=requestAnimationFrame(draw)}
  function refresh(){
    $('#prompt').textContent='“Build '+spec.gates+' transit gate'+(spec.gates>1?'s':'')+' with '+spec.accent+(spec.accent==='ice'?' blue':'')+' light strips on a graphite deck.”';
    $('#metrics').textContent=OrigenScene.plan(spec).length+' PARTS';
    for(const b of $$('fieldset button'))b.setAttribute('aria-pressed',String(spec[b.dataset.param])===b.value);
    render();
  }
  for (const [parameter,values,field] of [['gates',[1,2,3,4,5],'#numbers'],['accent',OrigenScene.accents,'#accents']]){
    for(const v of values){
      const b=document.createElement('button');
      b.textContent=String(v).replace(/^./,x=>x.toUpperCase());b.value=v;b.dataset.param=parameter;
      if(colors[v]){const dot=document.createElement('i');dot.style.setProperty('--color',colors[v]);b.prepend(dot)}
      b.onclick=()=>{spec[parameter]=v;refresh()};$(field).append(b);
    }
  }
  function phase(step) {
    ['#propose','#review','#export'].forEach((sel,i)=>$(sel).hidden=i!==step);
    $$('#steps li').forEach((li,i)=>i===step?li.setAttribute('aria-current','step'):li.removeAttribute('aria-current'));
    $('#phase').textContent=['PREVIEW','REVIEW','READY'][step];
    const heading=$('.work > div:not([hidden]) h3');
    heading.tabIndex=-1;heading.focus({preventScroll:true});
    const rect=heading.getBoundingClientRect();
    if(rect.top<65||rect.bottom>innerHeight-120)heading.scrollIntoView({block:'center'});
  }
  $('#inspect').onclick=()=>{
    const rows=OrigenScene.plan(spec);
    $('#reviewSummary').textContent=rows.length+' new meshes · '+spec.accent+' strips. Export makes two files available. Blender still requires local approval.';
    const tbody=$('.plan tbody');tbody.replaceChildren();
    for(const p of rows){
      const tr=tbody.insertRow();
      tr.insertCell().textContent=p.name;tr.insertCell().textContent=p.size.join(' × ');
    }
    $('.plan').scrollTop=0;phase(1);
  };
  function attach(link,data,type){
    if(link.href)URL.revokeObjectURL(link.href);
    link.href=URL.createObjectURL(new Blob([JSON.stringify(data,null,2)+'\n'],{type}));
  }
  $('#approve').onclick=()=>{
    attach($('#save'),OrigenScene.gltf(spec),'model/gltf+json');
    attach($('#planSave'),OrigenScene.request(spec),'application/json');
    $('#result').textContent='Import the glTF directly, or send the JSON plan to origen_scene_request with a local MCP client. Check the '+OrigenScene.plan(spec).length+' parts in a disposable Blender scene.';
    phase(2);
  };
  for(const b of $$('.back'))b.onclick=()=>phase(0);
  $('#home').onclick=()=>{angle=initialAngle;render()};
  $('#wire').onclick=()=>{wire=!wire;$('#wire').setAttribute('aria-pressed',wire);render()};
  scene.onpointerdown=e=>{if(e.isPrimary){drag={x:e.clientX,angle};scene.setPointerCapture(e.pointerId)}};
  scene.onpointermove=e=>{if(drag&&e.isPrimary){angle=drag.angle+(e.clientX-drag.x)*5/scene.clientWidth;render()}};
  scene.onlostpointercapture=()=>drag=null;
  scene.onkeydown=e=>{
    if(['ArrowLeft','ArrowRight'].includes(e.key)){angle+=e.key==='ArrowLeft'?-.18:.18;e.preventDefault();render()}
  };
  new ResizeObserver(render).observe(scene);
  refresh();
})();
(() => {
  const dialog=document.querySelector('dialog');
  document.querySelector('#photo').onclick=()=>dialog.showModal();
  dialog.querySelector('button').onclick=()=>dialog.close();
  const input=document.querySelector('#file'),out=document.querySelector('#verdict');
  input.onchange=async()=>{
    const file=input.files[0];
    if(!file){out.textContent='The file stays on your device.';return}
    const mismatch='File differs from this V64 ZIP. Do not run it.';
    if(file.size!==4569819){out.textContent=mismatch;return}
    try{
      const hash=await crypto.subtle.digest('SHA-256',await file.arrayBuffer());
      if(file!==input.files[0])return;
      const hex=Array.from(new Uint8Array(hash),b=>b.toString(16).padStart(2,'0')).join('');
      out.textContent=hex==='84d81799b5e9cc89a3ff3bbac7b6b6cf31cc6152f0c0ce30701817ced2836344'
        ?'SHA-256 matches this V64 ZIP. Verify publisher trust separately.':mismatch;
    }catch{out.textContent='Use HTTPS or compare the SHA-256 locally with the checksum above.'}
  };
})();
