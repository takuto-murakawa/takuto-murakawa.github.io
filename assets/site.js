(() => {
  const button = document.querySelector('[data-menu-toggle]');
  const nav = document.querySelector('[data-site-nav]');
  if (button && nav) {
    const close = () => { button.setAttribute('aria-expanded', 'false'); nav.classList.remove('is-open'); };
    button.addEventListener('click', () => {
      const open = button.getAttribute('aria-expanded') !== 'true';
      button.setAttribute('aria-expanded', String(open)); nav.classList.toggle('is-open', open);
    });
    document.addEventListener('keydown', e => { if (e.key === 'Escape') close(); });
    nav.querySelectorAll('a').forEach(link => link.addEventListener('click', close));
    document.addEventListener('click', e => { if (!nav.contains(e.target) && !button.contains(e.target)) close(); });
  }
})();


/* Ver.1.21 — Progressive enhancement; leave all text readable without JavaScript. */
(() => {
  const motion = window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)');
  if (motion && motion.matches) return;
  const selectors = [
    '.top-social', '.section-head', '.game-card', '.home-more', '.more-link',
    '.page-top', '.profile-intro>.panel', '.profile-section-heading',
    '.timeline-item', '.profile-roles .panel', '.profile-sns', '.personal-card',
    '.qualification-group', '.policy-thinking', '.principle-card',
    '.report-card', '.report-body .topic', '.report-body .committee-entry',
    '.contact-box', '.topic-card', '.panel:not(.profile-sns):not(.profile-intro .panel)'
  ];
  if ('IntersectionObserver' in window) {
    const nodes = [...new Set([...document.querySelectorAll(selectors.join(','))])];
    const observer = new IntersectionObserver((entries, ob) => {
      entries.forEach(entry => {
        if (!entry.isIntersecting) return;
        entry.target.classList.add('is-visible');
        ob.unobserve(entry.target);
      });
    }, {rootMargin: '0px 0px -22px 0px', threshold: 0.07});
    nodes.forEach((node, i) => {
      node.classList.add('reveal-item');
      node.style.setProperty('--reveal-delay', `${(i % 3) * 65}ms`);
      observer.observe(node);
    });
    document.body.classList.add('motion-ready');
  }
  const bar = document.querySelector('.site-scroll-progress');
  if (bar) {
    let queued = false;
    const update = () => {
      const maximum = document.documentElement.scrollHeight - window.innerHeight;
      const p = maximum > 0 ? Math.max(0, Math.min(1, window.scrollY / maximum)) : 0;
      bar.style.transform = `scaleX(${p})`;
      queued = false;
    };
    const queue = () => { if (!queued) { queued = true; requestAnimationFrame(update); } };
    window.addEventListener('scroll', queue, {passive: true});
    window.addEventListener('resize', queue, {passive: true});
    update();
  }
})();

