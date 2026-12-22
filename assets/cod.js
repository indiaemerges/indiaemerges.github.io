/* Renders interactive charts of the day. Each <div class="cod-int" data-spec="{...}"> holds a JSON spec;
   the static image inside (.cod-fallback) stays visible if the data or scripts fail to load. */
(function(){
"use strict";
const MON=['Jan','Feb','Mar','Apr','May','Jun','Jul','Aug','Sep','Oct','Nov','Dec'];
const dLab=s=>{const [y,m,d]=s.split('-');return (+d)+' '+MON[+m-1]+' '+y;},mLab=s=>MON[+s.slice(5,7)-1]+' '+s.slice(0,4);
const COLS=['#6FD3EA','#F3E67C','#F590C6','#A99AF5','#8FE39A','#F7A873','#8E949A'];
function fmtFor(ms){return v=>{if(v==null||!isFinite(v))return 'n/a';const a=Math.abs(v);const s=ms.dec===0?IE.IN(Math.round(a)):a.toFixed(ms.dec==null?2:ms.dec);return (v<0?'−':'')+(ms.prefix||'')+s+(ms.suffix||'');};}
function tickFor(ms,max){return v=>{const a=Math.abs(v);const s=ms.dec===0?(max>=1e5?(a/1e5).toFixed(1)+'L':IE.IN(Math.round(a))):(max<5?a.toFixed(1):a.toFixed(0));return (v<0?'−':'')+(ms.prefix||'')+s;};}
async function build(box){
  const spec=JSON.parse(box.getAttribute('data-spec'));let rows;
  try{rows=await d3.csv(spec.data);}catch(e){return;}
  if(!rows||!rows.length)return;
  if(spec.type==='rank')return rank(box,spec,rows);
  if(spec.type==='line')return line(box,spec,rows);
  if(spec.type==='tline')return tline(box,spec,rows);
  if(spec.type==='dumbbell')return dumb(box,spec,rows);
  if(spec.type==='map')return map(box,spec,rows);
  if(spec.type==='dots')return dots(box,spec,rows);
  if(spec.type==='bars')return bars(box,spec,rows);
  if(spec.type==='hbar')return hbar(box,spec,rows);
  if(spec.type==='ribbons')return ribbons(box,spec,rows);
  if(spec.type==='heat')return heat(box,spec,rows);
  if(spec.type==='stack')return stack(box,spec,rows);
  const L=rows.map(r=>r[spec.x]),col=c=>rows.map(r=>r[c]===''||r[c]==null?null:+r[c]);
  const st={m:0,view:'total',a:0,b:L.length-1};
  const ui=box.querySelector('.cod-ui'),plot=box.querySelector('.cod-plot'),lg=box.querySelector('.cod-legend');
  function controls(){ui.textContent='';const h=IE.h;
    if(spec.measures.length>1)ui.appendChild(h('div',{class:'ctl'},[h('span',{class:'lab',text:'Units'}),IE.seg(spec.measures.map((ms,k)=>[k,ms.label]),st.m,v=>{st.m=v;if(!spec.measures[v].stack)st.view='total';controls();draw();})]));
    if(spec.measures[st.m].stack)ui.appendChild(h('div',{class:'ctl'},[h('span',{class:'lab',text:'Show'}),IE.seg([['total','Total'],['stack',spec.stack_name||'Breakdown']],st.view,v=>{st.view=v;controls();draw();})]));
    ui.appendChild(IE.rangeCtl(L.map(dLab),st.a,st.b,(a,b)=>{st.a=a;st.b=b;draw();},'Period'));}
  function draw(){
    const ms=spec.measures[st.m],F=fmtFor(ms),sl=a=>a.slice(st.a,st.b+1),labs=sl(L);
    const ticks=labs.map((d,i)=>i).filter(i=>i===0||labs[i].slice(0,7)!==labs[i-1].slice(0,7));
    const stack=st.view==='stack'&&ms.stack?ms.stack.map((s,k)=>({name:s[1],color:COLS[k],vals:sl(col(s[0]))})):null;
    const bars=stack?null:{vals:sl(col(ms.bar)),pos:{name:spec.pos||'Positive',color:'#6FD3EA'},neg:{name:spec.neg||'Negative',color:'#F590C6'}};
    const lines=ms.line?[{name:spec.line_name||'Average',color:'#FFFFFF',vals:sl(col(ms.line)),width:2.5}]:[];
    lg.textContent='';const items=(stack?stack.map(s=>({name:s.name,color:s.color})):[{name:bars.pos.name,color:bars.pos.color},{name:bars.neg.name,color:bars.neg.color}]);
    lg.innerHTML=items.map(i=>'<span>'+IE.sw(i.color)+IE.esc(i.name)+'</span>').join('')+lines.map(l=>'<span>'+IE.sw(l.color,1)+IE.esc(l.name)+'</span>').join('');
    const ex=spec.extra||[];
    const mx=Math.max(...sl(col(ms.bar)).map(v=>Math.abs(v||0)));
    IE.comboChart(plot,{labels:labs,bars,stack,lines,fmt:F,tickFmt:tickFor(ms,mx),unit:ms.unit||ms.label,ticks,tickLabel:i=>mLab(labs[i]),tipTitle:i=>dLab(labs[i]),totalName:spec.total_name||'Total',
      extra:i=>ex.map(e=>{const v=col(e[0])[st.a+i];return v==null?'':'<div class="r"><span>'+IE.esc(e[1])+'</span><b>'+v.toFixed(e[2]==null?2:e[2])+'</b></div>';}).join(''),label:spec.title||'Chart'});
  }
  controls();draw();box.classList.add('ready');
  let t;window.addEventListener('resize',()=>{clearTimeout(t);t=setTimeout(draw,180);});
}

/* Ranked bars: the biggest rises and falls of one measure across items, with an optional reference row in between.
   spec: {type:'rank', data, name, full?, value, kind, groups:[[label, column, value or '!value']], counts:[10,20],
          ref:{name,value}, short:{full name: short name}, up, down, extra:[[column,label,kind]], vname, unit} */
function rank(box,spec,rows){
  const ui=box.querySelector('.cod-ui'),plot=box.querySelector('.cod-plot'),lg=box.querySelector('.cod-legend'),h=IE.h;
  const groups=spec.groups||[['All',null,null]],counts=spec.counts||[10];
  const st={g:0,n:counts[0]},UP=spec.up||{name:'Prices up',color:'#F590C6'},DN=spec.down||{name:'Prices down',color:'#6FD3EA'};
  const items=rows.map(r=>({r,name:(spec.short||{})[r[spec.name]]||r[spec.name],full:r[spec.name],v:r[spec.value]===''?null:+r[spec.value]})).filter(d=>d.v!=null&&isFinite(d.v));
  function controls(){ui.textContent='';
    if(groups.length>1)ui.appendChild(h('div',{class:'ctl'},[h('span',{class:'lab',text:'Items'}),IE.seg(groups.map((g,k)=>[k,g[0]]),st.g,v=>{st.g=v;controls();draw();})]));
    if(counts.length>1)ui.appendChild(h('div',{class:'ctl'},[h('span',{class:'lab',text:'Show'}),IE.seg(counts.map(c=>[c,'Top '+c+' each way']),st.n,v=>{st.n=v;controls();draw();})]));}
  function draw(){
    const g=groups[st.g],pick=g[1]==null?items:items.filter(d=>g[2].charAt(0)==='!'?d.r[g[1]]!==g[2].slice(1):d.r[g[1]]===g[2]);
    const s=pick.slice().sort((a,b)=>b.v-a.v),n=Math.min(st.n,Math.floor(s.length/2)),top=s.slice(0,n),bot=s.slice(s.length-n);
    const ex=d=>(spec.extra||[]).map(e=>{const v=d.r[e[0]];return v===''||v==null?'':'<div class="r"><span>'+IE.esc(e[1])+'</span><b>'+(isNaN(+v)?IE.esc(v):IE.fmt(+v,e[2]||spec.kind))+'</b></div>';}).join('');
    const col=d=>Object.assign({},d,{color:d.v>0?UP.color:d.v<0?DN.color:'#8E949A',extra:ex(d)});
    const list=top.map(col);
    if(spec.ref)list.push({name:spec.ref.name,full:spec.ref.name,v:spec.ref.value,color:'#FFFFFF',hl:true});
    bot.forEach(d=>list.push(col(d)));
    lg.innerHTML=[UP,DN].map(i=>'<span>'+IE.sw(i.color)+IE.esc(i.name)+'</span>').join('')+(spec.ref?'<span>'+IE.sw('#FFFFFF')+IE.esc(spec.ref.name)+'</span>':'');
    IE.rankBars(plot,{items:list,keep:true,kind:spec.kind||'pct',vname:spec.vname||'Value',unit:spec.unit,label:spec.title||'Chart',rh:window.innerWidth<640?26:28});
  }
  controls();draw();box.classList.add('ready');
  let t,lw=window.innerWidth;window.addEventListener('resize',()=>{if(window.innerWidth===lw)return;lw=window.innerWidth;clearTimeout(t);t=setTimeout(draw,180);});
}
/* Dated points at irregular intervals, no controls. The CSV is long: one row per point.
   spec {type:'tline', data, key (series column), date (YYYY-MM-DD column), value, tier (column; 'official' draws a filled dot, anything else a ring),
         src (column shown in the tooltip), series:[[key,name,colour,short]], gapDays (longer gaps are drawn dotted, default 365),
         ytitle, unit, offName, annName, gapName (legend entries)} */
function tline(box,spec,rows){
  const plot=box.querySelector('.cod-plot'),lg=box.querySelector('.cod-legend'),gap=(spec.gapDays||365)*864e5;
  const pd=s=>{const [y,m,d]=s.split('-');return new Date(+y,+m-1,+d);};
  const S=spec.series.map(s=>({name:s[1],color:s[2],short:s[3]||s[1],pts:rows.filter(r=>r[spec.key]===s[0]&&r[spec.value]!==''&&r[spec.value]!=null)
    .map(r=>({d:pd(r[spec.date]),v:+r[spec.value],off:r[spec.tier]==='official',src:spec.src?r[spec.src]:''})).sort((a,b)=>a.d-b.d)})).filter(s=>s.pts.length);
  const ring='<i class="sw" style="background:none;border:2px solid #ddd;border-radius:50%"></i>',dot='<i class="sw" style="background:#ddd;border-radius:50%"></i>';
  lg.innerHTML=S.map(s=>'<span>'+IE.sw(s.color,1)+IE.esc(s.name)+' <b>'+IE.IN(s.pts[s.pts.length-1].v)+'</b></span>').join('')
    +'<span>'+dot+IE.esc(spec.offName||'Official figure')+'</span><span>'+ring+IE.esc(spec.annName||'Announcement')+'</span>'
    +(spec.gapName?'<span><i class="sw ln" style="background:repeating-linear-gradient(90deg,#ddd 0 3px,transparent 3px 7px)"></i>'+IE.esc(spec.gapName)+'</span>':'');
  function draw(){
    const A=IE.AXS(plot),W=plot.clientWidth||600,wide=W>640,Ht=wide?460:360;plot.textContent='';
    const all=S.flatMap(s=>s.pts),y=d3.scaleLinear().domain([0,d3.max(all,p=>p.v)]).nice(5),ticks=y.ticks(5);
    const fsE=(wide?15:13)*A,labs=S.map(s=>s.short+' '+IE.IN(s.pts[s.pts.length-1].v));
    const m={t:14,b:34*A,r:wide?d3.max(labs,l=>l.length)*fsE*.56+22:14,l:d3.max(ticks,t=>IE.IN(t).length)*9.6*A+14+(spec.ytitle?24*A:0)};
    y.range([Ht-m.b,m.t]);
    const d0=d3.min(all,p=>p.d),d1=d3.max(all,p=>p.d),x=d3.scaleTime().domain([new Date(d0.getFullYear(),0,1),d1]).range([m.l+10,W-m.r-10]);
    const svg=d3.select(plot).append('svg').attr('width',W).attr('height',Ht).attr('role','img').attr('aria-label',spec.title||'Line chart');IE.watermark(svg,{},false);
    const gg=svg.append('g').attr('class','gridl');ticks.forEach(t=>gg.append('line').attr('x1',m.l).attr('x2',W-m.r).attr('y1',y(t)).attr('y2',y(t)));
    const ya=svg.append('g').attr('class','axis');ticks.forEach(t=>ya.append('text').attr('x',m.l-8).attr('y',y(t)+5*A).attr('text-anchor','end').text(IE.IN(t)));
    if(spec.ytitle)svg.append('text').attr('class','axis-title').attr('transform','translate('+(14*A)+','+((m.t+Ht-m.b)/2)+') rotate(-90)').attr('text-anchor','middle').attr('font-size',15*A).style('fill','#bbb').text(spec.ytitle);
    const xa=svg.append('g').attr('class','axis');
    for(let yr=d0.getFullYear();yr<=d1.getFullYear();yr++){const a=new Date(yr,0,1),xm=x(new Date(yr,6,1));
      xa.append('line').attr('x1',x(a)).attr('x2',x(a)).attr('y1',Ht-m.b).attr('y2',Ht-m.b+6).attr('stroke','#666');
      xa.append('text').attr('x',xm).attr('y',Ht-m.b+22*A).attr('text-anchor','middle').text(wide?yr:"'"+String(yr).slice(2));}
    svg.append('line').attr('x1',m.l).attr('x2',W-m.r).attr('y1',y(0)).attr('y2',y(0)).attr('stroke','#888');
    const r=wide?6:5;
    S.forEach(s=>{for(let i=1;i<s.pts.length;i++){const a=s.pts[i-1],b=s.pts[i],far=b.d-a.d>gap;
        svg.append('line').attr('x1',x(a.d)).attr('y1',y(a.v)).attr('x2',x(b.d)).attr('y2',y(b.v)).attr('stroke',s.color).attr('stroke-width',far?2.5:3).attr('stroke-linecap','round').attr('stroke-dasharray',far?'2 7':null);}
      s.pts.forEach(p=>svg.append('circle').attr('cx',x(p.d)).attr('cy',y(p.v)).attr('r',r).attr('stroke',s.color).attr('stroke-width',2.5).style('fill',p.off?s.color:'var(--bg,#000)'));});
    if(wide){const L=S.map((s,k)=>{const e=s.pts[s.pts.length-1];return {k,x:x(e.d),y:y(e.v)};}).sort((a,b)=>a.y-b.y);
      for(let i=1;i<L.length;i++)if(L[i].y-L[i-1].y<fsE*1.2)L[i].y=L[i-1].y+fsE*1.2;
      L.forEach(l=>svg.append('text').attr('x',l.x+r+8).attr('y',l.y).attr('dy','.35em').attr('font-size',fsE).attr('font-weight',600).style('fill','#fff').text(labs[l.k]));}
    const D=d=>d.getDate()+' '+MON[d.getMonth()]+' '+d.getFullYear();
    S.forEach(s=>s.pts.forEach(p=>{const show=ev=>IE.tip.show('<div class="t">'+IE.esc(D(p.d))+'</div><div class="r"><span>'+IE.sw(s.color,1)+IE.esc(s.name)+'</span><b>'+IE.IN(p.v)+'</b></div>'
        +'<div class="m">'+(p.off?'Official: ':'Announcement: ')+IE.esc(p.src)+'</div>'+(spec.unit?'<div class="m">'+IE.esc(spec.unit)+'</div>':''),ev);
      svg.append('circle').attr('cx',x(p.d)).attr('cy',y(p.v)).attr('r',14).attr('fill','transparent').style('cursor','pointer')
        .on('mouseenter',show).on('touchstart',show,{passive:true}).on('mouseleave',()=>IE.tip.hide());}));
  }
  draw();box.classList.add('ready');
  let t,lw=window.innerWidth;window.addEventListener('resize',()=>{if(window.innerWidth===lw)return;lw=window.innerWidth;clearTimeout(t);t=setTimeout(draw,180);});
}
/* Plain line chart over months, no controls.
   spec {type:'line', data, x, series:[[column,name,color,endValue,short,step]], kind, unit, hlines, daily, steps}; daily takes dates in x; step draws a step line (a policy rate); the legend shows each line's latest value */
function line(box,spec,rows){
  const plot=box.querySelector('.cod-plot'),lg=box.querySelector('.cod-legend'),M=rows.map(r=>r[spec.x]),n=M.length-1,K=spec.kind||'pct';
  const S=spec.series.map((s,k)=>{const pts=rows.map((r,i)=>[i,r[s[0]]===''||r[s[0]]==null?null:+r[s[0]]]),last=pts.filter(p=>p[1]!=null).pop();
    return {name:s[1],color:s[2],endValue:!!s[3],bold:k===0,step:!!s[5],pts,last:last?last[1]:null,short:(s[4]||s[1])+(last?' '+IE.fmt(last[1],K):'')};});
  lg.innerHTML=S.map(s=>'<span>'+IE.sw(s.color,1)+IE.esc(s.name)+(s.last!=null?' <b>'+IE.fmt(s.last,K)+'</b>':'')+'</span>').join('')+((spec.hlines||[]).length&&spec.hlines_name?'<span><i class="sw ln" style="background:repeating-linear-gradient(90deg,#9a9a9a 0 5px,transparent 5px 9px)"></i>'+IE.esc(spec.hlines_name)+'</span>':'');
  const mN=i=>+M[i].slice(0,4)*12+(+M[i].slice(5,7)-1);
  /* optional label columns (spec.tick, spec.tip) replace month names, e.g. for quarters */
  const TK=spec.tick?rows.map(r=>r[spec.tick]):null,TP=spec.tip?rows.map(r=>r[spec.tip]):null;
  /* spec.daily: x holds dates (YYYY-MM-DD); ticks fall on the first row of each month, tooltips show the date */
  if(spec.daily){const mi=M.map(d=>+d.slice(0,4)*12+(+d.slice(5,7)-1)),first=mi.map((v,i)=>i===0||v!==mi[i-1]),dl=d=>+d.slice(8,10)+' '+MON[+d.slice(5,7)-1]+' '+d.slice(0,4);
    const drawD=()=>IE.lineChart(plot,{labels:M.map(d=>MON[+d.slice(5,7)-1]+' '+d.slice(0,4)),series:S,kind:K,unit:spec.unit,hlines:spec.hlines,zero:spec.zero,endLabels:spec.endLabels!==false,label:spec.title||'Chart',
      align:i=>first[i]?mi[i]:NaN,minStep:1,steps:spec.steps,tickLabel:i=>MON[+M[i].slice(5,7)-1]+(M[i].slice(5,7)==='01'||i===0?' '+M[i].slice(0,4):''),tipTitle:i=>TP?TP[i]:dl(M[i]),height:window.innerWidth<640?340:440});
    drawD();box.classList.add('ready');let t,lw=window.innerWidth;window.addEventListener('resize',()=>{if(window.innerWidth===lw)return;lw=window.innerWidth;clearTimeout(t);t=setTimeout(drawD,180);});return;}
  function draw(){IE.lineChart(plot,{labels:TK||M.map(m=>n>30?m.slice(0,4):MON[+m.slice(5,7)-1]),series:S,kind:K,unit:spec.unit,hlines:spec.hlines,zero:spec.zero,endLabels:spec.endLabels!==false,label:spec.title||'Chart',
    align:TK?(i=>i):mN,minStep:TK?1:n>30?12:1,tickLabel:i=>TK?TK[i]:n>30?M[i].slice(0,4):MON[+M[i].slice(5,7)-1],tipTitle:i=>TP?TP[i]:MON[+M[i].slice(5,7)-1]+' '+M[i].slice(0,4),height:window.innerWidth<640?340:440});}
  draw();box.classList.add('ready');
  let t,lw=window.innerWidth;window.addEventListener('resize',()=>{if(window.innerWidth===lw)return;lw=window.innerWidth;clearTimeout(t);t=setTimeout(draw,180);});
}
/* Dumbbell, no controls: spec {type:'dumbbell', data, name, sub, a:[column,name,color], b:[column,name,color], gap, gapName, note, unit, max} */
function dumb(box,spec,rows){
  const plot=box.querySelector('.cod-plot'),lg=box.querySelector('.cod-legend'),num=v=>v===''||v==null?null:+v;
  const fmt=v=>v==null?'n/a':(spec.dec!=null?v.toFixed(spec.dec):Number.isInteger(v)?v:v.toFixed(1))+'%';
  const R=rows.map(r=>({name:r[spec.name],sub:spec.sub?r[spec.sub]:'',a:num(r[spec.a[0]]),b:num(r[spec.b[0]]),gap:spec.gap?num(r[spec.gap]):null,noGap:!!spec.gap&&(r[spec.gap]===''||r[spec.gap]==null),extra:spec.note&&r[spec.note]?'<div class="m">'+IE.esc(r[spec.note])+'</div>':''}));
  const A={name:spec.a[1],color:spec.a[2]},B={name:spec.b[1],color:spec.b[2]};
  lg.innerHTML='<span><i class="sw" style="background:none;border:3px solid '+A.color+';border-radius:50%"></i>'+IE.esc(A.name)+'</span><span><i class="sw" style="background:'+B.color+';border-radius:50%"></i>'+IE.esc(B.name)+'</span>';
  function draw(){IE.dumbbell(plot,{rows:R,A,B,fmt,gapName:spec.gapName,unit:spec.unit,max:spec.max,label:spec.title||'Chart'});}
  draw();box.classList.add('ready');
  let t,lw=window.innerWidth;window.addEventListener('resize',()=>{if(window.innerWidth===lw)return;lw=window.innerWidth;clearTimeout(t);t=setTimeout(draw,180);});
}
/* Grouped bars: spec {type:'bars', data, x (bar label column), tip (tooltip title column), group (second axis line column, e.g. financial year), ytitle, xtitle, xtitle_short (axis titles; short one for phones),
   series:[[column,name,color]], kind, unit} */
function bars(box,spec,rows){
  if(spec.panels)return barPanels(box,spec,rows);
  const plot=box.querySelector('.cod-plot'),lg=box.querySelector('.cod-legend'),num=v=>v===''||v==null?null:+v;
  const S=spec.series.map(s=>({name:s[1],color:s[2],pts:rows.map((r,i)=>[i,num(r[s[0]])])}));
  const LN=(spec.lines||[]).map(s=>({name:s[1],color:s[2],width:s[3]||null,pts:rows.map((r,i)=>[i,num(r[s[0]])])}));
  lg.innerHTML=S.map(s=>'<span>'+IE.sw(s.color)+IE.esc(s.name)+'</span>').join('')+LN.map(s=>'<span>'+IE.sw(s.color,1)+IE.esc(s.name)+'</span>').join('');
  const L=rows.map(r=>r[spec.x]),TP=spec.tip?rows.map(r=>r[spec.tip]):L,G=spec.group?rows.map(r=>r[spec.group]):null;
  function draw(){IE.barChart(plot,{labels:L,series:S,lines:LN,overlay:spec.overlay,kind:spec.kind||'pct',unit:spec.unit,groups:G,steps:spec.steps,lastTick:spec.last_tick,valueLabels:spec.values,yTitle:spec.ytitle,xTitle:window.innerWidth<640&&spec.xtitle_short?spec.xtitle_short:spec.xtitle,tipTitle:i=>TP[i],label:spec.title||'Chart',height:window.innerWidth<640?360:460});}
  draw();box.classList.add('ready');
  let t,lw=window.innerWidth;window.addEventListener('resize',()=>{if(window.innerWidth===lw)return;lw=window.innerWidth;clearTimeout(t);t=setTimeout(draw,180);});
}
/* Bars in stacked panels that share the x-axis, one y-scale each: spec.panels [{series, kind, ytitle, title, values, unit}] */
function barPanels(box,spec,rows){
  const plot=box.querySelector('.cod-plot'),lg=box.querySelector('.cod-legend'),num=v=>v===''||v==null?null:+v;
  const L=rows.map(r=>r[spec.x]),TP=spec.tip?rows.map(r=>r[spec.tip]):L;
  const P=spec.panels.map(p=>({p,S:p.series.map(s=>({name:s[1],color:s[2],pts:rows.map((r,i)=>[i,num(r[s[0]])])}))}));
  lg.innerHTML=P.flatMap(q=>q.S).map(s=>'<span>'+IE.sw(s.color)+IE.esc(s.name)+'</span>').join('');
  plot.textContent='';const els=P.map(q=>{const w=IE.h('div',{class:'cod-panel'});w.appendChild(IE.h('div',{class:'cod-ptitle',text:q.p.title}));const e=IE.h('div');w.appendChild(e);plot.appendChild(w);return e;});
  function draw(){const ph=window.innerWidth<640,last=P.length-1;
    P.forEach((q,k)=>IE.barChart(els[k],{labels:L,series:q.S,fullRange:!ph,kind:q.p.kind||'pct',unit:q.p.unit,steps:spec.steps,lastTick:spec.last_tick,valueLabels:q.p.values,yTitle:q.p.ytitle,
      xTitle:k===last?(ph&&spec.xtitle_short?spec.xtitle_short:spec.xtitle):null,tipTitle:i=>TP[i],label:q.p.title,height:(ph?250:330)+(k===last?40:0)}));}
  draw();box.classList.add('ready');
  let t,lw=window.innerWidth;window.addEventListener('resize',()=>{if(window.innerWidth===lw)return;lw=window.innerWidth;clearTimeout(t);t=setTimeout(draw,180);});
}
/* Horizontal bars in the order given: spec {type:'hbar', data, name, value, kind, colors:{name:color}, extra:[[column,label,kind]], vname, unit, ref:{name,value}} */
function hbar(box,spec,rows){
  const plot=box.querySelector('.cod-plot'),lg=box.querySelector('.cod-legend');lg.textContent='';
  if(spec.legend)lg.innerHTML=spec.legend.map(k=>'<span>'+IE.sw((spec.colors||{})[k],1)+IE.esc(k)+'</span>').join('');
  const items=rows.map(r=>({name:r[spec.name].trim(),full:r[spec.name].trim()+(spec.colorby?' ('+r[spec.colorby]+')':''),v:r[spec.value]===''?null:+r[spec.value],color:(spec.colors||{})[r[spec.colorby||spec.name]]||'#6FD3EA',
    extra:(spec.extra||[]).map(e=>r[e[0]]===''||r[e[0]]==null?'':'<div class="r"><span>'+IE.esc(e[1])+'</span><b>'+IE.fmt(+r[e[0]],e[2])+'</b></div>').join('')}));
  if(spec.segments)items.forEach((it,i)=>{const r=rows[i],sg=spec.segments.filter(q=>r[q[0]]!==''&&r[q[0]]!=null);if(!sg.length)return;
    const C=t=>t&&t[0]==='@'?r[t.slice(1)]:t;it.segs=sg.map(q=>({v:+r[q[0]],color:q[2],label:C(q[3])||''}));it.extra=(it.extra||'')+sg.map(q=>'<div class="r"><span>'+IE.esc(C(q[1]))+'</span><b>'+IE.fmt(+r[q[0]],spec.kind)+'</b></div>').join('');});
  if(spec.endcol)items.forEach((it,i)=>{const v=rows[i][spec.endcol];it.lab=v===''||v==null?'':IE.fmt(+v,spec.endkind||spec.kind);});
  if(spec.segments)lg.innerHTML+=spec.segments.map(q=>'<span>'+IE.sw(q[2])+IE.esc(q[4]||q[1])+'</span>').join('');
  if(spec.ref)items.push({name:spec.ref.name,full:spec.ref.name,v:spec.ref.value,color:'#FFFFFF',hl:true});
  function draw(){const W=plot.clientWidth||600;
    if(W>=560)return IE.rankBars(plot,{items,keep:true,kind:spec.kind||'pct',vname:spec.vname||'Value',unit:spec.unit,label:spec.title||'Chart',noval:spec.noval,rh:44,fs:19,lw:Math.min(spec.lw||300,W*.4)});
    /* phones: each name sits on its own line above its bar, so the bars get the full width */
    const K=spec.kind||'pct',F=v=>IE.fmt(v,K),L=d=>d.lab!=null?d.lab:F(d.v),it=items.filter(d=>d.v!=null);IE.csvOf(plot,['Name',(spec.vname||'Value')+(spec.unit?' ('+spec.unit+')':'')],it.map(d=>[d.full,d.v]));
    plot.textContent='';const rh=58,Ht=it.length*rh+6,TOP=!!(spec.segments&&spec.endcol),vw=spec.noval||TOP?4:d3.max(it,d=>L(d).length)*9.6+8,lo=Math.min(0,d3.min(it,d=>d.v)),hi=Math.max(0,d3.max(it,d=>d.v));
    const x=d3.scaleLinear().domain([lo,hi]).range([lo<0?vw:4,W-(hi>0?vw:4)]);
    const svg=d3.select(plot).append('svg').attr('width',W).attr('height',Ht).attr('role','img').attr('aria-label',spec.title||'Chart');IE.watermark(svg,{},false);
    if(!spec.segments)svg.append('line').attr('x1',x(0)).attr('x2',x(0)).attr('y1',22).attr('y2',Ht).attr('stroke','#666');
    it.forEach((d,i)=>{const y0=i*rh,g=svg.append('g');g.append('rect').attr('x',0).attr('y',y0).attr('width',W).attr('height',rh).attr('fill','transparent');
      g.append('text').attr('x',0).attr('y',y0+18).attr('font-size',16).attr('font-weight',600).text(d.name);
      const x0=Math.min(x(0),x(d.v)),bw=Math.max(2,Math.abs(x(d.v)-x(0)));
      if(d.segs){let c0=0;d.segs.forEach((sg,k)=>{const xa=x(c0),xb=x(c0+sg.v);c0+=sg.v;g.append('rect').attr('x',xa+(k?1:0)).attr('y',y0+26).attr('width',Math.max(1,xb-xa-(k?1:0))).attr('height',22).attr('rx',3).attr('fill',sg.color);
        const lb=[sg.label,sg.label.replace(/ \d+%$/,''),sg.label.replace(/ · .*$/,'')].find(t=>t&&xb-xa>t.length*7.5+10);if(lb)g.append('text').attr('x',xa+5).attr('y',y0+42).attr('font-size',13).attr('font-weight',600).style('fill','#111').text(lb);});}
      else g.append('rect').attr('x',x0).attr('y',y0+26).attr('width',bw).attr('height',22).attr('rx',3).attr('fill',d.color);
      if(TOP)g.append('text').attr('x',W-4).attr('y',y0+18).attr('text-anchor','end').attr('font-size',16).attr('font-weight',600).text(L(d));
      else if(!spec.noval)g.append('text').attr('x',d.v<0?x(d.v)-6:x(d.v)+6).attr('y',y0+43).attr('text-anchor',d.v<0?'end':'start').attr('font-size',16).attr('font-weight',600).text(L(d));
      g.on('mousemove',ev=>IE.tip.show('<div class="t">'+IE.esc(d.full)+'</div>'+(spec.noval?'':'<div class="r"><span>'+IE.esc(spec.vname||'Value')+'</span><b>'+L(d)+'</b></div>')+(d.extra||'')+(spec.unit?'<div class="m">'+IE.esc(spec.unit)+'</div>':''),ev)).on('mouseleave',IE.tip.hide);});}
  draw();box.classList.add('ready');
  let t,lw=window.innerWidth;window.addEventListener('resize',()=>{if(window.innerWidth===lw)return;lw=window.innerWidth;clearTimeout(t);t=setTimeout(draw,180);});
}
/* Ribbons: every category's share of a total as a ribbon through time, stacked to 100% and coloured by sector.
   Hover, tap or use the arrow keys to trace one ribbon; its first and latest share show above the chart.
   spec: {type:'ribbons', data (one row per category, one column per period, shares in %), name, group,
          groups:[[sector, colour, 'label|on lines']] from top to bottom, ticks:[period or [period, label]],
          split:{at:first period of the second source, a:label, b:label}, ytitle, hint} */
function ribbons(box,spec,rows){
  const plot=box.querySelector('.cod-plot'),lg=box.querySelector('.cod-legend'),esc=IE.esc;
  const Y=rows.columns.filter(c=>/^\d{4}/.test(c)),N=Y.length,mean=c=>d3.mean(c.s,v=>v||0);
  const all=rows.map(r=>({n:r[spec.name],g:r[spec.group],s:Y.map(y=>r[y]===''?null:+r[y])})),C=[];
  spec.groups.forEach(g=>all.filter(c=>c.g===g[0]).sort((a,b)=>mean(b)-mean(a)).forEach((c,k)=>{c.col=d3.interpolateRgb(g[1],'#000')([0,.24,.1,.34][k%4]);C.push(c);}));
  for(let j=0;j<N;j++){let t=0;C.forEach(c=>{(c.b=c.b||[])[j]=[t,t+=c.s[j]||0];});}
  const F=v=>v==null?'no data':v===0?'0%':v<.01?'<0.01%':v<.1?v.toFixed(2)+'%':v.toFixed(1)+'%';
  let sel=null,geo,paths,names,rule;
  lg.style.minHeight=window.innerWidth<640?'4.8em':'2.9em';lg.style.alignContent='center';lg.style.alignItems='center';lg.setAttribute('aria-live','polite');
  function show(c){paths.attr('opacity',d=>!c||d===c?1:.2).attr('stroke',d=>c&&d===c?'#fff':'#000').attr('stroke-width',d=>c&&d===c?1.6:d.w);if(c)paths.filter(d=>d===c).raise();names.selectAll('text').attr('opacity',d=>!c||d===c?1:.15);
    lg.innerHTML=c?'<span>'+IE.sw(c.col)+'<b>'+esc(c.n)+'</b></span><span>'+esc(F(c.s[0]))+' in '+Y[0]+' → '+F(c.s[N-1])+' in '+Y[N-1]+'</span>':'<span>'+esc(spec.hint||'Hover over or tap a ribbon to trace it')+'</span>';}
  function draw(){
    plot.textContent='';const S=IE.AXS(plot),W=plot.clientWidth||600,ph=W<640,H=ph?600:720,ax=14*S,fs=ph?14.5:20,m={t:ph?24:28,r:ph?122:190,b:ph?56:ax+18,l:ph?56:100},end=H-m.b;
    const x=d3.scaleLinear([0,N-1],[m.l,W-m.r]),y=d3.scaleLinear([0,100],[m.t,end]);geo={x,y,W,m,end};
    const svg=d3.select(plot).append('svg').attr('width',W).attr('height',H).attr('role','img').attr('tabindex',0).attr('aria-label',(spec.title||'Chart')+'. Use the up and down arrow keys to trace a category.').style('touch-action','pan-y').style('cursor','pointer').on('pointerdown',function(){this.style.outline='none';}).on('blur',function(){this.style.outline='';});
    const area=d3.area().x((d,j)=>x(j)).y0(d=>y(d[0])).y1(d=>y(d[1])).curve(d3.curveMonotoneX);
    C.forEach(c=>c.w=mean(c)>.6?.9:.25);
    paths=svg.append('g').selectAll('path').data(C).join('path').attr('d',c=>area(c.b)).attr('fill',c=>c.col);
    IE.watermark(svg,{},false);svg.select('.wm').attr('x',(m.l+W-m.r)/2).style('fill','rgba(0,0,0,.2)');
    /* category names inside ribbons that stay thick enough; a sector with one category is named at the right instead */
    const mc=document.createElement('canvas').getContext('2d');mc.font='600 '+fs+'px "IBM Plex Sans"';names=svg.append('g').attr('font-size',fs).attr('font-weight',600).style('pointer-events','none');
    const cut=spec.split?Y.indexOf(spec.split.at):-1;
    C.forEach(c=>{if(C.filter(d=>d.g===c.g).length<2)return;const k=Math.ceil((mc.measureText(c.n).width+16)/(x(1)-x(0)));let best=null;
      for(let a=0;a+k<N;a++){if(a<cut&&a+k>=cut)continue;const q=c.b.slice(a,a+k+1),t=y(d3.max(q,d=>d[0])),b=y(d3.min(q,d=>d[1]));if(!best||b-t>best.h+.5)best={h:b-t,x:x(a+k/2),y:(t+b)/2};}
      if(best&&best.h>=fs*1.12)names.append('text').datum(c).attr('x',best.x).attr('y',best.y+fs*.35).attr('text-anchor','middle').style('fill','#000').text(c.n);});
    /* sector names and latest shares at the right */
    const lh=fs*1.17,sum=(g,j)=>d3.sum(C.filter(c=>c.g===g),c=>c.s[j]||0),mid=(g,j)=>{const q=C.filter(c=>c.g===g);return (y(q[0].b[j][0])+y(q[q.length-1].b[j][1]))/2;};
    const spread=L=>{for(let i=1;i<L.length;i++)L[i].y=Math.max(L[i].y,L[i-1].y+(L[i-1].h+L[i].h)/2+2);let lim=end+4;for(let i=L.length-1;i>=0;i--){L[i].y=Math.min(L[i].y,lim-L[i].h/2);lim=L[i].y-L[i].h/2-2;}return L;};
    const t=svg.append('g').attr('font-size',fs);
    spread(spec.groups.map(g=>{const L=(g[2]||g[0]).split('|');return {g,L,y:mid(g[0],N-1),h:lh*L.length};})).forEach(l=>l.L.forEach((s,i)=>{const e=t.append('text').attr('x',W-m.r+9).attr('y',l.y-l.h/2+lh*(i+.78)).text(s);if(i===l.L.length-1)e.append('tspan').attr('font-weight',600).text(' '+F(sum(l.g[0],N-1)));}));
    const A=svg.append('g').attr('class','axis');
    [0,25,50,75,100].forEach(v=>A.append('text').attr('x',m.l-8).attr('y',y(100-v)+ax*.35).attr('text-anchor','end').text(v+'%'));
    /* phones turn the labels upright so that every tick keeps its label */
    (spec.ticks||[Y[0],Y[N-1]]).forEach(q=>{const l=Array.isArray(q)?q:[q,q],X=x(Y.indexOf(l[0]));A.append('line').attr('x1',X).attr('x2',X).attr('y1',end).attr('y2',end+6).attr('stroke','#fff');
      const e=A.append('text').text(l[1]);if(ph)e.attr('transform','translate('+(X+5.5)+','+(end+11)+') rotate(-90)').attr('text-anchor','end').style('font-size','16px');else e.attr('x',X).attr('y',H-4).attr('text-anchor','middle');});
    if(!ph&&spec.ytitle)A.append('text').attr('transform','translate('+(ax+1)+','+(m.t+end)/2+') rotate(-90)').attr('text-anchor','middle').text(spec.ytitle);
    if(cut>0){const X=x(cut-.5),f=ph?12:15,g=svg.append('g').attr('font-size',f).attr('opacity',.8).style('pointer-events','none');g.append('line').attr('x1',X).attr('x2',X).attr('y1',m.t).attr('y2',end).attr('stroke','#000').attr('stroke-width',1.5).attr('stroke-dasharray','5 5');
      g.append('text').attr('x',X-6).attr('y',m.t-8).attr('text-anchor','end').text(spec.split.a);g.append('text').attr('x',X+6).attr('y',m.t-8).text(spec.split.b);}
    rule=svg.append('line').attr('y1',m.t).attr('y2',end).attr('stroke','#fff').style('display','none').style('pointer-events','none');
    const at=ev=>{const p=d3.pointer(ev,svg.node());if(p[0]<m.l||p[0]>W-m.r||p[1]<m.t||p[1]>end)return null;const u=x.invert(p[0]),v=y.invert(p[1]),a=Math.min(N-2,Math.floor(u)),f=u-a,e=(c,k)=>c.b[a][k]*(1-f)+c.b[a+1][k]*f;return {j:Math.round(u),c:C.find(c=>v>=e(c,0)&&v<e(c,1))};};
    const off=()=>{IE.tip.hide();rule.style('display','none');show(sel);};
    const over=ev=>{const h=at(ev);if(!h||!(sel||h.c))return off();const c=sel||h.c;show(c);rule.style('display',null).attr('x1',x(h.j)).attr('x2',x(h.j));
      IE.tip.show('<div class="t">'+esc(c.n)+'</div><div class="r"><span>'+Y[h.j]+'</span><b>'+esc(F(c.s[h.j]))+'</b></div><div class="m">'+esc(c.g)+'</div>',ev);};
    /* a click or tap keeps a ribbon traced; the same ribbon again, or anywhere outside the ribbons, clears it */
    svg.on('pointermove',ev=>{if(ev.pointerType==='mouse')over(ev);}).on('pointerleave',ev=>{if(ev.pointerType==='mouse')off();})
      .on('click',ev=>{const h=at(ev);sel=h&&h.c&&h.c!==sel?h.c:null;sel?over(ev):off();})
      .on('keydown',ev=>{svg.node().style.outline='';const d={ArrowDown:1,ArrowUp:-1}[ev.key];if(d){ev.preventDefault();sel=C[((sel?C.indexOf(sel):d>0?-1:0)+d+C.length)%C.length];show(sel);}else if(ev.key==='Escape'){sel=null;off();}});
    show(sel);
  }
  draw();box.classList.add('ready');if(document.fonts)document.fonts.ready.then(draw);
  let t,lw=window.innerWidth;window.addEventListener('resize',()=>{if(window.innerWidth===lw)return;lw=window.innerWidth;clearTimeout(t);t=setTimeout(draw,180);});
}
/* Heatmap table: spec {type:'heat', data, name, group, cols:[[column,label]], hl (index of the column to bold), lim (colour scale stops at ±lim),
   colors:[negative, zero, positive], unit}. Rows keep the file's order; a new value in the group column starts a heading. */
function heat(box,spec,rows){
  const plot=box.querySelector('.cod-plot'),lg=box.querySelector('.cod-legend'),num=v=>v===''||v==null?null:+v,LIM=spec.lim||25;
  const C=spec.colors||['#F590C6','#2b2b2b','#6FD3EA'],col=d3.scaleLinear().domain([-LIM,0,LIM]).range(C).clamp(true);
  const F=v=>v==null?'':(v<0?'−':'')+Math.abs(v).toFixed(1);
  lg.innerHTML='<span style="display:inline-flex;align-items:center;gap:8px">−'+LIM+' or less <i style="display:inline-block;width:150px;height:12px;border-radius:3px;background:linear-gradient(90deg,'+C.join(',')+')"></i> +'+LIM+' or more</span>';
  const R=rows.map(r=>({g:r[spec.group],name:r[spec.name],v:spec.cols.map(c=>num(r[c[0]]))}));
  function draw(){
    IE.csvOf(plot,[spec.group,spec.name].concat(spec.cols.map(c=>c[1].replace(/\n/g,' '))),R.map(r=>[r.g,r.name].concat(r.v)));
    plot.textContent='';const W=plot.clientWidth||600,narrow=W<560,cw=narrow?Math.min(84,W*.22):Math.min(150,W*.17),gap=narrow?6:12,rh=narrow?40:44,hh=narrow?36:42,top=narrow?46:54;
    const x0=W-spec.cols.length*cw-(spec.cols.length-1)*gap,lines=[];let y=top,last=null;
    R.forEach(r=>{if(r.g!==last){lines.push({h:r.g,y});y+=hh;last=r.g;}lines.push({r,y});y+=rh;});
    const svg=d3.select(plot).append('svg').attr('width',W).attr('height',y+6).attr('role','img').attr('aria-label',spec.title||'Heatmap');IE.watermark(svg,{},false);
    spec.cols.forEach((c,j)=>{const cx=x0+j*(cw+gap)+cw/2;c[1].split('\n').forEach((t,k,a)=>svg.append('text').attr('x',cx).attr('y',top-8-(a.length-1-k)*(narrow?17:20)).attr('text-anchor','middle').attr('font-size',narrow?15:18).attr('font-weight',600).text(t));});
    const lw=x0-10,fs=narrow?14:17,maxc=Math.floor(lw/(fs*.52));
    lines.forEach(l=>{
      if(l.h!=null){svg.append('text').attr('x',0).attr('y',l.y+hh*.68).attr('font-size',narrow?16:19).attr('font-weight',700).text(l.h);return;}
      const g=svg.append('g'),r=l.r;g.append('rect').attr('x',0).attr('y',l.y).attr('width',W).attr('height',rh).attr('fill','transparent');
      /* names that don't fit wrap onto a second line (a third would be cut with an ellipsis) */
      const ws=r.name.split(' '),ln=[''];ws.forEach(w=>{const c=ln[ln.length-1];if(c&&(c+' '+w).length>maxc)ln.push(w);else ln[ln.length-1]=c?c+' '+w:w;});
      if(ln.length>2){ln.length=2;ln[1]=ln[1].slice(0,maxc-1)+'…';}
      ln.forEach((t,k)=>g.append('text').attr('x',0).attr('y',l.y+rh/2+6+(ln.length===2?(k?8:-9):0)).attr('font-size',ln.length===2?fs-1:fs).text(t));
      r.v.forEach((v,j)=>{const bx=x0+j*(cw+gap),c=v==null?'#111':col(v),rgb=d3.rgb(c),lum=(.299*rgb.r+.587*rgb.g+.114*rgb.b)/255;
        g.append('rect').attr('x',bx).attr('y',l.y+3).attr('width',cw).attr('height',rh-6).attr('rx',3).attr('fill',c);
        g.append('text').attr('x',bx+cw/2).attr('y',l.y+rh/2+(narrow?6:7)).attr('text-anchor','middle').attr('font-size',narrow?17:20).attr('font-weight',j===spec.hl?700:400).style('fill',lum>.55?'#000':'#fff').text(F(v));});
      g.on('mousemove',ev=>IE.tip.show('<div class="t">'+IE.esc(r.name)+'</div>'+spec.cols.map((c,j)=>'<div class="r"><span>'+IE.esc(c[1].replace(/\n/g,' '))+'</span><b>'+F(r.v[j])+'%</b></div>').join('')+(spec.unit?'<div class="m">'+IE.esc(spec.unit)+'</div>':''),ev)).on('mouseleave',IE.tip.hide);});
  }
  draw();box.classList.add('ready');
  let t,lw=window.innerWidth;window.addEventListener('resize',()=>{if(window.innerWidth===lw)return;lw=window.innerWidth;clearTimeout(t);t=setTimeout(draw,180);});
}
/* Stacked horizontal bars: spec {type:'stack', data, name, segs:[[column,label,color]], count:[column,label], max, step, xlabel, unit}.
   One bar per row in file order; segments wide enough carry their count; one count column sits at the right. */
function stack(box,spec,rows){
  const plot=box.querySelector('.cod-plot'),lg=box.querySelector('.cod-legend'),num=v=>v===''||v==null?0:+v,AX=IE.AXS(box);
  lg.innerHTML=spec.segs.map(c=>'<span>'+IE.sw(c[2])+IE.esc(c[1])+'</span>').join('');
  const R=rows.map(r=>({name:r[spec.name],v:spec.segs.map(c=>num(r[c[0]])),n:spec.count?num(r[spec.count[0]]):null}));
  function draw(){
    IE.csvOf(plot,[spec.name].concat(spec.segs.map(c=>c[1]),spec.count?[spec.count[1].replace(/\n/g,' ')]:[]),R.map(r=>[r.name].concat(r.v,spec.count?[r.n]:[])));
    plot.textContent='';const W=plot.clientWidth||600,narrow=W<560,fs=narrow?15:19,nf=Math.round((narrow?16:19)*AX),rh=narrow?40:50,bh=narrow?30:38;
    const lw=d3.max(R,r=>String(r.name).length)*nf*.6+10,cw=spec.count?(narrow?62:130):0,top=spec.count?(narrow?44:56):8;
    const tot=d3.max(R,r=>d3.sum(r.v)),x=d3.scaleLinear().domain([0,spec.max||tot]).range([lw,W-cw-(narrow?6:16)]);
    const Ht=top+R.length*rh+(narrow?34:40)*AX+(spec.xlabel?28*AX:0)+(narrow?22:0);
    const svg=d3.select(plot).append('svg').attr('width',W).attr('height',Ht).attr('role','img').attr('aria-label',spec.title||'Chart');
    /* the bars fill the plot and would hide a centred watermark, so it sits in the free bottom-right corner */
    svg.append('text').attr('class','wm').attr('aria-hidden','true').style('pointer-events','none').attr('x',W-4).attr('y',Ht-6).attr('text-anchor','end').attr('font-weight',600).style('font-size',(narrow?14:18)+'px').style('fill','rgba(255,255,255,.5)').text('indiaemerges.com');
    if(spec.count)spec.count[1].split('\n').forEach((t,k,a)=>svg.append('text').attr('x',W-cw/2).attr('y',top-10-(a.length-1-k)*(narrow?17:21)).attr('text-anchor','middle').attr('font-size',narrow?14:18).attr('font-weight',700).text(t));
    R.forEach((r,i)=>{const y0=top+i*rh,g=svg.append('g');let c=0;
      g.append('rect').attr('x',0).attr('y',y0).attr('width',W).attr('height',rh).attr('fill','transparent');
      g.append('text').attr('class','axis-n').attr('x',lw-10).attr('y',y0+rh/2+nf*.36).attr('text-anchor','end').attr('font-size',nf).style('fill','rgba(255,255,255,.9)').text(r.name);
      r.v.forEach((v,j)=>{if(!v)return;const a=x(c),b=x(c+v);c+=v;const col=spec.segs[j][2];
        g.append('rect').attr('x',a).attr('y',y0+(rh-bh)/2).attr('width',Math.max(1,b-a-(b<x(tot)-1?2:0))).attr('height',bh).attr('fill',col);
        const t=String(v);if(b-a>=t.length*fs*.62+8){const rgb=d3.rgb(col),lum=(.299*rgb.r+.587*rgb.g+.114*rgb.b)/255;
          g.append('text').attr('x',(a+b)/2-1).attr('y',y0+rh/2+fs*.36).attr('text-anchor','middle').attr('font-size',fs).style('fill',lum>.5?'#000':'#fff').text(t);}});
      if(spec.count)g.append('text').attr('x',W-cw/2).attr('y',y0+rh/2+nf*.36).attr('text-anchor','middle').attr('font-size',nf).attr('font-weight',700).text(IE.IN(r.n));
      g.on('mousemove',ev=>IE.tip.show('<div class="t">'+IE.esc(r.name)+'</div>'+spec.segs.map((s2,j)=>'<div class="r"><span>'+IE.sw(s2[2])+IE.esc(s2[1])+'</span><b>'+r.v[j]+'</b></div>').join('')+(spec.count?'<div class="r"><span><b>'+IE.esc(spec.count[1].replace(/\n/g,' '))+'</b></span><b>'+r.n+'</b></div>':'')+(spec.unit?'<div class="m">'+IE.esc(spec.unit)+'</div>':''),ev)).on('mouseleave',IE.tip.hide);});
    const xa=svg.append('g').attr('class','axis'),yb=top+R.length*rh,st=spec.step||(narrow?100:50);
    d3.range(0,(spec.max||tot)+1,st).forEach(v=>xa.append('text').attr('x',x(v)).attr('y',yb+24*AX).attr('text-anchor','middle').text(v));
    if(spec.xlabel)xa.append('text').attr('x',(x.range()[0]+x.range()[1])/2).attr('y',yb+(narrow?50:54)*AX).attr('text-anchor','middle').text(spec.xlabel);
  }
  draw();box.classList.add('ready');
  let t,lw=window.innerWidth;window.addEventListener('resize',()=>{if(window.innerWidth===lw)return;lw=window.innerWidth;clearTimeout(t);t=setTimeout(draw,180);});
}
/* Dots on one axis: spec {type:'dots', data, name, sub, value, lo, hi, hl:[column,value], colors:[[column,value,color]], refs:[{v,label}], min, max, dec, vname, unit, legend:[[name,color,'dot'|'line'|'range']], note} */
function dots(box,spec,rows){
  const plot=box.querySelector('.cod-plot'),lg=box.querySelector('.cod-legend'),num=v=>v===''||v==null?null:+v;
  const fmt=v=>v==null?'n/a':v.toFixed(spec.dec!=null?spec.dec:Number.isInteger(Math.round(v*100)/10)?1:2)+'%';/* one decimal unless the value has two, e.g. 7.35 */
  const colorOf=r=>{const c=(spec.colors||[]).find(c=>r[c[0]]===c[1]);return c?c[2]:'#6FD3EA';};
  const R=rows.map(r=>({name:r[spec.name],sub:spec.sub?r[spec.sub]:'',v:num(r[spec.value]),lo:spec.lo?num(r[spec.lo]):null,hi:spec.hi?num(r[spec.hi]):null,color:colorOf(r),hl:spec.hl?r[spec.hl[0]]===spec.hl[1]:false,extra:spec.note&&r[spec.note]?'<div class="m">'+IE.esc(r[spec.note])+'</div>':''}));
  lg.innerHTML=(spec.legend||[]).map(l=>'<span><i class="sw'+(l[2]==='line'?' ln':'')+'" style="'+(l[2]==='dot'?'background:'+l[1]+';border-radius:50%':l[2]==='line'?'background:repeating-linear-gradient(90deg,'+l[1]+' 0 5px,transparent 5px 9px)':'background:'+l[1]+';height:5px;border-radius:3px')+'"></i>'+IE.esc(l[0])+'</span>').join('');
  function draw(){IE.dots(plot,{rows:R,refs:spec.refs,min:spec.min,max:spec.max,fmt,vname:spec.vname,unit:spec.unit,label:spec.title||'Chart'});}
  draw();box.classList.add('ready');
  let t,lw=window.innerWidth;window.addEventListener('resize',()=>{if(window.innerWidth===lw)return;lw=window.innerWidth;clearTimeout(t);t=setTimeout(draw,180);});
}
/* State map with a toggle between measures: spec {type:'map', data, state, measures:[{col,label,kind,unit}], tip:[[column,label,kind]]}.
   Loads topojson and the India outline only when a map chart is shown. */
const once={};function script(src){return once[src]||(once[src]=new Promise((ok,no)=>{const s=document.createElement('script');s.src=src;s.onload=ok;s.onerror=no;document.head.appendChild(s);}));}
async function map(box,spec,rows){
  try{if(!window.topojson)await script('https://cdnjs.cloudflare.com/ajax/libs/topojson/3.0.2/topojson.min.js');if(!window.GEO)await script('/assets/india-geo.js');}catch(e){return;}
  const ui=box.querySelector('.cod-ui'),plot=box.querySelector('.cod-plot'),lg=box.querySelector('.cod-legend'),h=IE.h,st={m:0};
  const byState={};rows.forEach(r=>byState[r[spec.state]]=r);
  const num=v=>v===''||v==null?null:+v;
  function controls(){ui.textContent='';if(spec.measures.length>1)ui.appendChild(h('div',{class:'ctl'},[h('span',{class:'lab',text:'Show'}),IE.seg(spec.measures.map((m,k)=>[k,m.label]),st.m,v=>{st.m=v;controls();draw();})]));}
  if(spec.cats)return catMap();
  /* categorical map: spec.colors {category: colour}, spec.order [legend order], spec.cats [{name (toggle label), col (category column),
     label (number column written on each state), kind, noLabel [categories left unlabelled], tip [[column,label,kind|'text']], note}] */
  function catMap(){
    function controls(){ui.textContent='';if(spec.cats.length>1)ui.appendChild(h('div',{class:'ctl'},[h('span',{class:'lab',text:'Largest by'}),IE.seg(spec.cats.map((c,k)=>[k,c.name]),st.m,v=>{st.m=+v;controls();drawC();})]));}
    function drawC(){const C=spec.cats[st.m],values={},cats={};
      rows.forEach(r=>{cats[r[spec.state]]=r[C.col];const v=num(r[C.label]);values[r[spec.state]]=v==null?0:v;});
      const present=new Set(Object.values(cats));
      lg.innerHTML=(spec.order||[...present]).filter(c=>present.has(c)).map(c=>'<span>'+IE.sw(spec.colors[c]||'#777')+IE.esc(c)+'</span>').join('');
      IE.mapChart(plot,{values,title:C.labelName||C.label,kind:C.kind,label:(spec.title||'Map')+': '+C.name,fillOf:n=>cats[n]?spec.colors[cats[n]]||'#777':null,
        labelOf:(n,v)=>(C.noLabel||[]).includes(cats[n])||(C.noLabelCol&&String((byState[n]||{})[C.noLabelCol])==='True')?'':IE.fmtShort(v,C.kind),
        tipHtml:(geo,n)=>{const r=byState[n];if(!r)return '<div class="t">'+IE.esc(geo)+'</div><div class="m">No data</div>';
          return '<div class="t">'+IE.esc(geo)+'</div>'+(C.tip||[]).map(t=>{const raw=r[t[0]];const val=t[2]==='text'?IE.esc(raw||'n/a'):IE.fmt(num(raw),t[2])+(t[3]||'');return '<div class="r"><span>'+IE.esc(t[1])+'</span><b>'+val+'</b></div>';}).join('')+(C.withheldCol&&String(r[C.withheldCol])==='True'&&C.withheldNote?'<div class="m">'+IE.esc(C.withheldNote)+'</div>':'')+(C.note?'<div class="m">'+IE.esc(C.note)+'</div>':'');}});
      const cols=Object.keys(rows[0]);IE.csvOf(plot,cols,rows.map(r=>cols.map(c=>r[c])));}
    controls();drawC();box.classList.add('ready');
    let t,lw=window.innerWidth;window.addEventListener('resize',()=>{if(window.innerWidth===lw)return;lw=window.innerWidth;clearTimeout(t);t=setTimeout(drawC,180);});}
  function draw(){const M=spec.measures[st.m],values={};rows.forEach(r=>{const v=num(r[M.col]);if(v!=null)values[r[spec.state]]=v;});
    const cl=IE.classer(Object.values(values),null,M.breaks);lg.textContent='';lg.appendChild(IE.scaleLegend(cl,M.kind));
    IE.mapChart(plot,{values,cl,kind:M.kind,title:M.label,unit:M.unit,label:(spec.title||'Map')+': '+M.label,
      tipHtml:(geo,n)=>{const r=byState[n];if(!r)return '<div class="t">'+IE.esc(geo)+'</div><div class="m">No data</div>';
        return '<div class="t">'+IE.esc(geo)+'</div>'+(spec.tip||[]).map(t=>'<div class="r"><span>'+IE.esc(t[1])+'</span><b>'+IE.fmt(num(r[t[0]]),t[2])+'</b></div>').join('')+(M.unit?'<div class="m">'+IE.esc(M.unit)+'</div>':'');}});}
  controls();draw();box.classList.add('ready');
  let t,lw=window.innerWidth;window.addEventListener('resize',()=>{if(window.innerWidth===lw)return;lw=window.innerWidth;clearTimeout(t);t=setTimeout(draw,180);});
}
function init(){if(!window.IE||!window.d3)return;if(!document.getElementById('tip'))document.body.appendChild(IE.h('div',{id:'tip',role:'status'}));document.querySelectorAll('.cod-int[data-spec]').forEach(build);}
if(document.readyState==='loading')document.addEventListener('DOMContentLoaded',init);else init();
})();
