(() => {
  const $ = s => document.querySelector(s);
  const all = s => [...document.querySelectorAll(s)];
  const root=document.documentElement;
  const sections=all('section');
  const num=i=>String(i+1).padStart(2,'0');
  const brief=['Verify ZIP','MCP Hub','Connect AI','Codex','Studio','Editor','First edit','Other clients','Pairing','PNG preview','Switch clients','Characters','Repair','Controls','Help'];
  const remember=(key,value)=>{try{localStorage.setItem('origen-'+key,value)}catch{}};
  function saved(key){try{return localStorage.getItem('origen-'+key)}catch{return null}}
  const theme=$('.theme');
  function setTheme(t){
    root.dataset.theme=t;
    theme.setAttribute('aria-label',t==='dark'?'Switch to light theme':'Switch to dark theme');
  }
  setTheme(root.dataset.theme);
  theme.onclick=()=>{setTheme(root.dataset.theme==='dark'?'light':'dark');remember('theme',root.dataset.theme)};
  let linux=false,timer;
  function feedback(message){
    clearTimeout(timer);$('#feedback').textContent=message;
    timer=setTimeout(()=>$('#feedback').textContent='',2100);
  }
  for(const [i,sec] of sections.entries()){
    const a=document.createElement('a'),span=document.createElement('span');
    a.href='#'+sec.id;span.textContent=num(i);a.append(span,sec.querySelector('h2').textContent);$('#chapters').append(a);
    $('#jump').add(new Option(num(i)+'  '+brief[i],sec.id));
    const index=document.createElement('span');
    index.className='section-index';index.textContent=num(i)+'  /  '+sections.length;sec.prepend(index);
  }
  $('#jump').onchange=()=>{location.hash=$('#jump').value};
  const links=all('#chapters a');
  function highlight(){
    let index=sections.findLastIndex(s=>s.getBoundingClientRect().top<=parseFloat(getComputedStyle(root).scrollPaddingTop)+65);
    index=Math.max(index,0);
    if(scrollY+innerHeight>=root.scrollHeight-4)index=sections.length-1;
    links.forEach((el,i)=>i===index?el.setAttribute('aria-current','location'):el.removeAttribute('aria-current'));
    if(document.activeElement!==$('#jump'))$('#jump').value=sections[index].id;
  }
  const blocks=all('pre').map(pre=>{
    const win=pre.dataset.run?'.\\'+pre.textContent+'.cmd':pre.textContent;
    const nix=pre.dataset.run?'node Core/launch61.mjs '+pre.dataset.run:pre.dataset.linux||win;
    const wrap=document.createElement('div'),bar=document.createElement('div'),copy=document.createElement('button'),label=document.createElement('span');
    wrap.className='snippet';pre.replaceWith(wrap);wrap.append(bar,pre);bar.append(label,copy);
    copy.innerHTML='<svg viewBox="0 0 24 24" aria-hidden="true"><rect x="8" y="8" width="13" height="13" rx="2"/><path d="M16 4V3H3v13h1"/></svg>Copy';
    copy.onclick=async()=>{
      try {
        await navigator.clipboard.writeText(pre.textContent);
        feedback('Copied to clipboard');
      } catch {
        const range=document.createRange();range.selectNodeContents(pre);
        const sel=getSelection();sel.removeAllRanges();sel.addRange(range);
        feedback('Selected. Use Copy to save the text.');
      }
    };
    return {pre,win,nix,wrap,label,copy};
  });
  function setOS(useLinux) {
    linux=useLinux;
    $('#windows').setAttribute('aria-pressed',!linux);
    $('#linux').setAttribute('aria-pressed',linux);
    all('p[data-only]').forEach(e=>e.hidden=linux);
    for(const {pre,wrap,label,copy,win,nix} of blocks){
      wrap.hidden=linux&&pre.dataset.only==='windows';
      if(!pre.id)pre.textContent=linux?nix:win;
      label.textContent=pre.dataset.kind||(linux?'Linux · Terminal':'Windows · PowerShell');
      copy.setAttribute('aria-label','Copy '+label.textContent+' · '+pre.closest('section').querySelector('h2').textContent);
    }
    highlight();
  }
  function anchorChange(change) {
    const top=parseFloat(getComputedStyle(root).scrollPaddingTop);
    const section=sections.find(s=>s.getBoundingClientRect().bottom>top && s.getBoundingClientRect().top<=top+80);
    const old=section?.getBoundingClientRect().top;
    change();
    if(section)window.scrollBy({top:section.getBoundingClientRect().top-old,behavior:'instant'});
  }
  function engine(name){
    const step={op:'box',id:'RoadTest',position_mm:name==='unity'?[0,500,0]:[0,0,500],scale_percent:[200,100,100]};
    if(name!=='unreal')step.rgb='ff6000';
    const plan={engine:name,steps:[step,{op:'inspect',id:'RoadTest'}]};
    $('#firstPrompt').textContent='Use Origen MCP. Check origen_studio_capabilities, then submit this exact plan once to origen_scene_request. Keep the ticket private and wait for my local approval.\n'+JSON.stringify(plan);
    $('#arguments').textContent=JSON.stringify(plan,null,2);
    all('[data-engine]').forEach(b=>b.setAttribute('aria-pressed',b.dataset.engine===name));
    all('[data-for]').forEach(el=>el.hidden=el.dataset.for!==name);
  }
  const catalog={
    github_connect:'Request a reviewed installation from a public GitHub MCP link.',
    find_tools:'Search every connected MCP server and inspect matching tool schemas.',request_tool:'Queue one exact MCP call for local review.',
    project_open:'Request access to a project in this client process.',project_read:'Resume from reviewed notes and the first pending task.',
    project_save:'Propose replacement notes for review.',project_history:'Read recent revision metadata under your grant.',
    project_close:'Release your project access and pending draft.',
    ping:'Check the gateway connection.',version:'Read the gateway version.',status:'List known upstream connection states.',
    connection_health:'Verify desktop revision and pause state.',preview_sample:'Display the bundled offline image.',
    preview_request:'Propose a preview.',image_request:'Ask the operator for a local PNG.',preview_status:'Read a preview’s state.',
    preview_cancel:'Withdraw a pending preview.',preview_collect:'Collect a released PNG once.',
    studio_capabilities:'Check editor operations, units and limits.',scene_request:'Propose a structured edit for local review.',
    metahuman_request:'Request character checks or supported adjustments on disposable assets. See Core/EDITORS62.md.',
    studio_status:'Check a Studio job.',studio_cancel:'Withdraw a job when its state permits.',
    studio_collect:'Collect a reviewed result once.',editor_catalog:'List approved tool signatures.',editor_request:'Propose an exact call to a paired editor.'
  };
  for(const [key,value] of Object.entries(catalog)){
    const row=document.createElement('div'),code=document.createElement('code');
    code.textContent='origen_'+key;row.append(code,value);$('#tools').append(row);
  }
  const methods=all('[data-method]');
  function activate(method){
    for(const option of methods){
      const selected=option.dataset.method===method;
      option.setAttribute('aria-pressed',String(selected));
      option.setAttribute('aria-controls',option.dataset.method);
      $('#'+option.dataset.method).hidden=!selected;
    }
  }
  for(const b of methods)b.onclick=()=>{
    activate(b.dataset.method);
    history.replaceState(null,'','#'+b.dataset.method);
    highlight();
  };
  function openTopic(){
    const id=location.hash.slice(1);
    if(!id)return;
    const panel=methods.some(btn=>btn.dataset.method===id);
    if(panel)activate(id);
    const target=document.getElementById(panel?'chatgpt':id);
    target?.scrollIntoView({behavior:'instant'});
    highlight();
  }
  addEventListener('hashchange',openTopic);
  document.addEventListener('click',e=>{
    const anchor=e.target.closest('a[href^="#"]');
    if(anchor&&anchor.hash===location.hash){e.preventDefault();openTopic();}
  });
  $('#windows').onclick=()=>{anchorChange(()=>setOS(false));remember('os','windows')};
  $('#linux').onclick=()=>{anchorChange(()=>setOS(true));remember('os','linux')};
  all('[data-engine]').forEach(b=>b.onclick=()=>engine(b.dataset.engine));
  setOS(saved('os')==='linux');engine('blender');
  addEventListener('scroll',highlight,{passive:true});addEventListener('resize',highlight);
  openTopic();
  highlight();
})();
