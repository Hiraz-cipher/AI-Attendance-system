function getCurrentTheme(){return document.documentElement.dataset.theme==='dark'?'dark':'light';}
function updateSwitches(theme){document.querySelectorAll('.theme-switch').forEach(button=>{button.classList.toggle('is-on',theme==='dark');button.setAttribute('role','switch');button.setAttribute('aria-checked',String(theme==='dark'));});}
function applyTheme(theme){document.documentElement.dataset.theme=theme;try{localStorage.setItem('theme',theme);}catch(_){}updateSwitches(theme);window.refreshChartTheme?.();}
updateSwitches(getCurrentTheme());
document.querySelectorAll('.theme-switch').forEach(button=>{button.addEventListener('click',()=>applyTheme(getCurrentTheme()==='dark'?'light':'dark'));});
