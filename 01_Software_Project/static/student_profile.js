/* Existing facts only. Profile filters/CSV do not write attendance. */
(() => {
 const get=id=>document.getElementById(id),profile=get('studentProfile'),identifier=profile.dataset.profileId;
 const start=get('profileStart'),end=get('profileEnd'),status=get('profileStatus'),download=get('studentProfileExport'),apply=get('profileApply');
 const avatarInitials=name=>name.trim().split(/\s+/).slice(0,2).map(part=>Array.from(part)[0]||'').join('').toUpperCase();
 let busy=false,dirty=true;const text=(id,value)=>get(id).textContent=value;
 const stamp=row=>row?`${row.date} at ${row.time}`:'No recorded check-ins';
 function invalidated(){dirty=true;download.setAttribute('aria-disabled','true');text('profileFilterNote','Dates changed. Select Apply dates to update this view and export.');}
 function dateString(day){return `${day.getFullYear()}-${String(day.getMonth()+1).padStart(2,'0')}-${String(day.getDate()).padStart(2,'0')}`;}
 function render(data){
  const student=data.student,lifetime=data.lifetime;
  document.title=student.name+' · Student profile · Attend';text('profileName',student.name);text('profileFactName',student.name);
  text('profileRegistration',student.registered?'Current gallery':'Historical attendance name');text('profileFactRegistration',student.registered?'In current gallery':'Historical records only');
  text('profilePhotoCount',student.photo_count===null?'Photos on camera station':`${student.photo_count} registered photo${student.photo_count===1?'':'s'}`);text('profileFactPhotos',student.photo_count===null?'Available on camera station':student.photo_count);
  text('profileLatest','Latest recorded check-in · '+stamp(lifetime.last_checkin));text('profileDays',student.recorded_days);text('profileLifetimeDays',lifetime.recorded_days);
  text('profileFirst',lifetime.first_checkin?.date||'No records');text('profileLast',lifetime.last_checkin?.date||'No records');text('profileLastTime',lifetime.last_checkin?.time||'No recorded check-ins');
  text('profileCoverage',student.coverage_pct===null?'—':student.coverage_pct+'%');text('profileDenominator',`${student.recorded_days} / ${student.campus_recorded_dates} recorded campus dates`);
  text('profileCoverageNote',data.coverage_note);const avatar=get('profileAvatar');avatar.replaceChildren();
  if(data.photos.length){const image=document.createElement('img');image.src=data.photos[0].url;image.alt='';image.addEventListener('error',()=>avatar.textContent=avatarInitials(student.name),{once:true});avatar.append(image);}else avatar.textContent=avatarInitials(student.name);
  const monthly=get('profileMonthly');monthly.replaceChildren();
  if(!data.monthly.length){const note=document.createElement('p');note.className='field-help';note.textContent='No recorded attendance in the applied date range.';monthly.append(note);}
  const max=Math.max(1,...data.monthly.map(item=>item.recorded_days));data.monthly.forEach(item=>{const row=document.createElement('div');row.className='student-month-row';const label=document.createElement('span');label.textContent=item.month;const bar=document.createElement('span');bar.className='student-month-bar';bar.setAttribute('aria-hidden','true');const fill=document.createElement('span');fill.style.width=item.recorded_days/max*100+'%';bar.append(fill);const count=document.createElement('strong');count.textContent=item.recorded_days;row.append(label,bar,count);monthly.append(row);});
  const photos=get('profilePhotos');photos.replaceChildren();
  if(!data.photos.length){const note=document.createElement('p');note.className='field-help';note.textContent=data.photo_access==='station_only'?'Open the local camera station to view registration photos.':'No registered photo previews are available for this profile.';photos.append(note);}
  data.photos.forEach((photo,index)=>{const button=document.createElement('button');button.type='button';button.className='student-photo-button';button.setAttribute('aria-label',`Open registered photo ${index+1} for ${student.name}`);const image=document.createElement('img');image.src=photo.url;image.alt=`Registered photo ${index+1}`;image.loading='lazy';button.append(image);button.addEventListener('click',()=>{get('studentPhotoLarge').src=photo.url;get('studentPhotoDialog').showModal();});photos.append(button);});
  const body=get('profileHistory');body.replaceChildren();
  if(!data.history.length){const row=document.createElement('tr'),cell=document.createElement('td');cell.colSpan=3;cell.className='log-empty';cell.textContent='No attendance records for this student in the applied range.';row.append(cell);body.append(row);}
  data.history.forEach(record=>{const row=document.createElement('tr');for(const value of [record.date,record.time,'Check-in recorded']){const cell=document.createElement('td');cell.textContent=value;row.append(cell);}body.append(row);});
  text('profileHistoryCount',`${data.history_total} records`);text('profileHistoryNote',`Showing ${data.history.length} of ${data.history_total} matching check-ins. The student export includes them all.`);
  text('profileFilterNote',data.filters.start||data.filters.end?`Applied range: ${data.filters.start||'first record'} to ${data.filters.end||'latest record'}.`:'Showing all recorded history for this student.');
 }
 async function load(){
  if(busy)return;const form=get('profileFilters');if(!form.reportValidity())return;
  if(start.value&&end.value&&start.value>end.value){status.hidden=false;status.textContent='The end date must be on or after the start date.';download.setAttribute('aria-disabled','true');return;}
  const query=new URLSearchParams();if(start.value)query.set('start',start.value);if(end.value)query.set('end',end.value);
  busy=true;profile.setAttribute('aria-busy','true');apply.disabled=true;start.disabled=true;end.disabled=true;form.querySelectorAll('[data-profile-range]').forEach(button=>button.disabled=true);apply.textContent='Loading…';download.setAttribute('aria-disabled','true');
  try{const response=await fetch(`/api/students/${identifier}?${query}`,{cache:'no-store'});if(!response.ok||response.redirected)throw new Error('Profile unavailable');const data=await response.json();render(data);dirty=false;status.hidden=true;download.href=`/api/students/${identifier}/export?${query}`;download.setAttribute('aria-disabled','false');}
  catch(_){status.hidden=false;status.textContent='The profile could not refresh. Check your connection or sign in again. Previously shown details may be outdated.';}
  finally{busy=false;profile.setAttribute('aria-busy','false');apply.disabled=false;start.disabled=false;end.disabled=false;form.querySelectorAll('[data-profile-range]').forEach(button=>button.disabled=false);apply.textContent='Apply dates';}
 }
 get('profileFilters').addEventListener('submit',event=>{event.preventDefault();load();});
 [start,end].forEach(input=>input.addEventListener('input',()=>{invalidated();document.querySelectorAll('[data-profile-range]').forEach(button=>{button.classList.remove('pill--active');button.setAttribute('aria-pressed','false');});}));
 document.querySelectorAll('[data-profile-range]').forEach(button=>button.addEventListener('click',()=>{const last=new Date(),first=new Date(last);if(button.dataset.profileRange==='all'){start.value='';end.value='';}else{if(button.dataset.profileRange==='month')first.setDate(first.getDate()-29);start.value=dateString(first);end.value=dateString(last);}document.querySelectorAll('[data-profile-range]').forEach(item=>{const on=item===button;item.classList.toggle('pill--active',on);item.setAttribute('aria-pressed',String(on));});invalidated();load();}));
 download.addEventListener('click',event=>{if(dirty||download.getAttribute('aria-disabled')==='true'){event.preventDefault();status.hidden=false;status.textContent='Apply the selected dates before exporting this student’s history.';}});
 get('studentPhotoDialog').addEventListener('click',event=>{if(event.target===get('studentPhotoDialog'))get('studentPhotoDialog').close();});load();
})();
