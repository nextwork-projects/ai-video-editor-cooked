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
.rail .ritem:not(.rjob) i,.rnew i{width:42px;height:42px;border-radius:12px;color:#fff;position:relative;overflow:hidden;background:linear-gradient(170deg,var(--c1,#9CA3AF),var(--c2,#6B7280));
  box-shadow:inset 0 0 0 1px rgba(255,255,255,.16),inset 0 1px 0 rgba(255,255,255,.45),inset 0 -2px 4px rgba(0,0,0,.16),0 4px 10px -2px var(--c2,#0006),0 1px 2px rgba(0,0,0,.35)}
.rail .ritem:not(.rjob) i::after,.rnew i::after{content:"";position:absolute;inset:0 0 50% 0;border-radius:12px 12px 40% 40%/12px 12px 10px 10px;background:linear-gradient(rgba(255,255,255,.32),rgba(255,255,255,.04));pointer-events:none}
.rail .ritem:not(.rjob) i svg,.rnew i svg{position:relative;z-index:1;filter:drop-shadow(0 1px 1px rgba(0,0,0,.18))}
.rail .ritem:not(.rjob) i svg,.rnew i svg{width:27px;height:27px}
.rail .ritem{gap:6px}.rail .ritem.on:not(.rtool) i{outline:2px solid var(--acc);outline-offset:2px}
.rnew i{background:linear-gradient(170deg,#FFFFFF,#E9E7F2)!important;box-shadow:inset 0 0 0 1px rgba(255,255,255,.5),0 4px 10px -2px rgba(0,0,0,.5)}
[data-view=home]{--c1:#8EA5C8;--c2:#4F6B96}[data-view=videos]{--c1:#FF7AA2;--c2:#E0336B}[data-view=mystyle]{--c1:#C59BFF;--c2:#8A4DEB}[data-view=skills]{--c1:#FFD45E;--c2:#F08A1A}[data-view=settings]{--c1:#B9BCC6;--c2:#6E727E}#railupd{--c1:#5ED6EC;--c2:#1B88D2}
.ritem.rtool:hover i{filter:brightness(1.08) saturate(1.05);transform:translateY(-1px)}.ritem.rtool i{transition:transform .15s,filter .15s}
.ritem.rtool.on{color:var(--strong);font-weight:600}.ritem.rtool.on i{background:linear-gradient(160deg,var(--c1),var(--c2));outline:2px solid var(--acc);outline-offset:2px}
#railcut{--c1:#FF7A6B;--c2:#E2372B}#railsb{--c1:#8EA2FF;--c2:#4A5CF0}#railtext{--c1:#FF8BD0;--c2:#D83C93}#railcap{--c1:#FFD45E;--c2:#F0901A}
#railsnd{--c1:#5BE38C;--c2:#0E9F4D}#railmed{--c1:#5ED6EC;--c2:#1B88D2}#railinsp{--c1:#B8A8FF;--c2:#7A50EE}
#railtx{display:none!important}
/* the cards: each panel a rounded card on the page, with a gap around */
main{gap:12px;padding:0 12px 12px 0}
#tside,#pside,aside{border:1px solid var(--line)!important;border-radius:14px;background:var(--panel)}
#tside{width:350px}
aside{width:var(--sidew,400px)}
#rszside{display:none}
body.l5empty #pside{display:none!important}body.l5empty #railinsp.on i{outline:none}body.l5empty #railinsp.on{color:var(--muted);font-weight:500}
.rail .ritem:not(.rjob) i,.rail .ritem:not(.rjob).on i,.rail .ritem:not(.rjob):hover i{background:linear-gradient(170deg,var(--c1,#9CA3AF),var(--c2,#6B7280))!important}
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
aside #txtools [data-discard],aside #txtools [data-accall],aside #txtools [data-unack]{display:none}
body.l5cut aside #txtools [data-undo],body.l5cut aside #txtools [data-apply],body.l5cut aside #txtools>b{display:none}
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
.l5links{display:flex;gap:14px;margin-top:10px}.l5links button{color:var(--acc2);font-size:12.5px;font-weight:600}.l5links button:disabled{color:var(--quiet);cursor:default}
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

/* the premium finish: cards with a soft top light and depth, one refined purple, quieter chrome */
#tside,#pside,aside,.timeline{background:linear-gradient(180deg,color-mix(in srgb,var(--panel) 100%,#fff 2.5%),var(--panel) 120px)!important;box-shadow:inset 0 1px 0 rgba(255,255,255,.04),0 1px 2px rgba(0,0,0,.25),0 12px 32px -16px rgba(0,0,0,.45)}
:root[data-theme=light] #tside,:root[data-theme=light] #pside,:root[data-theme=light] aside,:root[data-theme=light] .timeline{box-shadow:0 1px 2px rgba(16,24,40,.06),0 8px 24px -12px rgba(16,24,40,.12)}
#tside .tsh{padding:16px 18px 12px}#tside .tsh b,#tsht{font-size:15px;letter-spacing:-.01em}
.l5s h4{letter-spacing:-.005em}
.l5btn{border-radius:10px;transition:background .15s,border-color .15s,box-shadow .15s}
.l5btn.go,#mexport{background:linear-gradient(180deg,#7B6CFF,#5E4EF0)!important;border-color:transparent!important;box-shadow:inset 0 1px 0 rgba(255,255,255,.25),0 1px 2px rgba(0,0,0,.3),0 6px 16px -6px rgba(107,92,246,.7)}
.l5btn.go:hover:not(:disabled),#mexport:hover{filter:brightness(1.07)}
.l5seg{border-radius:10px;padding:3px;box-shadow:inset 0 1px 2px rgba(0,0,0,.25)}
.l5seg button.on{box-shadow:0 1px 2px rgba(0,0,0,.35),inset 0 1px 0 rgba(255,255,255,.08)}
#ptabs{border-radius:10px;box-shadow:inset 0 1px 2px rgba(0,0,0,.2)}
#ptabs>button.on{box-shadow:0 1px 2px rgba(0,0,0,.35),inset 0 1px 0 rgba(255,255,255,.08)}
.l5c{transition:border-color .15s,background .15s}.l5c:hover{background:var(--raise)}
.l5c .im{box-shadow:inset 0 0 0 1px rgba(255,255,255,.08)}
.l5sty{background:linear-gradient(135deg,rgba(107,92,246,.16),rgba(107,92,246,.04));border:1px solid rgba(107,92,246,.22)}
.transport{backdrop-filter:blur(12px);box-shadow:inset 0 1px 0 rgba(255,255,255,.05),0 10px 28px -10px rgba(0,0,0,.6)}
#statusbox{background:transparent}
.player{box-shadow:0 0 0 1px rgba(255,255,255,.06),0 20px 50px -20px rgba(0,0,0,.7)}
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
// ---- the rail's app icons: glossy tiles with filled, two-tone drawings (Tella's icon set), one per tool
const ART={
 'rnew':'<path d="M12 6v12M6 12h12" stroke="#5E4EF0" stroke-width="2.8" stroke-linecap="round"/>',
 '[data-view=home]':'<path d="M4 11 12 4.5 20 11v8a1.5 1.5 0 0 1-1.5 1.5H15v-5.5H9v5.5H5.5A1.5 1.5 0 0 1 4 19z" fill="#fff"/><rect x="10.2" y="15" width="3.6" height="5.5" rx=".6" fill="var(--c2)"/>',
 '[data-view=videos]':'<rect x="3.5" y="5" width="17" height="14" rx="3.2" fill="#fff"/><path d="M10.3 9.2v5.6l4.6-2.8z" fill="var(--c2)"/>',
 '[data-view=mystyle]':'<path d="M12 4 3.5 8.5 12 13l8.5-4.5z" fill="#fff"/><path d="M3.5 12.2 12 16.7l8.5-4.5" stroke="#fff" stroke-width="2" stroke-linejoin="round" opacity=".75"/><path d="M3.5 15.7 12 20.2l8.5-4.5" stroke="#fff" stroke-width="2" stroke-linejoin="round" opacity=".5"/>',
 '[data-view=skills]':'<path d="M13.5 3 5.5 13.5h5.5l-1 7.5 8-10.5h-5.5z" fill="#fff"/>',
 '[data-view=settings]':'<circle cx="12" cy="12" r="7.2" fill="#fff"/><circle cx="12" cy="12" r="2.6" fill="var(--c2)"/><path d="M12 2.8v3M12 18.2v3M2.8 12h3M18.2 12h3M5.5 5.5l2.1 2.1M16.4 16.4l2.1 2.1M5.5 18.5l2.1-2.1M16.4 7.6l2.1-2.1" stroke="#fff" stroke-width="2.4" stroke-linecap="round"/>',
 'railupd':'<circle cx="12" cy="12" r="8" fill="#fff"/><path d="M12 16V8.5M8.8 11.5 12 8.3l3.2 3.2" stroke="var(--c2)" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"/>',
 railcut:'<circle cx="7.2" cy="17" r="3.1" fill="#fff"/><circle cx="16.8" cy="17" r="3.1" fill="#fff"/><circle cx="7.2" cy="17" r="1.3" fill="var(--c2)"/><circle cx="16.8" cy="17" r="1.3" fill="var(--c2)"/><path d="M9 14.6 17.2 3.6M15 14.6 6.8 3.6" stroke="#fff" stroke-width="2.2" stroke-linecap="round"/><circle cx="12" cy="9.6" r="1" fill="var(--c2)"/>',
 railsb:'<rect x="3.5" y="4" width="7.5" height="7" rx="1.8" fill="#fff"/><rect x="13" y="4" width="7.5" height="7" rx="1.8" fill="#fff" opacity=".55"/><rect x="3.5" y="13" width="7.5" height="7" rx="1.8" fill="#fff" opacity=".55"/><rect x="13" y="13" width="7.5" height="7" rx="1.8" fill="#fff" opacity=".55"/><path d="M6.4 6.2v2.6l2.2-1.3z" fill="var(--c2)"/>',
 railtext:'<rect x="3.5" y="3.5" width="17" height="17" rx="4" fill="#fff" opacity=".22"/><path d="M7 7.5h10M12 7.5v10" stroke="#fff" stroke-width="2.8" stroke-linecap="round"/><path d="M9.5 17.5h5" stroke="#fff" stroke-width="2" stroke-linecap="round"/>',
 railcap:'<path d="M4 6.5A2.5 2.5 0 0 1 6.5 4h11A2.5 2.5 0 0 1 20 6.5v7a2.5 2.5 0 0 1-2.5 2.5H11l-4.2 3.6V16H6.5A2.5 2.5 0 0 1 4 13.5z" fill="#fff"/><text x="12" y="13.4" text-anchor="middle" font-family="-apple-system,system-ui,sans-serif" font-size="7.4" font-weight="900" fill="var(--c2)">Hi!</text>',
 railsnd:'<rect x="3.6" y="10" width="2.2" height="4" rx="1.1" fill="#fff"/><rect x="7.2" y="7" width="2.2" height="10" rx="1.1" fill="#fff"/><rect x="10.8" y="3.8" width="2.2" height="16.4" rx="1.1" fill="#fff"/><rect x="14.4" y="6" width="2.2" height="12" rx="1.1" fill="#fff"/><rect x="18" y="9" width="2.2" height="6" rx="1.1" fill="#fff"/>',
 railmed:'<rect x="3.5" y="5" width="17" height="14" rx="3" fill="#fff"/><circle cx="8.6" cy="9.4" r="1.7" fill="#FFC53D"/><path d="M5 17.6l4.6-4.8 3 3 2.8-2.9 3.6 4.7z" fill="var(--c2)"/>',
 railinsp:'<rect x="4" y="5.5" width="16" height="2.4" rx="1.2" fill="#fff" opacity=".5"/><rect x="4" y="10.8" width="16" height="2.4" rx="1.2" fill="#fff" opacity=".5"/><rect x="4" y="16.1" width="16" height="2.4" rx="1.2" fill="#fff" opacity=".5"/><circle cx="15" cy="6.7" r="2.4" fill="#fff"/><circle cx="8.5" cy="12" r="2.4" fill="#fff"/><circle cx="13" cy="17.3" r="2.4" fill="#fff"/>'};
for(const[id,a] of Object.entries(ART)){const i=document.querySelector((id[0]==='['?'.rail .ritem'+id:id==='rnew'?'.rail .rnew':'#'+id)+' i');if(i)i.innerHTML=`<svg viewBox="0 0 24 24" fill="none" aria-hidden="true">${a}</svg>`}
rc.onclick=()=>openTool(tool==='cut'?null:'cut');rs.onclick=()=>openTool(tool==='story'?null:'story');

// ---- the tool card's two new bodies, and openTool knowing them
const tsd=$('tside');
const cb=document.createElement('div');cb.id='cutbody';cb.className='l5b';cb.hidden=true;
const sb=document.createElement('div');sb.id='sbbody';sb.className='l5b';sb.hidden=true;
tsd.append(cb,sb);
const o=openTool;
openTool=function(n){const r=o(n);document.body.classList.toggle('l5cut',n==='cut');cb.hidden=n!=='cut';sb.hidden=n!=='story';rc.classList.toggle('on',n==='cut');rs.classList.toggle('on',n==='story');
  if(n==='cut'){$('tsht').textContent='Cut';cut()}if(n==='story'){$('tsht').textContent='Storyboard';story(true)}return r};
$('tclose').addEventListener('click',()=>{document.body.classList.remove('l5cut');cb.hidden=sb.hidden=true;rc.classList.remove('on');rs.classList.remove('on')});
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
const push=e=>PEND.push(e);
// one panel action = one undo step: HIST gets what PEND was, so Cmd+Z (txUndo) and the panel's Undo put it all back
function act(fn){const was=PEND.slice();fn();if(JSON.stringify(was)===JSON.stringify(PEND))return;HIST.push({l5:was});txChanged();
  if(canPreview()&&!previewOn&&nChanges())togglePreview()}   // the cut plays the change at once, over the raw take
const u0=txUndo;txUndo=function(){const h=HIST[HIST.length-1];if(h&&h.l5){HIST.pop();PEND=h.l5;return txChanged()}return u0()};
const isMist=(e,ms)=>e.op!=='pause'&&ms.some(m=>m.a===e.a&&m.b===e.b),isFill=e=>e.op==='cut'&&e.a===e.b&&FILL.test(W[e.a].w);
function cut(){
  if(!S||!view)return;txWords();const ed=txEditable(),eo=edTxOk(),src=txSource();
  if(!src||!W.length){const h='<div class="l5s"><p>The cut shows here once the take has a transcript.</p></div>';if(cutH!==h){cutH=h;cb.innerHTML=h}return}
  const ms=mistakes(),nc=ms.filter(m=>m.cut).length,ps=pauses(),b=back(),fl=fillers(),pr=preset(),n=nChanges();
  const saved=ps.filter(p=>!b.has(p.k)).reduce((a,p)=>a+p.s,0);
  const kinds={};ms.forEach(m=>kinds[m.kind]=(kinds[m.kind]||0)+1);
  const said=Object.entries(kinds).map(([k,c])=>plural(c,(KIND[k]||k).toLowerCase())).join(' and ');
  const rows=ms.slice(0,5).map((m,i)=>`<div class="l5row" data-seek="${m.a}"><div><b>${esc(KIND[m.kind]||m.kind)}</b><em>${m.at!=null?fmt(m.at):''}</em><div class="w${m.cut?' x':''}">${esc(m.said)}</div></div>${ed?`<button data-mk="${i}">${m.cut?'Keep':'Cut'}</button>`:''}</div>`).join('');
  const ro=ed?'':eo?'<p>These change on the cut. Pick The cut at the top to change them.</p>':'<p>Read only on this draft.</p>';
  let h=`<section class="l5s"><h4>${I.mist}Mistakes</h4>`+(ms.length?`<p>${ms.length} found: ${esc(said)}. ${nc===ms.length?'All are cut.':nc?nc+' cut, '+(ms.length-nc)+' kept.':'All are kept.'} Review them in the script, or cut them all and review.</p>`+
      `<div class="l5two"><button class="l5btn go" data-review>Review</button><button class="l5btn" data-cutrev${ed?'':' disabled'}>Cut &amp; review</button></div>`+
      `<div style="margin-top:10px">${rows}${ms.length>5?`<div class="l5more">${ms.length-5} more in the script</div>`:''}</div>`+ro
    :'<p>No retakes or false starts found in this take.</p>')+`</section>`;
  const lead=W.findIndex(w=>!w.nt),lb=lead>=0&&W[lead].pz!=null&&b.has(lead);
  h+=`<section class="l5s"><h4>${I.buf}Buffers</h4>`+(lb?`<p>The video starts ${W[lead].pz} s before the first word. Remove it to start on the word.</p><button class="l5btn" data-buf${ed?'':' disabled'}>Remove buffers</button>`
      :'<p>The video starts and ends on a word. No buffers left.</p>')+`</section>`;
  h+=`<section class="l5s"><h4>${I.sil}Silences</h4>`+(ps.length?`<p>${plural(ps.length-[...b].filter(k=>ps.some(p=>p.k===k)).length,'pause')} cut short, ${saved.toFixed(1)} seconds saved. Natural keeps pauses up to ${SIL.natural} s, Fast up to ${SIL.fast} s, Faster cuts them all short.</p>`+
      `<div class="l5seg" role="group" aria-label="how short the pauses get">${Object.keys(SIL).map(k=>`<button data-sil="${k}"${pr===k?' class="on"':''}${ed?'':' disabled'}>${k[0].toUpperCase()+k.slice(1)}</button>`).join('')}</div>`+(ed?'':ro)
    :'<p>No long pauses in this take.</p>')+`</section>`;
  h+=`<section class="l5s"><h4>${I.fil}Filler words</h4>`+(fl.length?`<p>${plural(fl.length,'filler word')} found. Remove ${fl.length>1?'them':'it'} to save about ${fl.reduce((a,k)=>a+(W[k].e-W[k].s),0).toFixed(1)} seconds.</p><button class="l5btn" data-fill${ed||eo?'':' disabled'}>Remove ${plural(fl.length,'filler word')}</button>`
    :'<p>No filler words left in this video.</p>')+`</section>`;
  if(ed&&n)h+=`<div class="l5foot"><div class="l5two"><button class="l5btn" data-undo title="Cmd+Z">Undo</button><button class="l5btn go" data-apply>Save ${plural(n,'change')}</button></div><small>It already plays this way. Save keeps it.</small></div>`;
  else if(ed&&HIST.some(h=>h.l5))h+=`<div class="l5foot"><button class="l5btn" data-undo title="Cmd+Z">Undo</button></div>`;
  if(cutH!==h){cutH=h;cb.innerHTML=h;cb._ms=ms}else cb._ms=ms;
}
cb.addEventListener('click',e=>{const t=e.target.closest('button,[data-seek]');if(!t)return;const ms=cb._ms||[];
  if(t.dataset.mk!=null){e.stopPropagation();const m=ms[+t.dataset.mk];if(!m)return;return act(()=>push({op:m.cut?'restore':'cut',a:m.a,b:m.b}))}
  if(t.dataset.seek!=null){const k=+t.dataset.seek;seekWord(k);scriptTo(k);return}
  if(t.dataset.review!=null){const m=ms[0];if(m)scriptTo(m.a);return}
  if(t.dataset.cutall!=null)return act(()=>ms.filter(m=>!m.cut).forEach(m=>push({op:'cut',a:m.a,b:m.b})));
  if(t.dataset.cutrev!=null){act(()=>ms.filter(m=>!m.cut).forEach(m=>push({op:'cut',a:m.a,b:m.b})));const m=ms[0];if(m)scriptTo(m.a);return}
  if(t.dataset.keepall!=null)return act(()=>ms.filter(m=>m.cut).forEach(m=>push({op:'restore',a:m.a,b:m.b})));
  if(t.dataset.mreset!=null)return act(()=>{PEND=PEND.filter(e=>!isMist(e,ms))});
  if(t.dataset.sreset!=null){silPick=null;return act(()=>{PEND=PEND.filter(e=>e.op!=='pause')})}
  if(t.dataset.freset!=null)return act(()=>{PEND=PEND.filter(e=>!isFill(e))});
  if(t.dataset.undo!=null)return txUndo();
  if(t.dataset.buf!=null){const lead=W.findIndex(w=>!w.nt);return act(()=>{PEND=PEND.filter(x=>!(x.op==='pause'&&x.k===lead))})}
  if(t.dataset.sil!=null){silPick=t.dataset.sil;const thr=SIL[t.dataset.sil],ps=pauses(),lead=W.findIndex(w=>!w.nt);
    return act(()=>{PEND=PEND.filter(x=>x.op!=='pause'||x.k===lead);ps.forEach(p=>{if(p.k!==lead&&p.s<=thr)push({op:'pause',k:p.k})})})}
  if(t.dataset.fill!=null){const fl=fillers();if(!fl.length)return;
    if(txEditable())return act(()=>fl.forEach(k=>push({op:'cut',a:k,b:k})));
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
