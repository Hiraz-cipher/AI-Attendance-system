const MIN_CAPTURES = 5;
const nameInput = document.getElementById('studentName');
const captureBtn = document.getElementById('captureBtn');
const finishBtn = document.getElementById('finishBtn');
const countBadge = document.getElementById('captureCount');
const statusMsg = document.getElementById('statusMsg');
const thumbnails = document.getElementById('captureThumbnails');
const progress = document.getElementById('captureProgress');
const progressBar = document.getElementById('captureProgressBar');
const progressLabel = document.getElementById('progressLabel');
const cameraImage = document.getElementById('registerCamera');
const initialThumbnails = thumbnails.innerHTML;
let captureCount = 0, captureIdentity = '', busy = false;
const captureLabel = captureBtn.innerHTML, finishLabel = finishBtn.innerHTML;
function setStatus(text, kind) { statusMsg.textContent=text;statusMsg.className='status-msg'+(kind?` status-msg--${kind}`:''); }
function updateButtons() {
  const hasName=!!nameInput.value.trim();
  captureBtn.disabled=busy||!hasName;finishBtn.disabled=busy||!hasName||captureCount<MIN_CAPTURES;
  nameInput.disabled=busy;captureBtn.setAttribute('aria-busy',String(busy));
  countBadge.textContent=`${captureCount} / ${MIN_CAPTURES} captured`;
  const value=Math.min(captureCount,MIN_CAPTURES);progress.setAttribute('aria-valuenow',value);
  progressBar.style.width=`${value/MIN_CAPTURES*100}%`;progressLabel.textContent=`${Math.round(value/MIN_CAPTURES*100)}%`;
}
nameInput.addEventListener('input',()=>{
  if(nameInput.value.trim()!==captureIdentity){captureCount=0;thumbnails.innerHTML=initialThumbnails;}
  updateButtons();
});
function snapshot(){
  try{if(!cameraImage.naturalWidth)return null;const canvas=document.createElement('canvas');canvas.width=240;canvas.height=180;canvas.getContext('2d').drawImage(cameraImage,0,0,240,180);return canvas.toDataURL('image/jpeg',.7);}catch(_){return null;}
}
captureBtn.addEventListener('click',async()=>{
  const name=nameInput.value.trim();if(!name||busy)return;
  busy=true;updateButtons();captureBtn.textContent='Capturing…';setStatus('Hold still for a moment.');
  const preview=snapshot();
  try{
    const res=await fetch('/api/register/capture',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({name})});
    const data=await res.json();
    if(!res.ok||!data.ok)throw new Error(data.error||'Capture failed. Please try again.');
    captureIdentity=name;captureCount=data.count;
    thumbnails.querySelector('.capture-placeholder')?.remove();
    const figure=document.createElement('figure');
    if(preview){const image=document.createElement('img');image.src=preview;image.alt=`Local preview for capture ${captureCount}`;figure.append(image);}
    const caption=document.createElement('figcaption');caption.textContent=`Photo ${captureCount}${preview?'':' · saved'}`;figure.append(caption);thumbnails.append(figure);
    setStatus(captureCount>=MIN_CAPTURES?'You have enough photos. Save the student, or capture another angle.':`Photo ${captureCount} captured. Try a slightly different angle next.`,'success');
  }catch(e){setStatus(e.message==='Failed to fetch'?'Connection interrupted. Check the server and try again.':e.message,'error');}
  finally{busy=false;captureBtn.innerHTML=captureLabel;updateButtons();}
});
finishBtn.addEventListener('click',async()=>{
  const name=nameInput.value.trim();if(!name||busy||captureCount<MIN_CAPTURES)return;
  busy=true;updateButtons();finishBtn.textContent='Saving…';finishBtn.setAttribute('aria-busy','true');
  setStatus('Saving the student and refreshing recognition embeddings. This may take a moment.');
  try{
    const res=await fetch('/api/register/finish',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({name})});const data=await res.json();
    if(!res.ok||!data.ok)throw new Error(data.error||'Could not finish registration. Please try again.');
    setStatus(`${name} saved with ${data.photo_count} photos. You can now try Mark attendance.`,'success');
    window.attendToast?.(`${name} registered successfully.`);captureCount=0;captureIdentity='';nameInput.value='';thumbnails.innerHTML=initialThumbnails;
    if(typeof refreshStudentList==='function')refreshStudentList();
  }catch(e){setStatus(e.message==='Failed to fetch'?'Connection interrupted. Check the server and try again.':e.message,'error');}
  finally{busy=false;finishBtn.innerHTML=finishLabel;finishBtn.setAttribute('aria-busy','false');updateButtons();}
});
updateButtons();
