const exportStart=document.getElementById('exportStart'),exportEnd=document.getElementById('exportEnd'),exportBtn=document.getElementById('exportBtn'),rangeStatus=document.getElementById('exportRangeStatus');
const baseExportUrl=exportBtn.getAttribute('href');
function updateExportLink(){
 const params=new URLSearchParams();if(exportStart.value)params.set('start',exportStart.value);if(exportEnd.value)params.set('end',exportEnd.value);
 const invalid=exportStart.value&&exportEnd.value&&exportStart.value>exportEnd.value;
 exportBtn.setAttribute('aria-disabled',String(!!invalid));
 rangeStatus.textContent=invalid?'The end date must be on or after the start date.':(!params.size?'All recorded dates will be included.':`Export range: ${exportStart.value||'earliest record'} to ${exportEnd.value||'latest record'}.`);
 rangeStatus.style.color=invalid?'var(--status-red-text)':'';
 exportBtn.href=params.size?`${baseExportUrl}?${params}`:baseExportUrl;
}
[exportStart,exportEnd].forEach(input=>input.addEventListener('change',()=>{document.querySelectorAll('[data-export-range]').forEach(b=>b.classList.remove('pill--active'));updateExportLink();}));
function localDate(d){return `${d.getFullYear()}-${String(d.getMonth()+1).padStart(2,'0')}-${String(d.getDate()).padStart(2,'0')}`;}
document.querySelectorAll('[data-export-range]').forEach(button=>button.addEventListener('click',()=>{
 document.querySelectorAll('[data-export-range]').forEach(b=>b.classList.toggle('pill--active',b===button));const today=new Date();
 if(button.dataset.exportRange==='all'){exportStart.value='';exportEnd.value='';}else{exportEnd.value=localDate(today);if(button.dataset.exportRange==='week')today.setDate(today.getDate()-6);exportStart.value=localDate(today);}updateExportLink();
}));
exportBtn.addEventListener('click',e=>{if(exportBtn.getAttribute('aria-disabled')==='true'){e.preventDefault();exportEnd.focus();}else window.attendToast?.('CSV download requested.');});
