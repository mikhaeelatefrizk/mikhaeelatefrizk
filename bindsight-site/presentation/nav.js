// Shared with the portfolio. Only a light/dark preference is passed between origins.
(() => {
  const root = document.documentElement;
  const page = document.currentScript.dataset.project;
  const theme = new URLSearchParams(location.search).get('theme');
  const valid = t => t === 'light' || t === 'dark';
  let preference = 'light';
  try { preference = localStorage.getItem('mr-theme'); } catch {}
  const applyTheme = (t, save) => {
    root.dataset.theme = t;
    const meta = document.querySelector('meta[name="theme-color"]');
    if (meta) meta.content = t === 'dark' ? '#2b2b2f' : '#f3f1ec';
    if (save) try { localStorage.setItem('mr-theme', t); } catch {}
  };
  applyTheme(valid(theme) ? theme : valid(preference) ? preference : 'light', valid(theme));
  root.classList.add('mw-frame');
  if (page === 'bindsight' && location.hash) root.classList.add('mw-deep');
  const start = () => {
    const container = document.getElementById('mw-navigation');
    const isB = page === 'bindsight';
    // WebKit's reduced Tab sequence needs explicit link stops, including
    // the plain navigation that remains when a portfolio stylesheet fails.
    if (isB) {
      const links = 'a.skip[href="#main"],.folio-actions a[href],.masthead a[href],.app-shell>.rail nav a[href],#mw-startup a[href]';
      for (const link of document.querySelectorAll(links)) {
        if (!link.hasAttribute('tabindex')) link.tabIndex = 0;
      }
    }
    if (!container || container.shadowRoot || root.classList.contains('mw-basic')) return;
    const shadow = container.attachShadow({ mode:'open' });
    const portfolio = 'https://mikhaeelwahba.vercel.app/';
    const menu = document.createElement('dialog');
    const style = document.createElement('link');
    style.rel = 'stylesheet'; style.href = '/folio/navigation.css';
    // Keep a single set of direct links usable even if the stylesheet stalls.
    const fallback = document.createElement('style');
    fallback.textContent='.index-num,.rail-brand span,.theme-switch svg{display:none}'+
      '.spine,.rail-links{display:flex;flex-wrap:wrap;align-items:center;gap:.65rem 1rem}'+
      '.spine{margin:1rem auto;padding:.75rem;border:1px solid currentColor}'+
      'a,button{color:inherit;min-height:44px;display:inline-flex;align-items:center;overflow-wrap:anywhere}'+
      'button{background:transparent;border:1px solid currentColor}';
    const desktop = matchMedia('(min-width: 64rem)');
    const linkIcon = '<svg class="mw-link-icon" aria-hidden="true" width="15" height="15" viewBox="0 0 16 16" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"><path d="M3 13 13 3M4 3h9v9"/></svg>';
    const brand = isB ? 'Bindsight' : 'Evidarium';
    const arabic = () => !isB && root.lang === 'ar';
    const phrase = (en, ar) => arabic() ? ar : en;
    function destinations() {
      const lang = arabic() ? 'ar' : 'en';
      return isB ? [
        ['#structures','Structure explorer'],['#evidence','The evidence'],
        ['#methods','Methods & sources'],['#run','Run locally']
      ] : [
        ['/?lang='+lang,phrase('Overview','نظرة عامة')],
        ['/screening/public-papers?lang='+lang,phrase('Screening demo','تجربة الفرز')],
        ['/screening/team?lang='+lang,phrase('Team screening','فرز الفريق')],
        ['/account?lang='+lang,phrase('Account','الحساب')],
        [lang === 'ar' ? '/guide-ar.html' : '/guide.html',phrase('Research guide','دليل الباحث')]
      ];
    }
    function update(){
      const section = location.hash.split('/')[0];
      // Match the published viewer's fallback for old bookmarks.
      const active = destinations().some(([target])=>target===section) ? section : '#structures';
      for (const a of shadow.querySelectorAll('nav a')) {
        if (isB ? a.hash === active : a.pathname === location.pathname)
          a.setAttribute('aria-current',isB?'location':'page');
        else a.removeAttribute('aria-current');
      }
      const t=root.dataset.theme;
      const dark = t === 'dark';
      if(!isB)for(const a of shadow.querySelectorAll('nav a')){
        const next=new URL(a.href);next.searchParams.set('theme',t);a.href=next.href;
      }
      for(const a of shadow.querySelectorAll('[data-return]')) a.href=portfolio+'?theme='+t+'#projects';
      for(const a of shadow.querySelectorAll('.account-link')) a.href='https://evidarium.mikhaeelatef.chatgpt.site/account?lang=en&theme='+t+'&from=bindsight';
      for(const b of shadow.querySelectorAll('.theme-switch')){
        b.querySelector('span').textContent = dark ? phrase('Dark','داكن') : phrase('Light','فاتح');
        b.title = dark ? phrase('Dark theme. Switch to light theme','داكن. بدّل إلى المظهر الفاتح') : phrase('Light theme. Switch to dark theme','فاتح. بدّل إلى المظهر الداكن');
        b.setAttribute('aria-label', b.title);
        b.dataset.theme=t;
      }
    }
    // The upstream viewer treats every fragment as a section name. A plain
    // #main navigation would reset the current view to the first section.
    function workspace(top=false){
      const main=document.getElementById('main');
      if(!main)return;
      main.focus({preventScroll:true});
      if(top)window.scrollTo({top:0,behavior:'instant'});
      else main.scrollIntoView({block:'start',behavior:'instant'});
    }
    let fromCover = null;
    let viewerURL = new URL(location.href);
    function followSection(event){
      if(event.defaultPrevented || event.button || event.metaKey || event.shiftKey || event.ctrlKey || event.altKey)return;
      if (!location.hash) fromCover = event.currentTarget;
      // Include same-section clicks, which do not emit a hashchange.
      requestAnimationFrame(()=>workspace(true));
    }
    if(isB){
      // Rotation can shrink an open index without a new focus event. Text
      // zoom can also reflow earlier links without resizing the viewport.
      let pending = false;
      function revealFocus() {
        pending = false;
        const item = shadow.activeElement;
        const pane = item?.closest('dialog[open], .spine');
        if (!pane || !item.getClientRects().length) return;
        const box = pane.getBoundingClientRect();
        const link = item.getBoundingClientRect();
        // Reserve the 2px outline, its 5px offset and a small margin for
        // fractional layout positions when the browser rounds scrolling.
        const pad = 9;
        const top = Math.max(0, box.top) + pad;
        const bottom = Math.min(innerHeight, box.bottom) - pad;
        if (link.top < top || link.height > bottom - top) {
          pane.scrollTop += Math.floor(link.top - top);
        } else if (link.bottom > bottom) {
          pane.scrollTop += Math.ceil(link.bottom - bottom);
        }
      }
      function scheduleReveal() {
        if (pending || !shadow.activeElement) return;
        pending = true;
        requestAnimationFrame(revealFocus);
      }
      // Limit observation to the focused pane. Never refocus a stale link,
      // scroll the document, or react to a user's own scrolling.
      // A resize callback runs after layout. Adjust scroll before paint on
      // that same frame, including intermediate font or orientation changes.
      const observer = typeof ResizeObserver === 'function' ? new ResizeObserver(revealFocus) : null;
      shadow.addEventListener('focusout', () => observer?.disconnect());
      shadow.addEventListener('focusin', event => {
        const pane = event.target.closest('dialog[open], .spine');
        if (!pane) return;
        if (observer) {
          observer.disconnect();
          observer.observe(pane);
          // Include padding changes when text size grows but the visible
          // link uses viewport units and its own content box stays fixed.
          for (const child of pane.children) observer.observe(child, {box:'border-box'});
          observer.observe(event.target, {box:'border-box'});
        }
        scheduleReveal();
      });
      addEventListener('resize', scheduleReveal);
      // Safari may render the decorative arrow as a blue emoji. Keep the
      // anchor, its listeners and any visible link text intact.
      const template = document.createElement('template');
      template.innerHTML = linkIcon;
      for(const link of document.querySelectorAll('a')){
        const tail = link.lastChild;
        if(!tail) continue;
        if(tail.nodeType===Node.TEXT_NODE && tail.data.endsWith(' ↗')){
          tail.deleteData(tail.length-1, 1);
          link.append(template.content.cloneNode(true));
        }else if(tail.nodeType===Node.ELEMENT_NODE && tail.matches('span[aria-hidden="true"], b[aria-hidden="true"]') && tail.textContent==='↗'){
          tail.replaceChildren(template.content.cloneNode(true));
        }
      }
      // A theme change replaces only the current history entry. When Back or
      // Forward crosses two different queries the browser sends popstate but
      // no hashchange, even if the fragment changed. Notify the existing
      // fragment listeners once. Leave same-query navigation to the browser.
      addEventListener('popstate', () => {
        const previous = viewerURL;
        viewerURL = new URL(location.href);
        if (previous.search === viewerURL.search) return;
        const explicit = viewerURL.searchParams.get('theme');
        if (valid(explicit) && explicit !== root.dataset.theme) {
          // A historical link should not overwrite the user's saved preference.
          applyTheme(explicit, false);
          update();
        }
        if (previous.hash !== viewerURL.hash) {
          dispatchEvent(new HashChangeEvent('hashchange', {
            oldURL: previous.href, newURL: viewerURL.href
          }));
        }
      });
      addEventListener('hashchange', event => {
        viewerURL = new URL(location.href);
        // A history traversal may leave the mobile index open on a page
        // different from the one that launched it. Close it before focusing.
        if (menu.open) menu.close();
        const link = fromCover;
        if (!link) return;
        const previous = new URL(event.oldURL).hash;
        const next = new URL(event.newURL).hash;
        // Keep the launching link across repeated Back and Forward trips.
        // Never steal focus on unrelated, in-page fragment changes.
        if (next && (previous || next !== link.hash)) return;
        requestAnimationFrame(() => {
          if (!link.isConnected || location.hash !== next || menu.open) return;
          if (next) {
            workspace(true);
            return;
          }
          // The compact link lives inside a closed dialog. Focus its opener
          // or the corresponding rail link if the layout changed meanwhile.
          if (link.getRootNode() === shadow) {
            const rail = [...shadow.querySelectorAll('.spine nav a')].find(a => a.hash === link.hash);
            (rail?.getClientRects().length ? rail : shadow.getElementById('open'))?.focus();
            return;
          }
          if (link.getClientRects().length === 0) return;
          link.focus({preventScroll:true});
          const rect = link.getBoundingClientRect();
          const bar = shadow.querySelector('.topbar')?.getBoundingClientRect();
          if (rect.bottom > innerHeight || rect.top < (bar?.bottom || 0)) {
            link.scrollIntoView({block:'center',behavior:'instant'});
          }
        });
      });
      const skip=document.querySelector('a.skip[href="#main"]');
      if(skip)skip.addEventListener('click',event=>{
        if(event.button || event.metaKey || event.shiftKey || event.ctrlKey || event.altKey)return;
        event.preventDefault();
        workspace();
      });
      for(const link of document.querySelectorAll('.folio-actions a'))link.addEventListener('click',followSection);
      // Retry hides its alert as loading starts. Capture focus before the
      // viewer handles the click, and respect users who tab away meanwhile.
      const loadError=document.getElementById('load-error');
      if(loadError){
        let retry=null;
        loadError.addEventListener('click',event=>{
          const button=event.target.closest('button');
          retry=button===document.activeElement ? button : null;
        },true);
        loadError.addEventListener('focusout',()=>{if(!loadError.hidden)retry=null;});
        new MutationObserver(()=>{
          const button=retry;
          retry=null;
          if(!button || !loadError.hidden || menu.open)return;
          // Hiding a button can already have moved focus to the document.
          if(document.activeElement===button || document.activeElement===document.body)workspace();
        }).observe(loadError,{attributeFilter:['hidden']});
      }
      const list=document.getElementById('binder-list');
      const controls=document.querySelector('.molecule-controls');
      if(list && controls){
        const jump=document.createElement('button');
        jump.type='button';
        jump.className='mw-skip-list';
        jump.textContent='Skip collection and go to viewer controls';
        jump.onclick=()=>{
          const next=controls.querySelector('button:not([disabled])') || controls;
          if(next===controls)next.tabIndex=-1;
          next.focus({preventScroll:true});
          next.scrollIntoView({block:'center',behavior:'instant'});
        };
        list.before(jump);
      }
    }
    function layout(){
      const rail=shadow.querySelector('.spine');
      const bar=shadow.querySelector('.topbar');
      const basic=fallback.isConnected;
      const wide=basic || desktop.matches;
      const current=shadow.activeElement;
      const leaving=wide ? bar.contains(current) || menu.contains(current) : rail.contains(current);
      if(wide && menu.open)menu.close();
      // Choose visibility here so a media query cannot blur the old control
      // before we know which link or button to focus in the new layout.
      rail.style.display=wide ? (basic?'flex':'block') : 'none';
      bar.style.display=wide ? 'none' : 'flex';
      if(!leaving)return;
      const next=wide ? rail : bar;
      let target;
      if(current.matches('.theme-switch'))target=next.querySelector('.theme-switch');
      else if(current.matches('.rail-brand,.mobile-brand'))target=next.querySelector('[data-return]');
      else if(wide && current.matches('.back'))target=rail.querySelector('.back');
      else if(wide && current.matches('a')){
        target=[...rail.querySelectorAll('a')].find(link=>link.href===current.href);
      }
      // A dialog's Close control has no rail counterpart. Return to the
      // active section in that case, leaving the URL and selection alone.
      if(!target)target=wide
        ? rail.querySelector('nav [aria-current]') || rail.querySelector('nav a')
        : shadow.getElementById('open');
      target?.focus();
    }
    function draw(){
      const links=destinations().map(([href,label],i)=>'<a href="'+href+'"><span class="index-num" aria-hidden="true">0'+(i+1)+'</span>'+label+'</a>').join('');
      const nav='<nav class="rail-links" aria-label="'+phrase('Project sections','أقسام المشروع')+'">'+links+'</nav>';
      const themeSwitch='<button class="theme-switch" type="button" aria-label="Switch to dark theme"> <svg width="19" height="19" viewBox="0 0 24 24" class="sun" aria-hidden="true" fill="none" stroke="currentColor" stroke-width="1.65" stroke-linecap="round"><circle cx="12" cy="12" r="4.15"/><path d="M12 2v2M12 20v2M2 12h2M20 12h2M5 5l1.5 1.5M17.5 17.5 19 19M5 19l1.5-1.5M17.5 6.5 19 5"/></svg> <svg width="19" height="19" viewBox="0 0 24 24" class="moon" aria-hidden="true" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linejoin="round"><path d="M21 14A9.5 9.5 0 0 1 10 3 9.2 9.2 0 1 0 21 14Z"/></svg><span>Light</span></button>';
      const home='<a class="back" data-return href="'+portfolio+'#projects"><span aria-hidden="true">'+phrase('←','→')+'</span>'+phrase('All projects','كل المشاريع')+'</a>';
      const account=isB?'<a class="account-link" target="_blank" rel="noopener noreferrer" aria-label="Account &amp; feedback (optional, opens Evidarium in a new tab)">' + linkIcon.replace('currentColor','var(--gold)') + 'Account &amp; feedback</a>':'';
      const byline='<a data-return class="mobile-brand" lang="en" dir="ltr">Mikhaeel Wahba<span>.</span></a>';
      const panel=document.createElement('div');
      panel.innerHTML='<aside class="spine"><a data-return class="rail-brand" lang="en" dir="ltr">Mikhaeel Wahba<span>Cairo, Egypt</span></a>'+nav+home+account+themeSwitch+'</aside>'+
        '<div class="topbar">'+byline+'<div>'+themeSwitch+'<button class="index-button" id="open" aria-label="'+phrase('Open section index','افتح الفهرس')+'" aria-haspopup="dialog" aria-expanded="false" aria-controls="index"><span>'+phrase('Index','الفهرس')+'</span><svg width="20" height="20" viewBox="0 0 20 20" stroke="currentColor" stroke-width="1.4" aria-hidden="true"><path d="M2 5h16M2 10h16M2 15h16"/></svg></button></div></div>';
      menu.id='index'; menu.className='mobile-index';
      menu.setAttribute('aria-label',phrase('Section index','فهرس الأقسام'));
      menu.innerHTML='<div class="index-head">'+byline+'<button class="index-button" autofocus id="close">'+phrase('Close','إغلاق')+' <svg width="18" height="18" viewBox="0 0 20 20" fill="none" stroke="currentColor" stroke-width="1.5" aria-hidden="true"><path d="m4 4 12 12M16 4 4 16"/></svg></button></div><div class="index-page"><p class="micro">'+phrase('Contents','المحتويات')+' <span aria-hidden="true">/</span> '+brand+'</p>'+nav+home+account+'</div>';
      style.onload=()=>{
        if(!style.sheet?.cssRules.length)return;
        fallback.remove();
        layout();
      };
      // Keep the shared navigation usable before replaceChildren was available.
      shadow.textContent='';
      shadow.append(fallback,style,panel,menu);
      layout();
      const open=shadow.getElementById('open');
      open.onclick=()=>{
        // WebKit taps may leave focus on the page. Give the dialog a real
        // return target before it captures focus for Close and Escape.
        open.focus({preventScroll:true});
        menu.showModal(); menu.scrollTop=0; shadow.getElementById('close').focus({preventScroll:true});
        open.setAttribute('aria-expanded','true');
        root.classList.add('mw-index-open');
      };
      menu.onkeydown=event=>{
        if(event.key!=='Tab')return;
        const items=menu.querySelectorAll('a[href],button');
        const first=items[0],last=items[items.length-1];
        if(shadow.activeElement===(event.shiftKey?first:last)){
          event.preventDefault(); (event.shiftKey?last:first).focus();
        }
      };
      menu.onclose=()=>{
        // A close event can arrive after a new tap has reopened the dialog.
        if(menu.open)return;
        open.setAttribute('aria-expanded','false');
        root.classList.remove('mw-index-open');
      };
      shadow.getElementById('close').onclick=()=>menu.close();
      for(const a of shadow.querySelectorAll('a')){
        if(isB)a.tabIndex=0;
        a.addEventListener('click',e=>{
          if(e.metaKey||e.shiftKey||e.ctrlKey||e.altKey)return;
          if(menu.open)menu.close();
          if(isB && a.hash && !a.hasAttribute('data-return'))followSection(e);
        });
      }
      for(const b of shadow.querySelectorAll('.theme-switch')) b.onclick=()=>{
        root.classList.add('mw-changing');
        requestAnimationFrame(()=>requestAnimationFrame(()=>root.classList.remove('mw-changing')));
        applyTheme(root.dataset.theme==='light'?'dark':'light',true);
        const current=new URL(location.href);
        if(current.searchParams.has('theme')){
          current.searchParams.set('theme',root.dataset.theme);
          history.replaceState(history.state,'',current);
          viewerURL = current;
        }
        update();
      };
      update();
    }
    draw();
    root.classList.add('mw-ready');
    addEventListener('hashchange',update);
    addEventListener('pageshow',update);
    addEventListener('storage',e=>{if(e.key==='mr-theme' && valid(e.newValue)){applyTheme(e.newValue,false);update();}});
    desktop.addEventListener('change',layout);
    new MutationObserver(()=>{if(menu.open)menu.close();draw();}).observe(root,{attributes:true,attributeFilter:['lang']});
  };
  if (document.readyState === 'loading') addEventListener('DOMContentLoaded', start, {once:true});
  else start();
})();