/* Every topic has a single accessible DOM node, shared between views. */
(() => {
  const root=document.querySelector('.past-archive');
  if(!root)return;
  const find=s=>root.querySelector(s);
  const all=s=>Array.from(root.querySelectorAll(s));
  const panel={category:find('[data-past-category-panel]'),month:find('[data-past-month-panel]')};
  const tabs=all('[data-past-view]');
  const filters=all('[data-category-choice]');
  const groups=all('[data-category-group]');
  const questions=all('.past-question[data-question-id]');
  const periods=new Map(all('[data-month-list]').map(el=>[el.dataset.monthList,el]));
  const sections=new Map(all('[data-category-list]').map(el=>[el.dataset.categoryList,el]));
  const search=find('#questions-query');
  if(!search||!questions.length||!panel.category||!panel.month||
     questions.some(q=>!periods.has(q.dataset.meeting)||!sections.has(q.dataset.primaryCategory))) return;

  const normalize=s=>s.normalize('NFKC').toLowerCase().replaceAll('・','');
  const records=questions.map(el=>({
    el, primary:el.dataset.primaryCategory, tags:el.dataset.categories.split(' '),
    when:el.dataset.meeting, text:normalize(['.past-question-title','.past-qa','.past-question-date'].map(s=>el.querySelector(s).textContent).concat(el.dataset.terms||'').join(' '))
  }));
  let view='category', filter='all';
  const labelFor=id=>filters.find(el=>el.dataset.categoryChoice===id).querySelector('.past-category-name').textContent;
  const number=n=>n+'テーマ';
  function draw(){
    const words=normalize(search.value.trim()).split(/[\s、,]+/).filter(Boolean);
    let visible=0;
    const totals=new Map(),shown=new Map(),dates=new Map();
    const add=(map,key)=>map.set(key,(map.get(key)||0)+1);
    for(const q of records){
      const match=words.every(word=>q.text.includes(word));
      if(match){
        add(totals,'all');
        q.tags.forEach(tag=>add(totals,tag));
      }
      const show=match&&(view==='month'||filter==='all'||q.tags.includes(filter));
      const id=filter==='all'?q.primary:filter;
      const target=view==='category'&&show?sections.get(id):periods.get(q.when);
      if(show){visible++;add(shown,id);add(dates,q.when)}
      q.el.hidden=!show;
      target.appendChild(q.el);
    }
    for(const tab of tabs){
      const selected=tab.dataset.pastView===view;
      tab.setAttribute('aria-selected',String(selected));
      tab.classList.toggle('is-active',selected);
      tab.tabIndex=selected?0:-1;
    }
    panel.category.hidden=view!=='category';
    panel.month.hidden=view!=='month';
    for(const btn of filters){
      const key=btn.dataset.categoryChoice;
      btn.setAttribute('aria-pressed',String(key===filter));
      btn.classList.toggle('is-active',key===filter);
      btn.querySelector('.past-category-count').textContent=number(totals.get(key)||0);
    }
    for(const g of groups){
      const key=g.dataset.categoryGroup;
      g.hidden=!shown.has(key);
      g.querySelector('.past-category-group-head').hidden=filter!=='all';
      g.querySelector('.past-category-group-count').textContent=number(shown.get(key)||0);
    }
    find('[data-category-results-title]').textContent=filter==='all'?'分野別の質問一覧':labelFor(filter);
    find('[data-category-results-count]').textContent=number(visible);
    find('[data-month-count]').textContent=words.length?'検索結果　'+number(visible):'';
    for(const [key,list] of periods) list.closest('.past-period').hidden=!dates.has(key);
    all('[data-to-month]').forEach(a=>a.hidden=!dates.has(a.dataset.toMonth));
    all('.month-jumps div').forEach(row=>row.hidden=!row.querySelector('a:not([hidden])'));
    find('[data-reset-query]').hidden=!search.value;
    find('[data-none-found]').hidden=visible>0;
  }
  function reset(){search.value='';filter='all'}
  function linked(){
    let id;
    try{id=decodeURIComponent(location.hash.slice(1))}catch{return}
    const dest=document.getElementById(id);
    if(!dest||!root.contains(dest))return;
    if(id==='by-category'||id==='by-month'||id==='past-all-title'){
      reset();view=id==='by-month'?'month':'category';draw();
    } else if(id.startsWith('past-period-')){
      if(dest.closest('.past-period').hidden)reset();
      view='month';draw();
    } else if(id.startsWith('past-q-')&&dest.matches('details')){
      if(dest.hidden)reset();
      draw();dest.open=true;
    } else return;
    requestAnimationFrame(()=>dest.scrollIntoView({block:'start',behavior:'instant'}));
  }
  tabs.forEach((tab,i)=>{
    tab.addEventListener('click',()=>{view=tab.dataset.pastView;draw()});
    tab.addEventListener('keydown',e=>{
      if(!['ArrowLeft','ArrowRight','Home','End'].includes(e.key))return;
      e.preventDefault();
      const next=e.key==='Home'?0:e.key==='End'?tabs.length-1:(i+(e.key==='ArrowRight'?1:-1)+tabs.length)%tabs.length;
      tabs[next].focus();tabs[next].click();
    });
  });
  filters.forEach(f=>f.addEventListener('click',()=>{filter=f.dataset.categoryChoice;draw()}));
  search.addEventListener('input',draw);
  find('[data-reset-query]').addEventListener('click',()=>{search.value='';draw();search.focus()});
  find('[data-reset-all]').addEventListener('click',()=>{reset();draw();search.focus()});
  find('[data-past-switch]').hidden=false;
  find('[data-question-search]').hidden=false;
  window.addEventListener('hashchange',linked);
  document.addEventListener('click',e=>{
    const a=e.target.closest('a[href^="#"]');
    if(a&&a.hash&&a.hash===location.hash)linked();
  });
  draw();linked();
})();

/* Small fixed return-to-top button, only rendered on council pages. */
(() => {
  const control=document.querySelector('[data-back-to-top]');
  if(!control) return;
  const reduceMotion=window.matchMedia('(prefers-reduced-motion: reduce)');
  let queued=false;
  const update=()=>{control.hidden=window.scrollY<240;queued=false;};
  const onScroll=()=>{
    if(queued) return;
    queued=true;
    window.requestAnimationFrame(update);
  };
  window.addEventListener('scroll',onScroll,{passive:true});
  window.addEventListener('resize',onScroll,{passive:true});
  window.addEventListener('pageshow',update);
  control.addEventListener('click',()=>{
    window.scrollTo({top:0,behavior:reduceMotion.matches?'instant':'smooth'});
  });
  update();
})();
