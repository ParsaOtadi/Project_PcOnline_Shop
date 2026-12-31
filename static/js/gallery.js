document.querySelectorAll('[data-gallery]').forEach((gallery) => {
  const thumbnails = [...gallery.querySelectorAll('[data-gallery-thumb]')];
  if (!thumbnails.length) return;
  const main = gallery.querySelector('[data-gallery-main]');
  const large = gallery.querySelector('[data-gallery-large]');
  const dialog = gallery.querySelector('[data-gallery-dialog]');
  const format = new Intl.NumberFormat('fa-IR');
  let index = 0;

  function show(nextIndex) {
    index = (nextIndex + thumbnails.length) % thumbnails.length;
    const active = thumbnails[index];
    const image = active.querySelector('img');
    main.src = large.src = image.src;
    main.alt = large.alt = image.alt;
    const count = `${format.format(index + 1)} / ${format.format(thumbnails.length)}`;
    gallery.querySelector('[data-gallery-counter]').textContent = count;
    gallery.querySelector('[data-gallery-dialog-counter]').textContent = count;
    thumbnails.forEach((button, i) => button.setAttribute('aria-pressed', String(i === index)));
  }

  thumbnails.forEach((button, i) => button.addEventListener('click', () => show(i)));
  gallery.querySelectorAll('[data-gallery-prev]').forEach((button) => button.addEventListener('click', () => show(index - 1)));
  gallery.querySelectorAll('[data-gallery-next]').forEach((button) => button.addEventListener('click', () => show(index + 1)));
  gallery.querySelectorAll('[data-gallery-open]').forEach((button) => button.addEventListener('click', () => dialog.showModal()));

  function isOutsideDialog(event) {
    const bounds = dialog.getBoundingClientRect();
    return event.clientX < bounds.left || event.clientX > bounds.right
      || event.clientY < bounds.top || event.clientY > bounds.bottom;
  }

  let startedOutside = false;
  dialog.addEventListener('pointerdown', (event) => {
    startedOutside = event.target === dialog && isOutsideDialog(event);
  });
  dialog.addEventListener('click', (event) => {
    if (startedOutside && event.target === dialog && isOutsideDialog(event)) dialog.close();
    startedOutside = false;
  });

  if (thumbnails.length > 1) {
    gallery.querySelectorAll('[data-gallery-stage]').forEach((stage) => {
      let start = null;
      let swiped = false;

      stage.addEventListener('pointerdown', (event) => {
        swiped = false;
        if (event.pointerType !== 'touch' || !event.isPrimary) {
          start = null;
          return;
        }
        start = { id: event.pointerId, x: event.clientX, y: event.clientY };
      });
      stage.addEventListener('pointercancel', () => { start = null; });
      stage.addEventListener('pointerup', (event) => {
        if (!start || start.id !== event.pointerId) return;
        const dx = event.clientX - start.x;
        const dy = event.clientY - start.y;
        start = null;
        if (Math.abs(dx) < 40 || Math.abs(dx) <= Math.abs(dy) * 1.25) return;
        swiped = true;
        show(index + (dx < 0 ? 1 : -1));
      });
      stage.addEventListener('click', (event) => {
        if (!swiped || event.detail === 0) return;
        event.preventDefault();
        event.stopImmediatePropagation();
        swiped = false;
      }, true);
    });
  }
  gallery.addEventListener('keydown', (event) => {
    if (event.key === 'ArrowLeft' || event.key === 'ArrowRight') {
      event.preventDefault();
      show(index + (event.key === 'ArrowLeft' ? 1 : -1));
    }
  });
  show(0);
});
