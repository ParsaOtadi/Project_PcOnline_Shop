document.querySelectorAll('[data-gallery]').forEach((gallery) => {
  const thumbnails = [...gallery.querySelectorAll('[data-gallery-thumb]')];
  if (!thumbnails.length) return;
  const main = gallery.querySelector('[data-gallery-main]');
  const large = gallery.querySelector('[data-gallery-large]');
  const dialog = gallery.querySelector('[data-gallery-dialog]');
  const credit = gallery.querySelector('[data-gallery-credit]');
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
    credit.textContent = active.dataset.credit;
    credit.hidden = !active.dataset.source;
    if (active.dataset.source) credit.href = active.dataset.source;
  }

  thumbnails.forEach((button, i) => button.addEventListener('click', () => show(i)));
  gallery.querySelectorAll('[data-gallery-prev]').forEach((button) => button.addEventListener('click', () => show(index - 1)));
  gallery.querySelectorAll('[data-gallery-next]').forEach((button) => button.addEventListener('click', () => show(index + 1)));
  gallery.querySelectorAll('[data-gallery-open]').forEach((button) => button.addEventListener('click', () => dialog.showModal()));
  gallery.querySelector('[data-gallery-close]').addEventListener('click', () => dialog.close());
  gallery.addEventListener('keydown', (event) => {
    if (event.key === 'ArrowLeft' || event.key === 'ArrowRight') {
      event.preventDefault();
      show(index + (event.key === 'ArrowLeft' ? 1 : -1));
    }
  });
  show(0);
});
