(() => {
  let theme='dark';
  try {if(localStorage.getItem('origen-theme')==='light')theme='light'}catch{}
  document.documentElement.dataset.theme=theme;
})();
