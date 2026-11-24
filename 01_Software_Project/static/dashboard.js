/* Management analytics. Read-only; all global metrics/exports share applied filters. */
(() => {
 const byId=id=>document.getElementById(id),form=byId('analysisFilters');
 const start=byId('analysisStart'),end=byId('analysisEnd'),group=byId('analysisGroup');
 const choices=byId('analysisStudentChoices'),status=byId('analysisStatus'),results=byId('analysisResults');
 const exportLink=byId('analysisExport'),apply=byId('applyAnalysis'),dirtyLabel=byId('filterDirty');
 let options=null,data=null,appliedParams=null,dirty=true,charts={},busy=false;
 const text=(id,value)=>{byId(id).textContent=value;};
 const number=value=>value===null||value===undefined?'—':Number(value).toLocaleString(undefined,{maximumFractionDigits:2});
 function localDate(day){return `${day.getFullYear()}-${String(day.getMonth()+1).padStart(2,'0')}-${String(day.getDate()).padStart(2,'0')}`;}
 function dayFromString(value){const [y,m,d]=value.split('-').map(Number);return new Date(y,m-1,d,12);}
 function setStatus(message,error=false){status.textContent=message;status.classList.toggle('is-error',error);}
 function lock(value){busy=value;form.querySelectorAll('input,select,button').forEach(el=>el.disabled=value);results.setAttribute('aria-busy',String(value));apply.textContent=value?'Analysing…':'Apply filters';}
 function invalidate(){dirty=true;dirtyLabel.hidden=false;exportLink.setAttribute('aria-disabled','true');}
 function selectedNames(){return [...choices.querySelectorAll('input:checked')].map(input=>input.value);}
 function updateSelection(){const count=selectedNames().length;text('studentSelectionLabel',count===options?.students.length?'All people':`${count} selected`);invalidate();}
 function choosePeriod(period){
  if(!options){setStatus('Filter choices are not loaded. Refresh the page to retry.',true);return;}
  const last=dayFromString(options.today),first=new Date(last);const days={today:0,week:6,month:29,quarter:89};
  if(period==='all')start.value=options.earliest_date||options.today;
  else{first.setDate(first.getDate()-days[period]);start.value=localDate(first);}
  end.value=period==='all'&&options.latest_date>options.today?options.latest_date:options.today;
  document.querySelectorAll('[data-period]').forEach(button=>{const on=button.dataset.period===period;button.classList.toggle('pill--active',on);button.setAttribute('aria-pressed',String(on));});invalidate();
 }
 function reset(){
  form.querySelectorAll('input[name=weekday]').forEach(input=>input.checked=true);
  choices.querySelectorAll('input').forEach(input=>input.checked=true);
  group.value='day';byId('analysisTimeFrom').value='00:00';byId('analysisTimeTo').value='23:59';byId('analysisThreshold').value='80';byId('comparePeriod').checked=true;
  byId('analysisStudentSearch').value='';choices.querySelectorAll('label').forEach(label=>label.hidden=false);
  byId('breakdownSearch').value='';byId('peopleSort').value='most';byId('peopleStatus').value='all';byId('trendMetric').value='checkins';byId('rankingLimit').value='10';
  updateSelection();choosePeriod('month');
 }
 function parameters(){
  if(!form.checkValidity()){form.querySelectorAll(':invalid').forEach(input=>{const details=input.closest('details');if(details)details.open=true;});form.reportValidity();return null;}
  if(start.value>end.value){setStatus('The end date must be on or after the start date.',true);end.focus();return null;}
  const names=selectedNames();if(options.students.length&&!names.length){setStatus('Select at least one person, or choose Select all.',true);byId('studentPicker').open=true;return null;}
  const weekdays=[...form.querySelectorAll('input[name=weekday]:checked')].map(input=>input.value);
  if(!weekdays.length){setStatus('Select at least one weekday.',true);return null;}
  const timeFrom=byId('analysisTimeFrom').value||'00:00',timeTo=byId('analysisTimeTo').value||'23:59';
  if(timeFrom>timeTo){setStatus('The end check-in time must be on or after the start time.',true);return null;}
  const params=new URLSearchParams({start:start.value,end:end.value,group:group.value,time_from:timeFrom,time_to:timeTo,threshold:byId('analysisThreshold').value||'80'});
  if(names.length!==options.students.length)names.forEach(name=>params.append('student',name));
  weekdays.forEach(day=>params.append('weekday',day));return params;
 }
 function displaySummary(){
  const s=data.summary;text('aCheckins',number(s.checkins));text('aActive',number(s.active_people));text('aSelected',`Of ${number(s.selected_people)} selected people`);
  text('aNoCheckin',number(s.no_checkin_people));text('aDays',number(s.recorded_dates));text('aAverage',number(s.mean_checkins_per_recorded_date));
  text('aCoverage',s.recorded_date_coverage_pct===null?'—':number(s.recorded_date_coverage_pct)+'%');
  const f=data.filters;text('analysisContext',`${f.start} → ${f.end} · ${f.students.length} people · ${f.weekdays.length} weekdays · ${f.time_from}–${f.time_to}`);
  text('analysisUpdated','Updated '+new Date(data.generated_at).toLocaleTimeString([], {hour:'2-digit',minute:'2-digit'}));
  const c=data.comparison,change=c.checkin_change_pct;
  text('comparisonHeadline',change===null?'No prior check-ins to calculate a percentage change':change===0?'Same number of check-ins as the previous period':`${number(Math.abs(change))}% ${change>0?'more':'fewer'} matching check-ins`);
  text('comparisonDates',`${c.start} to ${c.end} · immediately preceding equal-length window, same people, weekdays and time window`);
  text('previousCheckins',number(c.summary.checkins));text('currentCheckins',number(s.checkins));
  byId('comparisonStrip').hidden=!byId('comparePeriod').checked;
  text('coverageExplanation',data.denominator_note);
  const list=byId('analysisInsights');list.replaceChildren();data.insights.forEach(message=>{const li=document.createElement('li');li.textContent=message;list.append(li);});
  if(data.skipped_invalid_rows)setStatus(`${data.skipped_invalid_rows} invalid historical rows were excluded. Check source records before reporting.`,true);
 }
 function css(name){return getComputedStyle(document.documentElement).getPropertyValue(name).trim();}
 function chartOptions(horizontal=false){return {responsive:true,maintainAspectRatio:false,animation:matchMedia('(prefers-reduced-motion: reduce)').matches?false:{duration:300},indexAxis:horizontal?'y':'x',plugins:{legend:{display:false},tooltip:{callbacks:{label:context=>`${context.dataset.label}: ${number(context.raw)}`}}},scales:{x:{grid:{color:horizontal?css('--chart-grid'):'transparent'},ticks:{color:css('--chart-tick'),font:{size:10},maxRotation:45,autoSkip:true}},y:{beginAtZero:true,grid:{color:horizontal?'transparent':css('--chart-grid')},ticks:{color:css('--chart-tick'),font:{size:10},precision:0}}}};}
 function draw(name,type,labels,values,label,color,horizontal=false){
  if(typeof Chart==='undefined')return false;
  if(charts[name])charts[name].destroy();
  const options=chartOptions(horizontal);if(name==='trendChart')options.scales.y.ticks.precision=0;
  charts[name]=new Chart(byId(name),{type,data:{labels,datasets:[{label,data:values,borderColor:color,backgroundColor:type==='line'?color+'18':color,fill:type==='line',tension:.25,pointRadius:labels.length>60?0:3,borderWidth:type==='line'?2:0,borderRadius:5,maxBarThickness:30}]},options});return true;
 }
 function renderCharts(){
  if(!data)return;const metric=byId('trendMetric').value,metricLabel=metric==='checkins'?'Check-ins':'Unique people';
  const plotPeople=data.people.slice(0,byId('rankingLimit').value==='all'?data.people.length:Number(byId('rankingLimit').value));
  byId('peopleChartWrap').style.height=Math.max(260,plotPeople.length*27)+'px';
  const working=draw('trendChart','line',data.trend.map(row=>row.period),data.trend.map(row=>row[metric]),metricLabel,css('--blue'));
  draw('personChart','bar',plotPeople.map(row=>row.name),plotPeople.map(row=>row.recorded_days),'Recorded days',css('--muted-blue'),true);
  const weekdays=data.weekdays.filter(row=>row.selected);
  draw('weekdayChart','bar',weekdays.map(row=>row.day),weekdays.map(row=>row.average),'Check-ins / recorded date',css('--blue'));
  draw('hourChart','bar',data.hours.map(row=>row.hour),data.hours.map(row=>row.checkins),'Check-ins',css('--muted-blue'));
  text('trendDescription',`${metricLabel} grouped by ${data.filters.group}${data.filters.group==='week'?' (Monday start; edge weeks may be partial)':''}. Zero means no matching recorded check-ins, not an absence decision.`);
  if(!working)setStatus('Data loaded. Charts are unavailable in this browser; the tables and export contain the same figures.',true);
 }
 function cell(row,value,className){const td=document.createElement('td');td.textContent=value;if(className)td.className=className;row.append(td);return td;}
 function empty(body,columns,message){const row=document.createElement('tr'),td=cell(row,message);td.colSpan=columns;td.className='log-empty';body.append(row);}
 function renderPeople(){
  if(!data)return;const query=byId('breakdownSearch').value.trim().toLowerCase(),kind=byId('peopleStatus').value;
  let people=data.people.filter(row=>row.name.toLowerCase().includes(query));
  if(kind==='below')people=people.filter(row=>row.meets_threshold===false);if(kind==='meets')people=people.filter(row=>row.meets_threshold===true);if(kind==='none')people=people.filter(row=>row.recorded_days===0);
  const sort=byId('peopleSort').value;people.sort((a,b)=>sort==='name'?a.name.localeCompare(b.name):sort==='least'?a.recorded_days-b.recorded_days||a.name.localeCompare(b.name):sort==='coverage'?(b.recorded_date_coverage_pct??-1)-(a.recorded_date_coverage_pct??-1)||a.name.localeCompare(b.name):b.recorded_days-a.recorded_days||a.name.localeCompare(b.name));
  const body=byId('analysisPeople');body.replaceChildren();
  if(!people.length)empty(body,6,'No people match this table view. Change the search or threshold-status filter.');
  people.forEach(person=>{
   const row=document.createElement('tr');const nameCell=cell(row,'');const nameLink=document.createElement('a');nameLink.className='student-inline-link';nameLink.href='/students/lookup?name='+encodeURIComponent(person.name);nameLink.textContent=person.name;nameCell.append(nameLink);cell(row,person.registered?'Current gallery':'Historical name','source-note');cell(row,`${person.recorded_days} / ${data.summary.recorded_dates}`);
   const coverage=cell(row,person.recorded_date_coverage_pct===null?'No recorded dates':`${number(person.recorded_date_coverage_pct)}%`);coverage.className='coverage-cell';
   if(person.recorded_date_coverage_pct!==null){const meter=document.createElement('span');meter.className='coverage-meter';meter.setAttribute('aria-hidden','true');const fill=document.createElement('span');fill.style.width=Math.min(person.recorded_date_coverage_pct,100)+'%';meter.append(fill);coverage.prepend(meter);}
   const statusCell=cell(row,'');const chip=document.createElement('span');chip.className='status-chip'+(person.meets_threshold===null?' status-chip--neutral':person.meets_threshold===false?' status-chip--not-eligible':'');chip.textContent=person.meets_threshold===null?'Not evaluated':person.meets_threshold?`Meets ${data.filters.threshold}%`:`Below ${data.filters.threshold}%`;statusCell.append(chip);
   cell(row,person.last_checkin||'No matching check-in');body.append(row);
  });text('peopleCount',`${people.length} of ${data.people.length} selected people shown. Search/sort/status here affect only this table; export follows the main filters.`);
 }
 function renderRecords(){const body=byId('analysisRecords');body.replaceChildren();if(!data.records.length)empty(body,3,'No check-ins match the applied filters.');data.records.forEach(record=>{const row=document.createElement('tr');cell(row,record.name);cell(row,record.date);cell(row,record.time);body.append(row);});text('recordCount',`${number(data.records_total)} matching records`);text('recordsNote',`Showing the latest ${data.records.length} of ${data.records_total} matching records. Export includes every matching record.`);}
 async function analyse(){
  if(busy||!options)return;const params=parameters();if(!params)return;byId('studentPicker').open=false;lock(true);setStatus('Analysing your selected records…');exportLink.setAttribute('aria-disabled','true');
  try{
   const response=await fetch('/api/dashboard/analysis?'+params,{cache:'no-store'});const result=await response.json();if(!response.ok)throw new Error(result.error||'Dashboard data is unavailable.');
   data=result;appliedParams=params;dirty=false;dirtyLabel.hidden=true;results.classList.remove('is-stale');setStatus('All metrics, charts and record exports now use the applied filters.');displaySummary();renderCharts();renderPeople();renderRecords();exportLink.href='/api/dashboard/export?'+params;exportLink.setAttribute('aria-disabled','false');
  }catch(error){results.classList.add('is-stale');setStatus((error.message==='Failed to fetch'?'Connection interrupted. Check the server and try Apply filters again.':error.message)+(data?' Previously displayed results are outdated.':''),true);}
  finally{lock(false);}
 }
 async function initialize(){
  lock(true);
  try{
   const response=await fetch('/api/dashboard/options',{cache:'no-store'});const result=await response.json();if(!response.ok)throw new Error(result.error||'Could not load filter choices.');options=result;choices.replaceChildren();
   options.students.forEach(person=>{const label=document.createElement('label');label.className='student-choice';const input=document.createElement('input');input.type='checkbox';input.value=person.name;input.dataset.registered=String(person.registered);input.checked=true;const details=document.createElement('span');details.textContent=person.name;const note=document.createElement('small');note.textContent=person.registered?'Current gallery':'Historical attendance name';details.append(note);label.append(input,details);choices.append(label);input.addEventListener('change',updateSelection);});
   if(!options.students.length)choices.textContent='No gallery or attendance names yet.';reset();lock(false);await analyse();
  }catch(error){setStatus(error.message+'. Refresh the page to retry.',true);lock(false);results.setAttribute('aria-busy','false');}
 }
 form.addEventListener('submit',event=>{event.preventDefault();analyse();});
 byId('resetAnalysis').addEventListener('click',()=>{if(!options){initialize();return;}reset();analyse();});
 form.addEventListener('input',event=>{if(event.target.id!=='analysisStudentSearch'&&event.target.id!=='comparePeriod')invalidate();});
 form.addEventListener('change',event=>{if(event.target.id!=='analysisStudentSearch'&&event.target.id!=='comparePeriod')invalidate();});
 [start,end].forEach(input=>input.addEventListener('input',()=>document.querySelectorAll('[data-period]').forEach(button=>{button.classList.remove('pill--active');button.setAttribute('aria-pressed','false');})));
 document.querySelectorAll('[data-period]').forEach(button=>{button.setAttribute('aria-pressed',String(button.classList.contains('pill--active')));button.addEventListener('click',()=>choosePeriod(button.dataset.period));});
 byId('selectAllStudents').addEventListener('click',()=>{choices.querySelectorAll('input').forEach(input=>input.checked=true);updateSelection();});
 byId('galleryStudents').addEventListener('click',()=>{choices.querySelectorAll('input').forEach(input=>input.checked=input.dataset.registered==='true');updateSelection();});
 byId('clearStudents').addEventListener('click',()=>{choices.querySelectorAll('input').forEach(input=>input.checked=false);updateSelection();});
 byId('analysisStudentSearch').addEventListener('input',event=>{const query=event.target.value.trim().toLowerCase();choices.querySelectorAll('label').forEach(label=>label.hidden=!label.querySelector('input').value.toLowerCase().includes(query));});
 byId('comparePeriod').addEventListener('change',()=>{byId('comparisonStrip').hidden=!byId('comparePeriod').checked;});
 ['peopleSort','peopleStatus'].forEach(id=>byId(id).addEventListener('change',renderPeople));byId('breakdownSearch').addEventListener('input',renderPeople);
 ['rankingLimit','trendMetric'].forEach(id=>byId(id).addEventListener('change',renderCharts));
 exportLink.addEventListener('click',event=>{if(dirty||!appliedParams||exportLink.getAttribute('aria-disabled')==='true'){event.preventDefault();setStatus('Apply your filters before exporting.',true);}});
 document.addEventListener('click',event=>{if(!byId('studentPicker').contains(event.target))byId('studentPicker').open=false;});
 document.addEventListener('keydown',event=>{if(event.key==='Escape'&&byId('studentPicker').open){byId('studentPicker').open=false;byId('studentPicker').querySelector('summary').focus();}});
 window.refreshChartTheme=renderCharts;initialize();
})();
