(function () {
  const trackEvent = (name, params) => {
    if (typeof window.gtag === 'function') {
      window.gtag('event', name, params);
    }
  };

  const timers = new WeakMap();
  let lastMessage = '';

  function report(button, ok, customMsg) {
    const status = button.nextElementSibling;
    clearTimeout(timers.get(button));
    button.removeAttribute('data-copied');
    button.removeAttribute('data-failed');
    let message = customMsg || (ok ? 'Copied' : 'Copy failed');
    if (message === lastMessage) message += '\u00A0';
    lastMessage = message;
    if (status) status.textContent = '';
    void button.offsetWidth;
    button.setAttribute(ok ? 'data-copied' : 'data-failed', '');
    if (status) requestAnimationFrame(() => (status.textContent = message));
    timers.set(
      button,
      setTimeout(() => {
        button.removeAttribute('data-copied');
        button.removeAttribute('data-failed');
        if (status) status.textContent = '';
      }, 2200)
    );
  }

  async function copy(button, target) {
    const text = target.matches('input, textarea')
      ? target.value
      : target.innerText.trim();
    if (!text) return;

    trackEvent('copy_prompt', {
      episode_id: button.dataset.episodeId || '',
      episode_number: button.dataset.episodeNumber || '',
    });

    try {
      await navigator.clipboard.writeText(text);
      report(button, true, 'Copied');
    } catch {
      const range = document.createRange();
      range.selectNodeContents(target);
      const sel = window.getSelection();
      if (sel) {
        sel.removeAllRanges();
        sel.addRange(range);
      }
      report(button, false, 'Selected — Press Ctrl/Cmd+C');
    }
  }

  if ('CommandEvent' in window) {
    document.addEventListener(
      'command',
      (event) => {
        if (event.command === '--copy' && event.source && event.target) {
          copy(event.source, event.target);
        }
      },
      true
    );
  } else {
    document.addEventListener('click', (event) => {
      if (event.defaultPrevented) return;
      const button = event.target.closest('button[command="--copy"]');
      if (!button) return;
      const target = document.getElementById(button.getAttribute('commandfor'));
      if (target) copy(button, target);
    });
  }

  document.addEventListener('click', (event) => {
    const fileLink = event.target.closest('a.file-btn');
    if (fileLink) {
      trackEvent('practice_file_download', {
        episode_id: fileLink.dataset.episodeId || '',
        episode_number: fileLink.dataset.episodeNumber || '',
        file_name: fileLink.dataset.filename || '',
        file_extension: fileLink.dataset.ext || '',
      });
      return;
    }

    const watchLink = event.target.closest('a[data-track="watch_video"]');
    if (watchLink) {
      trackEvent('watch_video_click', {
        episode_id: watchLink.dataset.episodeId || '',
        episode_number: watchLink.dataset.episodeNumber || '',
      });
    }
  });
})();
