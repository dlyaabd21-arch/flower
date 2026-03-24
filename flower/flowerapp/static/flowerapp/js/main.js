/* DURK Flower Shop — main.js */

document.addEventListener('DOMContentLoaded', () => {

  // ─── Filter dropdowns ────────────────────────────────────────────
  document.querySelectorAll('.filter-btn[data-target]').forEach(btn => {
    btn.addEventListener('click', e => {
      e.stopPropagation();
      const dropdown = document.getElementById(btn.dataset.target);
      if (!dropdown) return;
      const isOpen = dropdown.classList.contains('open');
      // close all
      document.querySelectorAll('.filter-dropdown.open').forEach(d => d.classList.remove('open'));
      document.querySelectorAll('.filter-btn.active').forEach(b => {
        if (b.dataset.target) b.classList.remove('active');
      });
      if (!isOpen) {
        dropdown.classList.add('open');
        btn.classList.add('active');
      }
    });
  });

  document.addEventListener('click', () => {
    document.querySelectorAll('.filter-dropdown.open').forEach(d => d.classList.remove('open'));
    document.querySelectorAll('.filter-btn[data-target].active').forEach(b => b.classList.remove('active'));
  });

  document.querySelectorAll('.filter-dropdown').forEach(d => {
    d.addEventListener('click', e => e.stopPropagation());
  });

  // ─── Sort links ──────────────────────────────────────────────────
  document.querySelectorAll('[data-sort]').forEach(el => {
    el.addEventListener('click', () => {
      const url = new URL(window.location.href);
      url.searchParams.set('sort', el.dataset.sort);
      window.location.href = url.toString();
    });
  });

  // ─── Card gallery ────────────────────────────────────────────────
  document.querySelectorAll('.bouquet-card').forEach(card => {
    const images = card.querySelectorAll('.card-gallery img');
    const dots   = card.querySelectorAll('.card-dot');
    if (images.length <= 1) return;

    let current = 0;

    function showImage(idx) {
      images[current].classList.remove('active');
      dots[current]?.classList.remove('active');
      current = (idx + images.length) % images.length;
      images[current].classList.add('active');
      dots[current]?.classList.add('active');
    }

    card.querySelector('.card-prev')?.addEventListener('click', e => {
      e.preventDefault(); e.stopPropagation(); showImage(current - 1);
    });
    card.querySelector('.card-next')?.addEventListener('click', e => {
      e.preventDefault(); e.stopPropagation(); showImage(current + 1);
    });
    dots.forEach((dot, i) => {
      dot.addEventListener('click', e => {
        e.preventDefault(); e.stopPropagation(); showImage(i);
      });
    });
  });

  // ─── Detail gallery thumbs ───────────────────────────────────────
  const mainImg = document.getElementById('detailMainImg');
  document.querySelectorAll('.detail-thumb').forEach(thumb => {
    thumb.addEventListener('click', () => {
      if (!mainImg) return;
      mainImg.src = thumb.src;
      document.querySelectorAll('.detail-thumb').forEach(t => t.classList.remove('active'));
      thumb.classList.add('active');
    });
  });

  // ─── Add to cart (AJAX) ──────────────────────────────────────────
  document.querySelectorAll('.add-btn[data-bouquet]').forEach(btn => {
    btn.addEventListener('click', async e => {
      e.preventDefault();
      e.stopPropagation();
      const id = btn.dataset.bouquet;
      try {
        const resp = await fetch(`/cart/add/${id}/`, {
          method: 'POST',
          headers: { 'X-CSRFToken': getCookie('csrftoken') },
        });
        const data = await resp.json();
        if (data.success) {
          showToast('Добавлено в корзину ✓');
          document.querySelectorAll('.cart-count').forEach(el => {
            el.textContent = data.cart_count;
          });
        } else {
          showToast(data.error || 'Войдите, чтобы добавить в корзину', true);
        }
      } catch {
        showToast('Ошибка соединения', true);
      }
    });
  });

  // ─── Favourite button toggle ─────────────────────────────────────
  document.querySelectorAll('.fav-btn').forEach(btn => {
    btn.addEventListener('click', e => {
      e.stopPropagation();
      const active = btn.classList.toggle('fav-active');
      btn.textContent = active ? '♥' : '♡';
      btn.style.color  = active ? 'var(--pink)' : '';
      btn.style.background = active ? 'rgba(224,90,138,0.3)' : '';
    });
  });

});

// ─── Toast ───────────────────────────────────────────────────────
function showToast(msg, isError = false) {
  let toast = document.getElementById('globalToast');
  if (!toast) {
    toast = document.createElement('div');
    toast.id = 'globalToast';
    toast.className = 'toast';
    document.body.appendChild(toast);
  }
  toast.style.borderColor = isError ? 'rgba(239,68,68,0.4)' : 'var(--border)';
  toast.innerHTML = `<span class="check">${isError ? '✕' : '✓'}</span> ${msg}`;
  toast.querySelector('.check').style.color = isError ? '#f87171' : '#4ade80';
  toast.classList.add('show');
  clearTimeout(toast._timer);
  toast._timer = setTimeout(() => toast.classList.remove('show'), 3000);
}

// ─── CSRF ────────────────────────────────────────────────────────
function getCookie(name) {
  let v = null;
  if (document.cookie) {
    document.cookie.split(';').forEach(c => {
      c = c.trim();
      if (c.startsWith(name + '=')) v = decodeURIComponent(c.slice(name.length + 1));
    });
  }
  return v;
}

// ─── Profile dropdown ────────────────────────────────────────────
function toggleProfileMenu() {
  const dd = document.getElementById('profileDropdown');
  if (!dd) return;
  dd.classList.toggle('open');
}

// Attach click to profile button after DOM ready
(function() {
  function initProfile() {
    const btn = document.getElementById('profileBtn');
    const dd  = document.getElementById('profileDropdown');
    if (btn && dd) {
      btn.addEventListener('click', function(e) {
        e.stopPropagation();
        dd.classList.toggle('open');
      });
    }
    // Close on outside click
    document.addEventListener('click', function(e) {
      const wrap = document.getElementById('profileMenuWrap');
      if (dd && wrap && !wrap.contains(e.target)) {
        dd.classList.remove('open');
      }
    });
  }
  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', initProfile);
  } else {
    initProfile();
  }
})();
