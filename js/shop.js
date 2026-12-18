// Слайдер с тремя товарами и резервная копия корзины в localStorage.
document.querySelectorAll('[data-slider]').forEach((slider) => {
  const slides = [...slider.querySelectorAll('[data-slide]')];
  if (!slides.length) return;
  let current = 0;
  const render = () => {
    slides.forEach((slide, i) => { slide.hidden = i !== current; });
    const count = slider.querySelector('[data-slide-count]');
    if (count) count.textContent = `${current + 1} / ${slides.length}`;
  };
  slider.querySelector('[data-slide-prev]')?.addEventListener('click', () => { current = (current + slides.length - 1) % slides.length; render(); });
  slider.querySelector('[data-slide-next]')?.addEventListener('click', () => { current = (current + 1) % slides.length; render(); });
  render();
});

// Перелистывание исходного изображения объекта и всех добавленных к нему фото.
document.querySelectorAll('[data-product-gallery]').forEach((gallery) => {
  const slides = [...gallery.querySelectorAll('[data-gallery-slide]')];
  if (slides.length < 2) return;
  let current = 0;
  const render = () => {
    slides.forEach((slide, i) => { slide.hidden = i !== current; });
    const counter = gallery.parentElement.querySelector('[data-gallery-count]');
    if (counter) counter.textContent = `${current + 1} из ${slides.length}`;
  };
  gallery.parentElement.querySelector('[data-gallery-prev]')?.addEventListener('click', () => {
    current = (current + slides.length - 1) % slides.length;
    render();
  });
  gallery.parentElement.querySelector('[data-gallery-next]')?.addEventListener('click', () => {
    current = (current + 1) % slides.length;
    render();
  });
  render();
});

const storageKey = 'webLab2Cart';
const readCart = () => { try { return JSON.parse(localStorage.getItem(storageKey) || '{}'); } catch { return {}; } };
const serverCart = document.querySelector('[data-cart-server]');
if (serverCart) {
  const snapshot = {};
  serverCart.querySelectorAll('[data-cart-row]').forEach((row) => { snapshot[row.dataset.productId] = Number(row.dataset.productQty); });
  localStorage.setItem(storageKey, JSON.stringify(snapshot));
}
document.querySelectorAll('[data-cart-product]').forEach((form) => {
  form.addEventListener('submit', () => {
    const cart = readCart();
    const id = form.dataset.cartProduct;
    const qty = Number(form.querySelector('[name="quantity"]')?.value || 1);
    cart[id] = (Number(cart[id]) || 0) + qty;
    localStorage.setItem(storageKey, JSON.stringify(cart));
  });
});
document.querySelectorAll('[data-cart-clear]').forEach((form) => {
  form.addEventListener('submit', () => localStorage.removeItem(storageKey));
});
