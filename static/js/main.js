/* Универсальное взаимодействие:Нравится/Собирать/Подписаться/Проверка покупок (fetch + CSRF) */

function getCookie(name) {
  const m = document.cookie.match('(^|;)\\s*' + name + '\\s*=\\s*([^;]+)');
  return m ? m.pop() : '';
}
function postJSON(url, data = {}) {
  return fetch(url, {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
      'X-CSRFToken': getCookie('csrftoken'),
    },
    body: JSON.stringify(data),
  }).then(r => r.json());
}

// Заменить системную кнопку выбора файла на русскую подпись
function setupFileUploads() {
  document.querySelectorAll('input[type=file]').forEach(input => {
    if (input.closest('.file-upload-wrap') || input.closest('.photo-pick')) return;
    const wrap = document.createElement('div');
    wrap.className = 'file-upload-wrap';
    input.parentNode.insertBefore(wrap, input);
    wrap.appendChild(input);

    const button = document.createElement('span');
    button.className = 'file-upload-button';
    button.textContent = 'Выбрать файл';
    wrap.appendChild(button);

    const name = document.createElement('span');
    name.className = 'file-upload-name';
    name.dataset.fileName = '';
    name.textContent = input.files && input.files.length ? input.files[0].name : 'Файл не выбран';
    wrap.appendChild(name);
  });
}
if (document.readyState === 'loading') {
  document.addEventListener('DOMContentLoaded', setupFileUploads);
} else {
  setupFileUploads();
}

document.addEventListener('click', e => {
  // Нравиться
  const likeBtn = e.target.closest('[data-like-url]');
  if (likeBtn) {
    postJSON(likeBtn.dataset.likeUrl).then(d => {
      likeBtn.classList.toggle('on', d.liked);
      const c = likeBtn.querySelector('.count');
      if (c) c.textContent = d.count;
    });
  }
  // собирать
  const favBtn = e.target.closest('[data-fav-url]');
  if (favBtn) {
    postJSON(favBtn.dataset.favUrl).then(d => {
      favBtn.classList.toggle('on', d.favorited);
      const c = favBtn.querySelector('.count');
      if (c) c.textContent = d.count;
    });
  }
  // сосредоточиться на
  const followBtn = e.target.closest('[data-follow-url]');
  if (followBtn) {
    postJSON(followBtn.dataset.followUrl).then(d => {
      followBtn.classList.toggle('on', d.followed);
      followBtn.textContent = d.followed ? 'Уже подписан' : '+ сосредоточиться на';
      const c = document.querySelector('[data-followers]');
      if (c) c.textContent = d.followers;
    });
  }
});

// Галочки списка покупок и имя выбранного файла
document.addEventListener('change', e => {
  const box = e.target.closest('[data-toggle-url]');
  if (box) {
    fetch(box.dataset.toggleUrl, {
      method: 'POST',
      headers: { 'X-CSRFToken': getCookie('csrftoken') },
    }).then(() => box.closest('.shop-item').classList.toggle('bought', box.checked));
  }
  if (e.target instanceof HTMLInputElement && e.target.type === 'file') {
    const wrap = e.target.closest('.file-upload-wrap');
    const name = wrap && wrap.querySelector('.file-upload-name');
    if (name) {
      name.textContent = e.target.files.length ? e.target.files[0].name : 'Файл не выбран';
    }
  }
});

// Динамически добавлять строки в набор форм:Клонируйте последнюю строку и перенумеруйте ее, чтобы префикс набора форм Django был непрерывным.
document.addEventListener('click', e => {
  const addBtn = e.target.closest('[data-add-row]');
  if (!addBtn) return;
  const fieldset = addBtn.closest('fieldset.formset');
  const tbody = document.querySelector(addBtn.dataset.addRow);
  // Возьмите последнюю пустую строку в качестве шаблона
  const rows = Array.from(tbody.children);
  const tpl = rows[rows.length - 1];
  const clone = tpl.cloneNode(true);
  clone.querySelectorAll('input[type=text], input[type=number], textarea').forEach(i => {
    i.value = '';
  });
  clone.querySelectorAll('input[type=checkbox]').forEach(i => i.checked = false);
  clone.querySelectorAll('input[type=file]').forEach(i => i.value = '');
  clone.querySelectorAll('select').forEach(s => s.selectedIndex = 0);
  tbody.appendChild(clone);

  // Перенумеровать:form-X-field -> form-Номер строки — field (префикс может быть ing/step и т. д.)
  rows.push(clone);
  rows.forEach((row, idx) => {
    row.querySelectorAll('input, textarea, select').forEach(el => {
      const m = (el.name || '').match(/^(.+?)-(\d+)-(.+)$/);
      if (m) {
        el.name = `${m[1]}-${idx}-${m[3]}`;
        const idM = (el.id || '').match(/^(.+?)-(\d+)-(.+)$/);
        if (idM) el.id = `${idM[1]}-${idx}-${idM[3]}`;
      }
    });
    row.querySelectorAll('label[for]').forEach(l => {
      const m = l.getAttribute('for').match(/^(.+?)-(\d+)-(.+)$/);
      if (m) l.setAttribute('for', `${m[1]}-${idx}-${m[3]}`);
    });
  });

  if (fieldset) {
    const total = fieldset.querySelector('input[name$="-TOTAL_FORMS"]');
    if (total) total.value = rows.length;
  }
});