// Portfolio behaviour shared by all project introductions and reading pages.
document.addEventListener('DOMContentLoaded', () => {
  const root=document.documentElement;
  const plate=document.querySelector('.mw-plate');
  const art=plate && plate.querySelector('.folio-art');
  const reduce=matchMedia('(prefers-reduced-motion: reduce)');
  const desktop=matchMedia('(min-width: 64rem)');
  const isRelay=plate && plate.dataset.edition === 'bindsight';
  const navHost=document.getElementById('mw-navigation');
  let meter=null;
  if (navHost) {
    meter=document.createElement('div');
    meter.className='mw-reading read-progress';
    meter.setAttribute('aria-hidden','true');
    document.body.append(meter);
  }

  // Keep project tools and first-party navigation separate from external links.
  const end=document.createElement('footer');
  end.className='mw-end';
  const sections=['about','journey','research','projects','contact'];
  const labels=['About','Journey','Research','Projects','Contact'];
  const arabic=['نبذة','المسيرة','البحث','المشاريع','التواصل'];
  function sync(){
    const rtl=root.lang==='ar';
    const lang=rtl?'ar':'en';
    if(end.getAttribute('lang')!==lang){
      end.lang=lang;end.dir=rtl?'rtl':'ltr';
      const list=document.createElement('nav');
      list.setAttribute('aria-label',rtl?'أقسام الموقع الشخصي':'Portfolio sections');
      const mark=document.createElement('a');
      mark.lang='en';mark.dir='ltr';mark.className='mw-signature';
      mark.textContent='Mikhaeel Wahba';
      mark.dataset.chapter='intro';
      for (const [i,id] of sections.entries()){
        const a=document.createElement('a');
        a.textContent=(rtl?arabic:labels)[i];a.dataset.chapter=id;
        list.append(a);
      }
      end.textContent='';
      end.append(mark,list);
    }
    const theme=root.dataset.theme==='dark'?'dark':'light';
    for (const a of end.querySelectorAll('[data-chapter]')) {
      if (isRelay) a.tabIndex=0;
      a.href='https://mikhaeelwahba.vercel.app/?theme='+theme+'#'+a.dataset.chapter;
    }
    for (const a of document.querySelectorAll('.mw-plate a[data-local-page]')){
      const next=new URL(a.href);next.searchParams.set('theme',theme);a.href=next.href;
    }
  }
  // Some public routes finish mounting after the initial HTML has loaded.
  // Keep this separate from React-owned containers and after the route.
  document.body.append(end);
  if (navHost && !isRelay) {
    new MutationObserver(() => {
      const main=document.querySelector('main');
      if (main && (end.compareDocumentPosition(main) & Node.DOCUMENT_POSITION_FOLLOWING)) {
        document.body.append(end);
      }
    }).observe(document.body,{childList:true});
  }
  sync();
  new MutationObserver(sync).observe(root,{attributes:true,attributeFilter:['lang','data-theme']});

  if (isRelay && window.CSS?.supports('selector(:focus-visible)')) {
    // These keyboard stops live in the document, outside the scrolling index.
    // A rotation or larger text can move them without another focus event.
    let link = null;
    function revealLink() {
      if (!link || link !== document.activeElement || !link.getClientRects().length ||
          !link.matches(':focus-visible') || root.classList.contains('mw-index-open')) return;
      const bar = navHost?.shadowRoot?.querySelector('.topbar');
      const top = (bar?.getBoundingClientRect().bottom || 0) + 9;
      const bottom = innerHeight - 9;
      const box = link.getBoundingClientRect();
      if (box.top < top || box.height > bottom - top) {
        window.scrollBy({top:Math.floor(box.top - top),behavior:'instant'});
      } else if (box.bottom > bottom) {
        window.scrollBy({top:Math.ceil(box.bottom - bottom),behavior:'instant'});
      }
    }
    const observer = typeof ResizeObserver === 'function' ? new ResizeObserver(revealLink) : null;
    function stopFollowing() {
      link = null;
      observer?.disconnect();
    }
    document.addEventListener('focusin', event => {
      const item = event.target;
      if (!item.matches('.mw-plate .folio-actions a, .mw-end a') || !item.matches(':focus-visible')) return;
      link = item;
      observer?.observe(item);
      observer?.observe(plate);
      observer?.observe(end);
      requestAnimationFrame(revealLink);
    });
    document.addEventListener('focusout', event => {
      if (event.target === link) stopFollowing();
    });
    addEventListener('resize', () => { if (link) requestAnimationFrame(revealLink); });
    // After the reader scrolls away, wait for another keyboard focus change.
    for (const type of ['wheel','pointerdown','touchstart']) {
      addEventListener(type, stopFollowing, {passive:true});
    }
    addEventListener('keydown', event => {
      if (link && ['PageUp','PageDown','Home','End','ArrowUp','ArrowDown',' '].includes(event.key)) {
        stopFollowing();
      }
    });
  }

  let pending=false;
  function refresh(){
    pending=false;
    const y=Math.max(window.scrollY,0);
    if(meter) meter.style.transform='scaleX('+Math.min(1,y/Math.max(1,root.scrollHeight-innerHeight))+')';
    if(!art)return;
    const h=plate.offsetHeight;
    if(!reduce.matches && desktop.matches && h && y<h*1.2){
      const p=Math.min(1,y/h);
      art.style.transform='translateY('+(p*8)+'%) scale('+(1+p*.062)+')';
    }else art.style.removeProperty('transform');
  }
  function plan(){if(!pending){pending=true;requestAnimationFrame(refresh)}}
  function destination(){
    if(isRelay) root.classList.toggle('mw-deep',!!location.hash);
    plan();
  }
  addEventListener('scroll',plan,{passive:true});
  addEventListener('resize',plan);
  addEventListener('pageshow',destination);
  addEventListener('hashchange',destination);
  if('ResizeObserver' in window)new ResizeObserver(plan).observe(document.body);
  reduce.addEventListener('change',plan);
  destination();
}, {once:true});
