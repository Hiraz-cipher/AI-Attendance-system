/* One purposeful directory screen; no student names in the global sidebar. */
(() => {
 const cards=document.getElementById('studentCards'),search=document.getElementById('studentDirectorySearch');
 const status=document.getElementById('studentDirectoryStatus'),sort=document.getElementById('studentDirectorySort');
 const previous=document.getElementById('studentPrevious'),next=document.getElementById('studentNext');
 let students=[],scope='registered',page=0;const pageSize=12;
 const initials=name=>name.trim().split(/\s+/).slice(0,2).map(part=>Array.from(part)[0]||'').join('').toUpperCase();
 function empty(title,message){const box=document.createElement('section');box.className='student-empty';const img=document.createElement('img');img.src='/static/images/student-records.webp';img.alt='';img.width=160;img.height=105;const h=document.createElement('h2');h.textContent=title;const p=document.createElement('p');p.textContent=message;box.append(img,h,p);cards.append(box);}
 function render(){
  const query=search.value.trim().toLowerCase();let filtered=students.filter(person=>(scope==='all'||(scope==='registered'?person.registered:!person.registered))&&person.name.toLowerCase().includes(query));
  filtered.sort((a,b)=>sort.value==='days'?b.recorded_days-a.recorded_days||a.name.localeCompare(b.name):sort.value==='recent'?((b.last_checkin?.date||'')+(b.last_checkin?.time||'')).localeCompare((a.last_checkin?.date||'')+(a.last_checkin?.time||''))||a.name.localeCompare(b.name):a.name.localeCompare(b.name));
  page=Math.max(0,Math.min(page,Math.ceil(filtered.length/pageSize)-1));const visible=filtered.slice(page*pageSize,(page+1)*pageSize);cards.replaceChildren();
  if(!filtered.length)empty(query?'No matching students':'No profiles in this view',query?'Try another name or clear the search.':'Choose All profiles, or add a student to start their gallery.');
  visible.forEach((person,index)=>{
   const card=document.createElement('a');card.href='/students/'+person.id;card.className='student-card';card.style.setProperty('--card-delay',`${Math.min(index,5)*35}ms`);card.setAttribute('aria-label',`Open ${person.name}’s student profile`);
   const top=document.createElement('div');top.className='student-card-top';const avatar=document.createElement('span');avatar.className='student-avatar';avatar.textContent=initials(person.name);avatar.setAttribute('aria-hidden','true');const tag=document.createElement('span');tag.className='student-registration-tag';tag.textContent=person.registered?'Current gallery':'Historical record';top.append(avatar,tag);
   const identity=document.createElement('div'),heading=document.createElement('h2'),summary=document.createElement('p');heading.textContent=person.name;summary.className='student-card-summary';summary.textContent=person.last_checkin?`Latest check-in · ${person.last_checkin.date}`:'No recorded check-ins yet';identity.append(heading,summary);
   const stats=document.createElement('div');stats.className='student-card-stats';for(const [label,value] of [['Recorded days',person.recorded_days],['Gallery photos',person.photo_count===null?'On station':person.photo_count]]){const span=document.createElement('span');span.textContent=label;const strong=document.createElement('strong');strong.textContent=String(value);span.append(strong);stats.append(span);}
   const link=document.createElement('span');link.className='student-profile-link';link.textContent='View student profile';card.append(top,identity,stats,link);cards.append(card);
  });
  document.getElementById('studentDirectoryCount').textContent=`${filtered.length} profile${filtered.length===1?'':'s'} in this view`;
  document.getElementById('studentPageLabel').textContent=`Page ${page+1} of ${Math.max(1,Math.ceil(filtered.length/pageSize))}`;previous.disabled=page===0;next.disabled=(page+1)*pageSize>=filtered.length;
 }
 async function load(){
  cards.setAttribute('aria-busy','true');
  try{const response=await fetch('/api/students',{cache:'no-store'});if(!response.ok||response.redirected)throw new Error('Directory unavailable');const data=await response.json();students=data.students;document.getElementById('studentTotalCount').textContent=data.registered_count;document.getElementById('studentHistoryCount').textContent=data.historical_count;status.hidden=true;render();}
  catch(_){cards.replaceChildren();empty('Profiles could not load','Check your connection and sign in again, then refresh this page.');status.hidden=false;status.textContent='Student data is unavailable. Your existing records have not been changed.';}
  finally{cards.setAttribute('aria-busy','false');}
 }
 search.addEventListener('input',()=>{page=0;render();});sort.addEventListener('change',()=>{page=0;render();});
 document.querySelectorAll('[data-student-scope]').forEach(button=>button.addEventListener('click',()=>{scope=button.dataset.studentScope;page=0;document.querySelectorAll('[data-student-scope]').forEach(item=>{const on=item===button;item.classList.toggle('pill--active',on);item.setAttribute('aria-pressed',String(on));});render();}));
 previous.addEventListener('click',()=>{page--;render();cards.scrollIntoView({block:'start',behavior:matchMedia('(prefers-reduced-motion: reduce)').matches?'auto':'smooth'});});
 next.addEventListener('click',()=>{page++;render();cards.scrollIntoView({block:'start',behavior:matchMedia('(prefers-reduced-motion: reduce)').matches?'auto':'smooth'});});load();
})();
