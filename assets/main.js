(() => {
  'use strict';

  const root = document.documentElement;
  const languageButton = document.querySelector('[data-language-toggle]');
  const themeButton = document.querySelector('[data-theme-toggle]');
  const menuButton = document.querySelector('[data-menu-toggle]');
  const mobileNav = document.getElementById('mobile-nav');
  const themeColor = document.querySelector('meta[name="theme-color"]');
  let language = 'en';

  const savePreference = (key, value) => {
    try { localStorage.setItem(key, value); } catch { /* Storage is optional. */ }
  };

  const trackEvent = (name, data) => {
    try {
      if (window.umami && typeof window.umami.track === 'function') window.umami.track(name, data);
    } catch { /* Analytics is optional. */ }
  };

  function updateControls() {
    const chinese = language === 'zh';
    const dark = root.dataset.theme === 'dark';
    if (languageButton) {
      languageButton.setAttribute('aria-label', chinese ? 'Switch to English' : '切换到中文');
    }
    if (themeButton) {
      themeButton.setAttribute('aria-label', chinese
        ? (dark ? '切换到浅色主题' : '切换到深色主题')
        : (dark ? 'Switch to light theme' : 'Switch to dark theme'));
      themeButton.setAttribute('aria-pressed', String(dark));
    }
    if (menuButton) {
      const expanded = menuButton.getAttribute('aria-expanded') === 'true';
      menuButton.setAttribute('aria-label', chinese
        ? (expanded ? '关闭导航' : '打开导航')
        : (expanded ? 'Close navigation' : 'Open navigation'));
    }
    if (themeColor) themeColor.content = dark ? '#1c1e21' : '#ffffff';
  }

  function setLanguage(nextLanguage) {
    language = nextLanguage === 'zh' ? 'zh' : 'en';
    root.lang = language === 'zh' ? 'zh-CN' : 'en';
    root.dataset.language = language;
    document.querySelectorAll('[data-en][data-zh]').forEach(element => {
      const value = element.dataset[language];
      if (element.tagName === 'META') element.content = value;
      else if (element.dataset.translateAttribute) element.setAttribute(element.dataset.translateAttribute, value);
      else element.textContent = value.replace(/\\n/g, '\n');
    });
    updateControls();
  }

  function closeMenu(returnFocus = false) {
    if (!mobileNav || !menuButton) return;
    mobileNav.hidden = true;
    menuButton.setAttribute('aria-expanded', 'false');
    updateControls();
    if (returnFocus) menuButton.focus();
  }

  try { language = localStorage.getItem('weijian-language') || 'en'; } catch { /* English is the default. */ }
  setLanguage(language);

  if (languageButton) {
    languageButton.addEventListener('click', () => {
      setLanguage(language === 'en' ? 'zh' : 'en');
      savePreference('weijian-language', language);
      trackEvent('language-toggle', { language });
    });
  }

  if (themeButton) {
    themeButton.addEventListener('click', () => {
      root.dataset.theme = root.dataset.theme === 'dark' ? 'light' : 'dark';
      savePreference('weijian-theme', root.dataset.theme);
      updateControls();
      trackEvent('theme-toggle', { theme: root.dataset.theme });
    });
  }

  const printButton = document.querySelector('[data-print]');
  if (printButton) {
    let collapsedDetails = [];
    window.addEventListener('beforeprint', () => {
      collapsedDetails = [...document.querySelectorAll('details:not([open])')];
      collapsedDetails.forEach(details => { details.open = true; });
    });
    window.addEventListener('afterprint', () => {
      collapsedDetails.forEach(details => { details.open = false; });
      collapsedDetails = [];
    });
    printButton.addEventListener('click', () => {
      trackEvent('print-cv', { language });
      window.print();
    });
  }

  window.matchMedia('(prefers-color-scheme: dark)').addEventListener('change', event => {
    try { if (localStorage.getItem('weijian-theme')) return; } catch { /* Follow system. */ }
    root.dataset.theme = event.matches ? 'dark' : 'light';
    updateControls();
  });

  if (menuButton && mobileNav) {
    menuButton.addEventListener('click', () => {
      const expanded = menuButton.getAttribute('aria-expanded') === 'true';
      mobileNav.hidden = expanded;
      menuButton.setAttribute('aria-expanded', String(!expanded));
      updateControls();
    });

    mobileNav.addEventListener('click', event => {
      if (event.target.closest('a')) closeMenu();
    });
    document.addEventListener('keydown', event => {
      if (event.key === 'Escape' && !mobileNav.hidden) closeMenu(true);
    });
    document.addEventListener('click', event => {
      if (!mobileNav.hidden && !event.target.closest('.site-header')) closeMenu();
    });
    window.matchMedia('(min-width: 761px)').addEventListener('change', event => {
      if (event.matches) closeMenu();
    });
  }

  // Track the section nearest the header, including short sections at page end.
  const sections = [...document.querySelectorAll('main > section[id]')];
  const links = [...document.querySelectorAll('.desktop-nav .nav-link')];
  if (sections.length && links.length) {
    let scrollScheduled = false;
    function updateActiveSection() {
      const nearBottom = window.scrollY + window.innerHeight >= document.documentElement.scrollHeight - 4;
      let active = sections[0];
      for (const section of sections) {
        if (section.getBoundingClientRect().top <= 170) active = section;
      }
      if (nearBottom) {
        // A short page may reach its end before the requested section reaches the header.
        const target = sections.find(section => '#' + section.id === window.location.hash);
        if (target && target.getBoundingClientRect().top >= 0) active = target;
        else if (window.scrollY > 0) active = sections[sections.length - 1];
      }
      for (const link of links) {
        if (link.hash === '#' + active.id) link.setAttribute('aria-current', 'location');
        else link.removeAttribute('aria-current');
      }
      scrollScheduled = false;
    }
    window.addEventListener('scroll', () => {
      if (!scrollScheduled) {
        requestAnimationFrame(updateActiveSection);
        scrollScheduled = true;
      }
    }, { passive: true });
    window.addEventListener('hashchange', updateActiveSection);
    window.addEventListener('resize', updateActiveSection);
    updateActiveSection();
  }

  document.addEventListener('click', event => {
    const anchor = event.target.closest('a[href]');
    if (!anchor) return;
    const rawHref = anchor.getAttribute('href') || '';
    if (!rawHref || rawHref.startsWith('#')) return;
    const sectionEl = anchor.closest('section[id], aside, header, footer');
    const section = sectionEl ? (sectionEl.id || sectionEl.tagName.toLowerCase()) : 'page';
    const card = anchor.closest('.project, .campus-item, .publication');
    const itemEl = card ? card.querySelector('.project-name, h3') : null;
    const item = itemEl ? (itemEl.dataset.en || itemEl.textContent).trim() : section;
    const labelNode = anchor.querySelector('[data-en]');
    const label = (
      anchor.dataset.en
      || (labelNode ? labelNode.dataset.en : '')
      || (anchor.classList.contains('project-image-link') ? 'Preview image' : '')
      || anchor.textContent
    ).replace(/\s+/g, ' ').trim();
    let kind = 'external';
    if (rawHref.startsWith('mailto:')) kind = 'email';
    else if (rawHref.startsWith('notes/')) kind = 'note';
    else if (/^(?:\.\.\/)?(?:life|index)\.html$/.test(rawHref)) kind = 'page';
    else if (/^(\.\.\/)?assets\//.test(rawHref)) kind = rawHref.endsWith('.pdf') ? 'pdf' : 'image';
    trackEvent('outbound-click', { kind, section, item, label, href: rawHref });
  });
})();
