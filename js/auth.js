// Окно входа/регистрации (<dialog>) и отправка форм на сервер через fetch
const modal = document.getElementById('auth-modal');

function getCookie(name) {
  const row = document.cookie.split('; ').find((item) => item.startsWith(`${name}=`));
  return row ? decodeURIComponent(row.slice(name.length + 1)) : '';
}

if (modal) {
  const views = modal.querySelectorAll('[data-view]');
  const show = (name) => views.forEach((v) => { v.hidden = v.dataset.view !== name; });
  const open = (name = 'login') => { show(name); if (!modal.open) modal.showModal(); };

  document.querySelectorAll('[data-open-auth]').forEach((b) => b.addEventListener('click', () => open()));
  modal.querySelector('[data-close-auth]').addEventListener('click', () => modal.close());
  modal.addEventListener('click', (e) => { if (e.target === modal) modal.close(); }); // клик по фону
  modal.querySelectorAll('[data-show]').forEach((b) => b.addEventListener('click', () => show(b.dataset.show)));

  // страница открыта с ?login=1 (например, после перехода в закрытый раздел) -> сразу окно входа
  if (new URLSearchParams(location.search).has('login')) open();

  modal.querySelectorAll('[data-auth-form]').forEach((form) => {
    form.addEventListener('submit', async (e) => {
      e.preventDefault();
      const box = form.querySelector('[data-errors]');
      const btn = form.querySelector('button[type="submit"]');
      box.textContent = '';
      btn.classList.add('button_loading');
      try {
        const res = await fetch(form.action, {
          method: 'POST',
          credentials: 'same-origin',
          headers: { 'X-CSRFToken': getCookie('csrftoken') },
          body: new FormData(form),
        });
        const data = await res.json();
        if (!data.ok) { box.textContent = data.errors.join(' '); return; }

        if (form.dataset.authForm === 'register') {
          // после регистрации автоматического входа нет: показываем окно входа
          form.reset();
          const note = modal.querySelector('[data-view="login"] [data-note]');
          note.textContent = data.message;
          note.hidden = false;
          modal.querySelector('#login-email').value = data.email;
          show('login');
        } else {
          const next = new URLSearchParams(location.search).get('next');
          location.href = next && next.startsWith('/') && !next.startsWith('//') ? next : location.pathname;
        }
      } catch (err) {
        box.textContent = 'Ошибка соединения с сервером. Попробуйте ещё раз.';
      } finally {
        btn.classList.remove('button_loading');
      }
    });
  });
}
