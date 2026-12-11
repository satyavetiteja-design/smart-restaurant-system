const role = document.body.dataset.role;
const socket = io();
function toast(msg, cat) {
  const colors = {delay: 'danger', inventory: 'warning', ready: 'success', kitchen: 'primary', payment: 'success'};
  const el = document.createElement('div');
  el.className = `toast align-items-center text-bg-${colors[cat] || 'dark'} border-0 show`;
  el.innerHTML = `<div class="d-flex"><div class="toast-body">${msg.replace(/</g, '&lt;')}</div><button class="btn-close btn-close-white m-auto me-2" data-bs-dismiss="toast"></button></div>`;
  document.getElementById('toasts').appendChild(el);
  setTimeout(() => el.remove(), 6000);
}
socket.on('notification', d => { if (!d.role || d.role === role || role === 'admin') toast(d.message, d.category); });
let t;
socket.on('refresh', () => {
  if (document.body.hasAttribute('data-live')) { clearTimeout(t); t = setTimeout(() => location.reload(), 800); }
});
