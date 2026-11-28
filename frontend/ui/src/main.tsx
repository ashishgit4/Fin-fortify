import React from 'react';
import { createRoot } from 'react-dom/client';
import { CrowdCanvas } from './components/ui/skiper-ui/skiper39';

const mount = document.getElementById('skiper39-root');
if (mount) {
  const root = createRoot(mount);
  const motion = window.matchMedia('(prefers-reduced-motion: reduce)');
  let visible = false;
  const sprite = new URL('vendor/skiper39/all-peeps.png', document.baseURI).href;
  const render = () => root.render(visible && !motion.matches ? <CrowdCanvas src={sprite} rows={15} cols={7} /> : null);
  const observer = new IntersectionObserver(([entry]) => {
    visible = entry.isIntersecting;
    render();
  }, { rootMargin: '100px' });
  observer.observe(mount);
  motion.addEventListener('change', render);
}
