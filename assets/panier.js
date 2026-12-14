/* EmbercastMinis : panier mémorisé dans le navigateur (localStorage), rien n'est envoyé au site. */
(() => {
  const K = 'ecm_panier';
  function lire() {
    try { const p = JSON.parse(localStorage.getItem(K)); return Array.isArray(p) ? p : []; }
    catch (e) { return []; }
  }
  function ecrire(p) {
    try { localStorage.setItem(K, JSON.stringify(p)); } catch (e) { /* stockage indisponible */ }
    maj();
  }
  function maj() {
    const n = lire().reduce((s, i) => s + (i.q || 0), 0);
    document.querySelectorAll('[data-nb-panier]').forEach(el => { el.textContent = n ? ' (' + n + ')' : ''; });
  }
  function ajouter(id, o, q) {
    const p = lire();
    const x = p.find(i => i.id === id && i.o === o);
    if (x) x.q = Math.min(99, x.q + q); else p.push({ id, o, q });
    ecrire(p);
  }
  window.ECMPanier = { lire, ecrire, ajouter, maj };
  function init() {
    maj();
    document.querySelectorAll('form.ajout').forEach(f => f.addEventListener('submit', ev => {
      ev.preventDefault();
      const o = (f.querySelector('input[name=opt]:checked') || {}).value || 'separe';
      const q = Math.max(1, Math.min(99, parseInt(f.querySelector('input[name=q]').value, 10) || 1));
      ajouter(f.dataset.id, o, q);
      const m = f.querySelector('.ajoute');
      if (m) { m.hidden = false; }
    }));
  }
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', init); else init();
  window.addEventListener('storage', maj);
})();
