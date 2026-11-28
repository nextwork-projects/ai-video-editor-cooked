// The video page in Tella's layout (layout 5): a colourful tool rail, one tool card on the left, the video with a
// small bar under it, a slim timeline card, and the Script (the transcript) as the first tab of the right card with
// the note box under it. Two tools live here:
//   Cut         Tella's Cut panel on cooked.'s cut: Mistakes (the cut's flagged retakes and false starts: Review in the
//               Script, Keep one, or Cut all), Buffers, Silences (Natural / Fast / Faster: which shortened pauses stay
//               short) and Filler words. It drives the transcript's own edits (PEND, applyEdits, edTxOp), so nothing
//               waits for Claude: the page plays the change at once and Apply writes it, as the Script does.
//   Storyboard  one card per beat (beats.json, or one per transcript line before the edit is planned): a still, the
//               line, the visual planned on it (visuals.json), the style in use (style.json), Approve and Comment.
//               An approved beat goes into review.json beats_ok (/story/ok); a comment is a note at the beat.
// Loaded after review.html's script and review-scene.js, so it wraps their openTool and render.
(()=>{
const css=`
@media (prefers-color-scheme:dark){:root:not([data-theme=light]){--page:#131416;--panel:#1B1C20;--rail:#131416;--line:rgba(255,255,255,.08);--line2:rgba(255,255,255,.14);--chip:#25262B;--raise:#34353B;--hover:rgba(255,255,255,.06)}}
:root[data-theme=dark]{--page:#131416;--panel:#1B1C20;--rail:#131416;--line:rgba(255,255,255,.08);--line2:rgba(255,255,255,.14);--chip:#25262B;--raise:#34353B;--hover:rgba(255,255,255,.06)}
:root{--acc:#6B5CF6;--acc2:#8F83FF;--onacc:#fff}
:root:not([data-theme=dark]){--page:#F3F3F5}
@media (prefers-color-scheme:dark){:root:not([data-theme=light]){--page:#131416}}
body{background:var(--page)}
.rail{border-right:0;background:var(--page)}
header{border-bottom:0}
/* the rail: Tella's app-icon tiles, a label under each */
.ritem.rtool{gap:6px;color:var(--muted)}
.ritem.rtool i{width:40px;height:40px;border-radius:11px;color:#fff;background:linear-gradient(160deg,var(--c1,#9CA3AF),var(--c2,#6B7280));box-shadow:inset 0 1px 0 rgba(255,255,255,.35),0 2px 6px rgba(0,0,0,.35)}
.ritem.rtool i svg{width:21px;height:21px;stroke-width:2.1}
.ritem.rtool:hover i{background:linear-gradient(160deg,var(--c1),var(--c2));filter:brightness(1.08)}
.ritem.rtool.on{color:var(--strong);font-weight:600}.ritem.rtool.on i{background:linear-gradient(160deg,var(--c1),var(--c2));outline:2px solid var(--acc);outline-offset:2px}
#railcut{--c1:#FF7A6B;--c2:#E2372B}#railsb{--c1:#8EA2FF;--c2:#4A5CF0}#railtext{--c1:#FF8BD0;--c2:#D83C93}#railcap{--c1:#FFD45E;--c2:#F0901A}
#railsnd{--c1:#62E592;--c2:#16A452}#railmed{--c1:#5ED6EC;--c2:#1B88D2}#railinsp{--c1:#B8A8FF;--c2:#7A50EE}
#railtx{display:none!important}
/* the cards: each panel a rounded card on the page, with a gap around */
main{gap:12px;padding:0 12px 12px 0}
#tside,#pside,aside{border:1px solid var(--line)!important;border-radius:14px;background:var(--panel)}
#tside{width:350px}
aside{width:var(--sidew,400px)}
#rszside{display:none}
body.l5empty #pside{display:none!important}body.l5empty #railinsp.on i{outline:none}
.ritem.rtool i,.ritem.rtool.on i,.ritem.rtool:hover i{background:linear-gradient(160deg,var(--c1,#9CA3AF),var(--c2,#6B7280))!important}
.timeline{background:var(--panel);border:1px solid var(--line);border-radius:14px;padding:6px 10px 8px}
/* the video: no transcript beside it any more, as big as it fits; the controls a small bar under it */
#rsztx{display:none!important}
body.withTx #pair,body.edcalm.withTx.vertical #pair{flex:1 1 auto}
body.withTx .pl,body.withTx:not(.vertical) .pl,body.edcalm.withTx.vertical .pl,body.edcalm.withTx.vertical.txfold .pl,body.withTx.vertical.txfold .pl{width:min(100cqw,calc(100cqh * var(--arw) / var(--arh)))}
body.withTx:not(.vertical) #stage{flex-direction:row}body.withTx:not(.vertical) #pair{height:100%}body.withTx:not(.vertical) .player{aspect-ratio:var(--arw)/var(--arh);height:auto}
.player{border-radius:14px;overflow:hidden}
.transport{align-self:center;justify-self:center;width:auto;height:auto;gap:2px;padding:4px;background:var(--panel);border:1px solid var(--line);border-radius:12px;box-shadow:0 8px 24px rgba(0,0,0,.25)}
.transport .grow{flex:0 0 8px}
/* Export: the one purple button, Tella's Share */
#mexport{background:var(--acc)!important;color:var(--onacc)!important;border-color:var(--acc)!important}
/* the Script: the transcript is the right card's first tab, every line bright and easy to read */
aside #tx{display:none;flex:1 1 auto!important;order:0!important;align-self:stretch!important;min-height:0;border:0;border-radius:0}
body.tabscript.withTx aside #tx{display:flex}
body.tabscript.withTx #list,body.tabscript.withTx .mhead2{display:none}
body:not(.withTx) #ptabs [data-tab=script]{display:none}
aside .txhead{display:none}
body.txfold aside #txlines,body.txfold aside #txtools{display:flex!important}
aside #txlines{padding:6px 20px 16px}
aside #txlines .ln{display:block;margin:0 0 14px;padding:0;background:none}
aside #txlines .lt{display:none}
aside #txlines .lw{font-size:15px;line-height:23px;font-weight:500;color:var(--strong)}
aside #txlines .ln.cur{background:none}
aside #txlines .tw{color:var(--strong)}aside #txlines .flag .fw .tw,aside #txlines .flag .fw .pz{margin-right:.28em}
aside #txlines .tw.past{color:var(--strong)}
aside #txlines .tw.cut{color:var(--quiet);text-decoration:line-through;text-decoration-color:rgba(229,83,75,.75)}
aside #txlines .tw.now{background:none;box-shadow:inset 0 -3px 0 var(--acc);border-radius:0;color:var(--strong)}
aside #txlines .tw.sel{background:rgba(107,92,246,.35)}
aside #txlines .flag{display:inline;background:none;border:0;padding:0;margin:0}
aside #txlines .flag .fb{display:inline}aside #txlines .flag .fl{display:inline-flex;align-items:center;gap:4px;margin-right:6px;padding:0 6px;border-radius:6px;background:var(--chip);color:var(--muted);font-size:11.5px;line-height:18px;font-weight:600;vertical-align:1px}
aside #txlines .flag .fl svg{width:11px;height:11px}aside #txlines .flag .fw{display:inline}
aside #txlines .flag .fa{display:inline-flex;gap:2px;margin-left:6px;vertical-align:-3px}aside #txlines .flag .fa button{width:22px;height:22px;border-radius:6px}
aside .txtools{border-top:1px solid var(--line)}
/* the tool card's own sections: Tella's Cut and Storyboard */
.l5b{display:flex;flex-direction:column;min-height:0;flex:1;overflow:auto}
.l5b[hidden]{display:none}
.l5s{padding:16px 18px 18px;border-bottom:1px solid var(--line)}
.l5s h4{display:flex;align-items:center;gap:9px;margin:0 0 6px;font-size:14px;line-height:18px;font-weight:600;color:var(--strong)}
.l5s h4 svg{width:16px;height:16px;color:var(--muted);flex-shrink:0}
.l5s p{margin:0 0 12px;color:var(--muted);font-size:13px;line-height:18px}
.l5s p:last-child{margin-bottom:0}
.l5two{display:flex;gap:8px}.l5two button{flex:1}
.l5btn{height:36px;padding:0 12px;border-radius:9px;border:1px solid var(--line);background:var(--panel);color:var(--strong);font-weight:500;width:100%}
.l5btn:hover:not(:disabled){border-color:var(--line2);background:var(--hover)}.l5btn:disabled{color:var(--quiet);cursor:default}
.l5btn.go{background:var(--acc);border-color:var(--acc);color:var(--onacc)}.l5btn.go:hover:not(:disabled){background:var(--acc2);border-color:var(--acc2)}
.l5seg{display:flex;padding:3px;border-radius:9px;background:var(--chip);margin-bottom:10px}
.l5seg button{flex:1;height:30px;border-radius:7px;color:var(--muted);font-weight:500}.l5seg button.on{background:var(--raise);color:var(--strong);box-shadow:var(--sh)}
.l5seg button:disabled{cursor:default}
.l5row{display:flex;align-items:center;gap:10px;padding:8px 0;border-top:1px solid var(--line);cursor:pointer}
.l5row>div{flex:1;min-width:0}.l5row b{font-size:12px;font-weight:600;color:var(--strong)}.l5row em{font-style:normal;color:var(--acc2);font-size:12px;margin-left:4px}
.l5row .w{color:var(--muted);font-size:12px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.l5row .w.x{text-decoration:line-through;text-decoration-color:rgba(229,83,75,.75)}
.l5row button{height:26px;padding:0 10px;border-radius:7px;border:1px solid var(--line);font-size:12px;color:var(--ink2);flex-shrink:0}
.l5row button:hover{border-color:var(--line2);color:var(--strong)}
.l5more{color:var(--muted);font-size:12px;padding-top:8px;border-top:1px solid var(--line)}
.l5foot{padding:12px 16px 14px;border-top:1px solid var(--line);display:flex;flex-direction:column;gap:8px;flex-shrink:0;margin-top:auto}
.l5foot small{color:var(--muted);font-size:12px;line-height:16px}
.l5sty{margin:14px 14px 0;padding:10px 12px;border-radius:11px;background:var(--chip);display:flex;flex-direction:column;gap:2px}
.l5sty b{font-size:13px;color:var(--strong)}.l5sty small{color:var(--muted);font-size:12px}
.l5prog{display:flex;justify-content:space-between;color:var(--muted);font-size:12px;margin:12px 16px 6px}.l5prog b{color:var(--strong)}
.l5bar{height:3px;border-radius:2px;background:var(--chip);margin:0 16px 8px}.l5bar i{display:block;height:100%;border-radius:2px;background:var(--ok)}
.l5cards{display:flex;flex-direction:column;gap:8px;padding:6px 12px 12px}
.l5c{display:flex;gap:12px;padding:10px;border-radius:12px;background:var(--chip);border:1px solid transparent;cursor:pointer}
.l5c.cur{border-color:var(--acc);box-shadow:0 0 0 1px var(--acc)}
.l5c .im{width:54px;height:96px;border-radius:8px;flex-shrink:0;background:var(--raise) center/cover no-repeat}
.l5c .bt{min-width:0;flex:1;display:flex;flex-direction:column;gap:5px}
.l5c .bm{display:flex;align-items:center;gap:7px;color:var(--muted);font-size:12px;font-variant-numeric:tabular-nums}
.l5c .bm span{min-width:20px;height:20px;padding:0 5px;border-radius:6px;background:var(--raise);color:var(--ink2);display:grid;place-items:center;font-weight:600;font-size:11px}
.l5c .bl{color:var(--strong);font-size:13px;line-height:18px;display:-webkit-box;-webkit-line-clamp:2;-webkit-box-orient:vertical;overflow:hidden}
.l5c .vcs{display:flex;flex-wrap:wrap;gap:5px}
.l5c .vc{font-size:11.5px;line-height:15px;padding:3px 8px;border-radius:6px;background:rgba(107,92,246,.16);color:var(--ink2);max-width:100%;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.l5c .vc b{font-weight:600;color:var(--strong)}.l5c .vc.q{background:var(--raise);color:var(--muted)}
.l5c .ba{display:flex;gap:6px;margin-top:2px}
.l5c .ba button{display:flex;align-items:center;gap:5px;height:26px;padding:0 9px;border-radius:7px;border:1px solid var(--line);color:var(--ink2);font-size:12px;font-weight:500}
.l5c .ba button:hover{border-color:var(--line2);color:var(--strong)}
.l5c .ba svg{width:13px;height:13px}
.l5c .ba .ok.y{background:rgba(61,214,140,.14);border-color:transparent;color:var(--ok)}
.l5c .ba .cm.y{background:var(--acc);border-color:transparent;color:var(--onacc)}
`;
const st=document.createElement('style');st.textContent=css;document.head.appendChild(st);
const $=id=>document.getElementById(id);
const SVG=(p,w)=>`<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="${w||1.9}" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">${p}</svg>`;
const I={cut:SVG('<circle cx="6.5" cy="17" r="2.6"/><circle cx="17.5" cy="17" r="2.6"/><path d="M8.3 15.2 17 4M15.7 15.2 7 4"/>'),
  sb:SVG('<rect x="4" y="4" width="7" height="7" rx="1.6"/><rect x="13" y="4" width="7" height="7" rx="1.6"/><rect x="4" y="13" width="7" height="7" rx="1.6"/><rect x="13" y="13" width="7" height="7" rx="1.6"/>'),
  mist:SVG('<rect x="4" y="4" width="16" height="16" rx="4"/><path d="M8 15s1.5-2 4-2 4 2 4 2M9 9.5h.01M15 9.5h.01"/>'),
  buf:SVG('<path d="M12 3v4M12 17v4M5 12H3M21 12h-2M7 7 5.5 5.5M18.5 18.5 17 17M7 17l-1.5 1.5M18.5 5.5 17 7"/>'),
  sil:SVG('<path d="M4 10v4h4l5 4V6L8 10z"/><path d="M17 9l4 6M21 9l-4 6"/>'),
  fil:SVG('<path d="M20 12a8 8 0 0 1-8 8H4l1.5-3A8 8 0 1 1 20 12z"/><path d="M9 12h6"/>'),
  ok:SVG('<path d="M5 12.5l4.5 4.5L19 7.5"/>',2.4),cm:SVG('<path d="M20 12a8 8 0 0 1-8 8H4l1.5-3A8 8 0 1 1 20 12z"/>')};

// ---- the rail: Cut and Storyboard first, then Text, Captions (Subs), Sounds (Audio), Media, Properties
const mk=(id,label,icon,title)=>{const b=document.createElement('button');b.className='ritem rtool';b.id=id;b.type='button';b.title=title;b.innerHTML=`<i>${icon}</i>${label}`;return b};
const rc=mk('railcut','Cut',I.cut,'Cut: mistakes, silences and filler words'),rs=mk('railsb','Storyboard',I.sb,'Storyboard: every beat of the edit');
$('railtext').before(rc,rs);$('railcap').lastChild.textContent='Subs';$('railsnd').lastChild.textContent='Audio';$('railsnd').after($('railmed'));
rc.onclick=()=>openTool(tool==='cut'?null:'cut');rs.onclick=()=>openTool(tool==='story'?null:'story');

// ---- the tool card's two new bodies, and openTool knowing them
const tsd=$('tside');
const cb=document.createElement('div');cb.id='cutbody';cb.className='l5b';cb.hidden=true;
const sb=document.createElement('div');sb.id='sbbody';sb.className='l5b';sb.hidden=true;
tsd.append(cb,sb);
const o=openTool;
openTool=function(n){const r=o(n);cb.hidden=n!=='cut';sb.hidden=n!=='story';rc.classList.toggle('on',n==='cut');rs.classList.toggle('on',n==='story');
  if(n==='cut'){$('tsht').textContent='Cut';cut()}if(n==='story'){$('tsht').textContent='Storyboard';story(true)}return r};
$('tclose').addEventListener('click',()=>{cb.hidden=sb.hidden=true;rc.classList.remove('on');rs.classList.remove('on')});
const r0=render;render=function(){const x=r0.apply(this,arguments);l5empty();if(tool==='cut')cut();if(tool==='story')story(false);return x};

// Properties (the column beside the tool card) only while something is picked: one tool card at a time, as in Tella
function l5empty(){const B=$('ibody');document.body.classList.toggle('l5empty',!!B&&B.children.length===1&&!!B.querySelector(':scope>.ihead'))}
new MutationObserver(l5empty).observe($('ibody'),{childList:true});
// ---- Cut
const FILL=/^(um+|uh+|erm+|hmm+|uhm+)[,.?!]*$/i;
const SIL={natural:.6,fast:.35,faster:0};   // a shortened pause up to this long goes back whole; Faster keeps every one short
let cutH='';
function mistakes(){return BLK.filter(b=>b.kind!=='pause').map(b=>({...b,cut:W.slice(b.a,b.b+1).every((w,i)=>w.nt||cutNow(b.a+i)),
  at:(W.slice(b.b).find(x=>x.t!=null)||W[b.a]).t,said:W.slice(b.a,b.b+1).map(w=>w.w).join(' ')}))}
function pauses(){const o=[];W.forEach((w,k)=>{if(w.pz!=null&&!w.nt&&!w.cut0)o.push({k,s:+w.pz})});return o}
function fillers(){const o=[];W.forEach((w,k)=>{if(w.nt||!FILL.test(w.w))return;
  const live=view.stage==='edit'?w.t!=null&&!edGone(k):!cutNow(k);if(!live)return;
  const n=W.slice(k+1).find(x=>!x.nt);if(n&&n.s-w.e<.04)return;   // said straight into the next word: cutting it jumps (Tella keeps these too)
  o.push(k)});return o}
const back=()=>new Set(pausesBack());
let silPick=null;   // the preset last clicked: Fast and Faster can match the same pauses
function preset(){const b=back(),ps=pauses(),lead=W.findIndex(w=>!w.nt),fits=n=>ps.every(p=>p.k===lead||b.has(p.k)===(p.s<=SIL[n]));
  if(silPick&&fits(silPick))return silPick;for(const n of ['faster','fast','natural'])if(fits(n))return n;return null}
const push=e=>{PEND.push(e);HIST.push({pend:e})};
function cut(){
  if(!S||!view)return;txWords();const ed=txEditable(),eo=edTxOk(),src=txSource();
  if(!src||!W.length){const h='<div class="l5s"><p>The cut shows here once the take has a transcript.</p></div>';if(cutH!==h){cutH=h;cb.innerHTML=h}return}
  const ms=mistakes(),nc=ms.filter(m=>m.cut).length,ps=pauses(),b=back(),fl=fillers(),pr=preset(),n=nChanges();
  const saved=ps.filter(p=>!b.has(p.k)).reduce((a,p)=>a+p.s,0);
  const kinds={};ms.forEach(m=>kinds[m.kind]=(kinds[m.kind]||0)+1);
  const said=Object.entries(kinds).map(([k,c])=>plural(c,(KIND[k]||k).toLowerCase())).join(' and ');
  const rows=ms.slice(0,5).map((m,i)=>`<div class="l5row" data-seek="${m.a}"><div><b>${esc(KIND[m.kind]||m.kind)}</b><em>${m.at!=null?fmt(m.at):''}</em><div class="w${m.cut?' x':''}">${esc(m.said)}</div></div>${ed?`<button data-mk="${i}">${m.cut?'Keep':'Cut'}</button>`:''}</div>`).join('');
  const ro=ed?'':eo?'<p>These change on the cut. Pick The cut at the top to change them.</p>':'<p>Read only on this draft.</p>';
  let h=`<section class="l5s"><h4>${I.mist}Mistakes</h4>`+(ms.length?`<p>${ms.length} found: ${esc(said)}. ${nc===ms.length?'All are cut.':nc?nc+' cut, '+(ms.length-nc)+' kept.':'All are kept.'} Review them in the script, or cut them all at once.</p>`+
      `<div class="l5two"><button class="l5btn go" data-review>Review</button><button class="l5btn" data-cutall${!ed||nc===ms.length?' disabled':''}>${nc===ms.length?'All '+ms.length+' cut':'Cut all '+ms.length}</button></div>`+
      `<div style="margin-top:12px">${rows}${ms.length>5?`<div class="l5more">${ms.length-5} more in the script</div>`:''}</div>`+ro
    :'<p>No retakes or false starts found in this take.</p>')+`</section>`;
  const lead=W.findIndex(w=>!w.nt),lb=lead>=0&&W[lead].pz!=null&&b.has(lead);
  h+=`<section class="l5s"><h4>${I.buf}Buffers</h4>`+(lb?`<p>The video starts ${W[lead].pz} s before the first word. Remove it to start on the word.</p><button class="l5btn" data-buf${ed?'':' disabled'}>Remove buffers</button>`
      :'<p>The video starts and ends on a word. No buffers left.</p>')+`</section>`;
  h+=`<section class="l5s"><h4>${I.sil}Silences</h4>`+(ps.length?`<p>${plural(ps.length-[...b].filter(k=>ps.some(p=>p.k===k)).length,'pause')} cut short, ${saved.toFixed(1)} seconds saved. Natural keeps pauses up to ${SIL.natural} s, Fast up to ${SIL.fast} s, Faster cuts them all short.</p>`+
      `<div class="l5seg" role="group" aria-label="how short the pauses get">${Object.keys(SIL).map(k=>`<button data-sil="${k}"${pr===k?' class="on"':''}${ed?'':' disabled'}>${k[0].toUpperCase()+k.slice(1)}</button>`).join('')}</div>`+(ed?'':ro)
    :'<p>No long pauses in this take.</p>')+`</section>`;
  h+=`<section class="l5s"><h4>${I.fil}Filler words</h4>`+(fl.length?`<p>${plural(fl.length,'filler word')} found. Remove ${fl.length>1?'them':'it'} to save about ${fl.reduce((a,k)=>a+(W[k].e-W[k].s),0).toFixed(1)} seconds.</p><button class="l5btn" data-fill${ed||eo?'':' disabled'}>Remove ${plural(fl.length,'filler word')}</button>`
    :'<p>No filler words left in this video.</p>')+`</section>`;
  if(ed&&n)h+=`<div class="l5foot"><button class="l5btn go" data-apply>Apply ${plural(n,'change')}</button><small>It already plays this way. Apply saves it into the cut.</small></div>`;
  if(cutH!==h){cutH=h;cb.innerHTML=h;cb._ms=ms}else cb._ms=ms;
}
cb.addEventListener('click',e=>{const t=e.target.closest('button,[data-seek]');if(!t)return;const ms=cb._ms||[];
  if(t.dataset.mk!=null){e.stopPropagation();const m=ms[+t.dataset.mk];if(!m)return;push({op:m.cut?'restore':'cut',a:m.a,b:m.b});return txChanged()}
  if(t.dataset.seek!=null){const k=+t.dataset.seek;seekWord(k);scriptTo(k);return}
  if(t.dataset.review!=null){const m=ms[0];if(m)scriptTo(m.a);return}
  if(t.dataset.cutall!=null){ms.filter(m=>!m.cut).forEach(m=>push({op:'cut',a:m.a,b:m.b}));return txChanged()}
  if(t.dataset.buf!=null){const lead=W.findIndex(w=>!w.nt);PEND=PEND.filter(x=>!(x.op==='pause'&&x.k===lead));return txChanged()}
  if(t.dataset.sil!=null){silPick=t.dataset.sil;const thr=SIL[t.dataset.sil],ps=pauses(),lead=W.findIndex(w=>!w.nt),keepLead=back().has(lead);
    PEND=PEND.filter(x=>x.op!=='pause'||x.k===lead);ps.forEach(p=>{if(p.k!==lead&&p.s<=thr)push({op:'pause',k:p.k})});if(keepLead&&!PEND.some(x=>x.op==='pause'&&x.k===lead))push({op:'pause',k:lead});return txChanged()}
  if(t.dataset.fill!=null){const fl=fillers();if(!fl.length)return;
    if(txEditable()){fl.forEach(k=>push({op:'cut',a:k,b:k}));return txChanged()}
    if(edTxOk()){const r2=x=>Math.round(x*100)/100,c=cuts(),T=D(),add=fl.map(k=>[r2(W[k].t),r2(wEnd(k))]);   // the edit: one save for all of them
      const ts=add.flat().filter(t=>t>.05&&t<T-.05&&!c.splits.some(x=>Math.abs(x-t)<.01));
      setCuts({...c,splits:[...new Set([...c.splits,...ts])].sort((a,b)=>a-b),gone:[...c.gone,...add]},'cut filler words');toast('Filler words cut. It plays without them now.')}
    return}
  if(t.dataset.apply!=null)return applyEdits()});
function scriptTo(k){tab='script';render();requestAnimationFrame(()=>{const el=document.querySelector(`#txlines [data-k="${k}"]`);if(el){txHand=Date.now();el.scrollIntoView({block:'center',behavior:'smooth'})}})}

// ---- Storyboard
let SB=null,sbFor='',sbH='';const stills={};let grab=null;
async function story(fresh){
  if(!S||!view)return;
  if(fresh||!SB||sbFor!==key(view)){sbFor=key(view);try{SB=await (await fetch('/story')).json()}catch(e){SB={beats:[],ok:[]}}}
  let beats=SB.beats||[];const planned=beats.length>0;
  if(!planned){txWords();const ls=[];W.forEach(w=>{if(w.t==null||w.nt)return;const l=ls[ls.length-1];if(l&&l.li===w.li){l.end=w.t+(w.e-w.s);l.text+=' '+w.w}else ls.push({li:w.li,start:w.t,end:w.t+(w.e-w.s),text:w.w})});
    beats=ls.map((l,i)=>({i,start:l.start,end:l.end,text:l.text,visuals:[]}))}
  const ok=new Set(SB.ok||[]),now=v.currentTime,cms=(S.comments||[]).filter(c=>c.stage===S.stage&&c.round===S.round);
  const ncm=b=>cms.filter(c=>{const t=+(c.new_t??c.t);return t>=b.start-.05&&t<b.end+.05}).length;
  const T=beats.length?beats[beats.length-1].end:0;
  const name=SB.handle?SB.handle.replace(/^own-/,'').replace(/-/g,' ').replace(/^./,c=>c.toUpperCase()):'';
  let h=(SB.skill||name?`<div class="l5sty"><b>${esc(name||SB.skill)}</b><small>${esc([SB.skill,SB.handle&&SB.handle.startsWith('own-')?'your own style':''].filter(Boolean).join(' · '))}</small></div>`:'')+
    `<div class="l5prog"><span>${plural(beats.length,'beat')} · ${fmt(T)}</span><span><b>${beats.filter(b=>ok.has(b.i)).length}</b> of ${beats.length} approved</span></div><div class="l5bar"><i style="width:${beats.length?beats.filter(b=>ok.has(b.i)).length/beats.length*100:0}%"></i></div>`+
    (planned?'':'<p class="l5prog" style="margin-top:0">The edit is not planned yet: one card per line. Visuals show once Claude plans them.</p>')+
    `<div class="l5cards">${beats.map(b=>{const n=ncm(b),y=ok.has(b.i),cur=now>=b.start&&now<b.end;
      const vc=(b.visuals||[]).map(x=>`<span class="vc"><b>${esc(x.kind)}</b> ${esc(x.what||'')}</span>`).join('')||(planned?'<span class="vc q">Just talking</span>':'');
      return `<div class="l5c${cur?' cur':''}" data-b="${b.i}" data-t="${b.start}"><div class="im" data-im="${b.i}"${stills[sbFor+':'+b.i]?` style="background-image:url(${stills[sbFor+':'+b.i]})"`:''}></div><div class="bt"><div class="bm"><span>${b.i+1}</span>${fmt(b.start)} · ${(b.end-b.start).toFixed(1)}s</div><div class="bl">${esc(b.text)}</div>${vc?`<div class="vcs">${vc}</div>`:''}
<div class="ba"><button class="ok${y?' y':''}" data-ok="${b.i}">${I.ok}${y?'Approved':'Approve'}</button><button class="cm${n?' y':''}" data-cm="${b.i}">${I.cm}${n||'Comment'}</button></div></div></div>`}).join('')}</div>`+
    (beats.length?`<div class="l5foot"><button class="l5btn go" data-okall${beats.every(b=>ok.has(b.i))?' disabled':''}>${beats.every(b=>ok.has(b.i))?'All '+beats.length+' beats approved':'Approve all '+beats.length+' beats'}</button><small>Comments are notes at that beat. Claude sees them, and the beats you approved, when you submit.</small></div>`:'');
  sb._beats=beats;
  if(sbH!==h){const top=(sb.querySelector('.l5cards')||{}).scrollTop;sbH=h;sb.innerHTML=h;const c=sb.querySelector('.l5cards');if(c&&top)c.scrollTop=top}
  shoot(beats);
}
// a still per beat, from the draft's own video: a hidden copy seeks to each beat's middle and draws it small
function shoot(beats){const src=v.currentSrc||v.src;if(!src||grab&&grab.src===src&&grab.busy)return;
  const todo=beats.filter(b=>!stills[sbFor+':'+b.i]);if(!todo.length)return;
  const g=grab&&grab.src===src?grab:(grab={src,el:Object.assign(document.createElement('video'),{muted:true,preload:'auto',src}),busy:false});
  const cv=document.createElement('canvas');cv.width=108;cv.height=192;const cx=cv.getContext('2d'),forK=sbFor;g.busy=true;
  (async()=>{for(const b of todo){if(sbFor!==forK)break;
    await new Promise(r=>{const done=()=>{g.el.removeEventListener('seeked',done);r()};g.el.addEventListener('seeked',done);g.el.currentTime=Math.min((b.start+b.end)/2,(g.el.duration||1e9)-.05);setTimeout(done,3000)});
    const w=g.el.videoWidth,hh=g.el.videoHeight;if(!w)continue;const s=Math.max(108/w,192/hh);cx.drawImage(g.el,(108-w*s)/2,(192-hh*s)/2,w*s,hh*s);
    try{stills[forK+':'+b.i]=cv.toDataURL('image/jpeg',.7)}catch(e){break}
    const el=sb.querySelector(`[data-im="${b.i}"]`);if(el)el.style.backgroundImage=`url(${stills[forK+':'+b.i]})`}
    g.busy=false;sbH=''})()}
sb.addEventListener('click',async e=>{const t=e.target.closest('button,[data-b]');if(!t)return;const beats=sb._beats||[];
  if(t.dataset.ok!=null){const i=+t.dataset.ok,y=(SB.ok||[]).includes(i);await fetch('/story/ok',{method:'POST',body:JSON.stringify({i,ok:!y})});return story(true)}
  if(t.dataset.okall!=null){for(const b of beats)if(!(SB.ok||[]).includes(b.i))await fetch('/story/ok',{method:'POST',body:JSON.stringify({i:b.i,ok:true})});return story(true)}
  if(t.dataset.cm!=null){const b=beats.find(x=>x.i===+t.dataset.cm);if(b){if(!noteOk())return toast('Notes are closed on this draft.');tab='notes';startNote(`Beat ${b.i+1}: `,b.start,b.end)}return}
  if(t.dataset.b!=null){v.pause();v.currentTime=+t.dataset.t+.02;render()}});
v.addEventListener('seeked',()=>{if(tool==='story')story(false)});
let lastB=-1;v.addEventListener('timeupdate',()=>{if(tool!=='story'||!sb._beats)return;const b=sb._beats.findIndex(x=>v.currentTime>=x.start&&v.currentTime<x.end);if(b!==lastB){lastB=b;sb.querySelectorAll('.l5c').forEach((el,i)=>el.classList.toggle('cur',i===b))}});
if(typeof S!=='undefined'&&S)render();
})();
