(() => {
  const one=s=>document.querySelector(s);
  const theme=one('.theme'),root=document.documentElement;
  function label(){
    theme.setAttribute('aria-label',root.dataset.theme==='dark'?'Switch to light theme':'Switch to dark theme');
  }
  label();
  theme.onclick=()=>{
    root.dataset.theme=root.dataset.theme==='dark'?'light':'dark';
    try{localStorage.setItem('origen-theme',root.dataset.theme)}catch{}
    label();
  };
  let timer;
  for(const snippet of document.querySelectorAll('.snippet')){
    const button=document.createElement('button'),pre=snippet.querySelector('pre');
    button.textContent='Copy';
    button.setAttribute('aria-label','Copy '+snippet.querySelector('div').textContent);
    button.onclick=async()=>{
      const feedback=one('#feedback');
      clearTimeout(timer);
      try {
        await navigator.clipboard.writeText(pre.textContent);
        feedback.textContent='Copied to clipboard';
      } catch {
        const range=document.createRange();
        range.selectNodeContents(pre);
        const selection=window.getSelection();
        selection.removeAllRanges();selection.addRange(range);
        feedback.textContent='Select Copy on your device';
      }
      timer=setTimeout(()=>feedback.textContent='',2200);
    };
    snippet.querySelector('div').append(button);
  }
  const server=one('#server-name'),port=one('#server-port'),error=one('.issue'),output=one('#generated');
  function update(){
    const nameOK=/^[A-Za-z0-9][A-Za-z0-9_-]{0,47}$/.test(server.value)&&!['constructor','prototype'].includes(server.value);
    const portOK=/^[1-9]\d{0,4}$/.test(port.value)&&Number(port.value)<=65535;
    server.setAttribute('aria-invalid',String(!nameOK));
    port.setAttribute('aria-invalid',String(!portOK));
    error.textContent=['constructor','prototype'].includes(server.value)?'This name is reserved. Choose another server name.':!nameOK?'Start with a letter or digit. Use only letters, digits, hyphens and underscores.':
      !portOK?'Use a port from 1 to 65535 without leading zeros.':'';
    error.hidden=nameOK&&portOK;
    output.closest('.snippet').hidden=!error.hidden;
    output.textContent=error.hidden?'/mcp add '+server.value+' --url http://127.0.0.1:'+port.value+'/mcp':'';
  }
  one('.fields').hidden=false;
  server.oninput=port.oninput=update;
  update();
})();
