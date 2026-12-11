// Page de suivi des shorts. Tout le texte est mis avec textContent : rien de ce qui est
// tapé ne peut devenir du code dans la page.
'use strict';

const STATUTS = { idee: 'Idée', en_cours: 'En cours', abandonne: 'Abandonné', publie: 'Publié' };
let donnees = { shorts: [], prochain: '01' };

function el(tag, classe, texte) {
  const e = document.createElement(tag);
  if (classe) e.className = classe;
  if (texte !== undefined) e.textContent = texte;
  return e;
}

function lienSur(url) {
  try { return new URL(url).protocol === 'https:'; } catch (e) { return false; }
}

function dateFr(iso) {
  if (!iso) return '';
  const [a, m, j] = iso.slice(0, 10).split('-');
  return `${j}/${m}/${a}`;
}

async function appel(chemin, corps) {
  const options = corps === undefined ? {} : {
    method: 'POST',
    headers: { 'Content-Type': 'application/json', 'X-Suivi': '1' },
    body: JSON.stringify(corps),
  };
  const r = await fetch('/api/' + chemin, { cache: 'no-store', credentials: 'same-origin', ...options });
  let reponse = {};
  try { reponse = await r.json(); } catch (e) { /* réponse vide */ }
  if (!r.ok) throw new Error(reponse.erreur || `Le serveur a répondu ${r.status}.`);
  return reponse;
}

function entete(s) {
  const h = el('div', 'entete');
  h.append(el('div', 'num', s.num), el('div', 'nom', s.nom), el('div', 'statut', STATUTS[s.statut] || s.statut));
  return h;
}

function bloc(etiquette, texte, classe) {
  const d = el('div');
  d.append(el('p', 'etiquette', etiquette), el('p', classe, texte));
  return d;
}

// ---------- fiches ----------

// Les shorts à venir : une ligne par short (numéro, nom, statut). Toucher la ligne
// déplie le sujet, les idées et le lien Modifier.
function ficheAVenir(s) {
  const f = el('details', 'ligne s-' + s.statut);
  const resume = el('summary');
  resume.append(el('span', 'num', s.num), el('span', 'nom', s.nom), el('span', 'statut', STATUTS[s.statut] || s.statut));
  f.append(resume);
  const c = el('div', 'corps');
  if (s.sujet) c.append(el('p', 'sujet', s.sujet));
  if (s.idees) c.append(el('p', 'idees', s.idees));
  if (!s.sujet && !s.idees) c.append(el('p', 'vide', 'Pas encore de sujet ni d\'idées.'));
  const modif = el('button', 'lien-modif', 'Modifier');
  modif.type = 'button';
  modif.addEventListener('click', () => editer(f, s));
  c.append(modif);
  f.append(c);
  return f;
}

// Les publiés : une ligne fermée (numéro, nom, date). Toucher la ligne montre la
// couverture, les liens, le mot-clé et la page.
function fichePubliee(s) {
  const f = el('details', 'ligne s-publie');
  const resume = el('summary');
  resume.append(el('span', 'num', s.num), el('span', 'nom', s.nom),
                el('span', 'date', s.publie_le ? dateFr(s.publie_le).slice(0, 5) : ''));
  f.append(resume);
  const g = el('div', 'corps publie');

  if (s.vignette) {
    const img = el('img', 'vignette');
    img.src = 'vignettes/' + encodeURIComponent(s.vignette);
    img.alt = 'Couverture du short ' + s.num;
    img.loading = 'lazy';
    g.append(img);
  } else {
    g.append(el('div', 'vignette sans', 'pas de couverture'));
  }

  const i = el('div', 'infos');
  if (s.publie_le) i.append(el('p', 'etiquette', 'Publié le ' + dateFr(s.publie_le)));
  const liens = el('div', 'liens');
  for (const [cle, nom] of [['youtube', 'YouTube'], ['instagram', 'Instagram']]) {
    if (s[cle] && lienSur(s[cle])) {
      const a = el('a', 'btn', nom);
      a.href = s[cle]; a.target = '_blank'; a.rel = 'noopener noreferrer';
      liens.append(a);
    }
  }
  if (liens.childElementCount) i.append(liens);

  if (s.mot_cle) {
    const m = el('p', 'mot');
    m.append('Commenter ', el('span', '', s.mot_cle));
    i.append(m);
  }
  const branche = s.mot_cle && s.page;
  i.append(el('p', 'branche ' + (branche ? 'oui' : 'non'),
    branche ? 'Le lien part en message privé' : 'Pas de lien automatique'));
  if (s.page && lienSur(s.page)) {
    const a = el('a', 'page', s.page.replace(/^https:\/\//, ''));
    a.href = s.page; a.target = '_blank'; a.rel = 'noopener noreferrer';
    i.append(a);
  }
  if (s.sujet) i.append(el('p', 'sujet', s.sujet));
  g.append(i);
  f.append(g);
  return f;
}

// Les mots-clés, par ordre alphabétique. Toucher un mot montre le short et la page
// vers lesquels il renvoie. Même règle que le moteur : un mot envoie le lien s'il a
// une page et que son short n'est pas abandonné.
function ficheMot(s) {
  const branche = Boolean(s.page) && s.statut !== 'abandonne';
  const f = el('details', 'ligne');
  const resume = el('summary');
  const mot = el('span', 'mot-cle');
  mot.append(el('span', '', s.mot_cle));
  resume.append(mot, el('span', 'etat ' + (branche ? 'oui' : 'non'), branche ? 'actif' : 'inactif'));
  f.append(resume);
  const c = el('div', 'corps vers');
  const v = el('div', 'vers-short');
  v.append(el('span', 'num', s.num), el('span', '', s.nom + ' · ' + (STATUTS[s.statut] || s.statut)));
  c.append(v);
  if (s.page && lienSur(s.page)) {
    const a = el('a', 'page', s.page.replace(/^https:\/\//, ''));
    a.href = s.page; a.target = '_blank'; a.rel = 'noopener noreferrer';
    c.append(a);
  }
  if (!branche) {
    c.append(el('p', 'branche non', s.statut === 'abandonne'
      ? 'Short abandonné : le lien ne part plus' : 'Pas encore de page : rien ne part'));
  }
  if (s.message) c.append(bloc('Message privé', s.message, 'idees'));
  f.append(c);
  return f;
}

// ---------- menu ----------

// Trois vues, À venir, Publiés et Mots-clés, choisies par l'adresse (#venir, #publies, #mots) :
// le bouton retour du téléphone revient à la vue d'avant.
function montrerVue() {
  const vues = ['venir', 'publies', 'mots'];
  const demandee = location.hash.slice(1);
  const vue = vues.includes(demandee) ? demandee : 'venir';
  for (const v of vues) {
    document.getElementById('vue-' + v).hidden = v !== vue;
  }
  for (const a of document.querySelectorAll('.menu a')) {
    if (a.dataset.vue === vue) a.setAttribute('aria-current', 'page');
    else a.removeAttribute('aria-current');
  }
}
window.addEventListener('hashchange', () => { montrerVue(); window.scrollTo(0, 0); });
montrerVue();

// ---------- modifier une fiche ----------

function champ(nom, valeur, etiquette, long) {
  const l = el('label');
  const c = el(long ? 'textarea' : 'input');
  c.name = nom; c.value = valeur || '';
  c.maxLength = { nom: 40, sujet: 400, idees: 8000 }[nom];
  if (nom === 'nom') c.required = true;
  if (!long) c.autocomplete = 'off';
  l.append(el('span', 'etiquette', etiquette), c);
  return l;
}

function editer(fiche, s) {
  const c = fiche.querySelector('.corps');
  c.replaceChildren();
  const form = el('form');
  const statut = el('select');
  statut.name = 'statut';
  for (const k of ['idee', 'en_cours', 'abandonne']) {
    const o = el('option', '', STATUTS[k]);
    o.value = k; o.selected = s.statut === k;
    statut.append(o);
  }
  const ls = el('label');
  ls.append(el('span', 'etiquette', 'Où en est ce short'), statut);
  const err = el('p', 'erreur'); err.hidden = true;
  const actions = el('div', 'actions');
  const ok = el('button', 'btn', 'Enregistrer'); ok.type = 'submit';
  const annuler = el('button', 'btn clair', 'Annuler'); annuler.type = 'button';
  annuler.addEventListener('click', afficher);
  actions.append(ok, annuler);
  form.append(champ('nom', s.nom, 'Nom court'), champ('sujet', s.sujet, 'Sujet'),
              champ('idees', s.idees, 'Idées', true), ls, err, actions);
  form.addEventListener('submit', async (ev) => {
    ev.preventDefault();
    ok.disabled = true; err.hidden = true;
    const v = Object.fromEntries(new FormData(form));
    try {
      await appel('modifier', { num: s.num, ...v });
      await charger();
    } catch (e) {
      err.textContent = e.message; err.hidden = false; ok.disabled = false;
    }
  });
  c.append(form);
  form.querySelector('[name=nom]').focus();
}

// ---------- affichage ----------

function afficher() {
  const sh = donnees.shorts;
  const aVenir = sh.filter(s => s.statut === 'idee' || s.statut === 'en_cours')
    .sort((a, b) => (a.statut === b.statut ? 0 : a.statut === 'en_cours' ? -1 : 1) || b.num.localeCompare(a.num, 'fr', { numeric: true }));
  const publies = sh.filter(s => s.statut === 'publie')
    .sort((a, b) => (b.publie_le || '').localeCompare(a.publie_le || '') || b.num.localeCompare(a.num, 'fr', { numeric: true }));
  const abandonnes = sh.filter(s => s.statut === 'abandonne')
    .sort((a, b) => b.num.localeCompare(a.num, 'fr', { numeric: true }));

  const remplir = (id, liste, fabrique, vide) => {
    const z = document.getElementById(id);
    z.replaceChildren(...(liste.length ? liste.map(fabrique) : [el('p', 'vide', vide)]));
  };
  remplir('a-venir', aVenir, ficheAVenir, 'Rien en cours. Ajoutez une idée avec le bouton du bas.');
  remplir('publies', publies, fichePubliee, 'Aucun short publié.');
  remplir('abandonnes', abandonnes, ficheAVenir, 'Aucun short abandonné.');
  const mots = sh.filter(s => s.mot_cle)
    .sort((a, b) => a.mot_cle.localeCompare(b.mot_cle, 'fr', { sensitivity: 'base' }));
  remplir('mots', mots, ficheMot, 'Aucun mot-clé. Il se pose sur un short avant sa mise en ligne.');
  document.getElementById('nb-mots').textContent = mots.length;
  document.getElementById('titre-abandonnes').textContent = `Abandonnés (${abandonnes.length})`;

  const enCours = sh.filter(s => s.statut === 'en_cours').length;
  document.getElementById('compte').textContent =
    `${publies.length} publiés · ${enCours} en cours · ${sh.filter(s => s.statut === 'idee').length} idées`;
  document.getElementById('num-idee').textContent = donnees.prochain;
  document.getElementById('nb-venir').textContent = aVenir.length;
  document.getElementById('nb-publies').textContent = publies.length;
}

// ---------- alerte du jeton Meta ----------
// Le bandeau n'apparaît que si le serveur a reçu ETAT_CLE (voir docs/installation.md, section 9).

function alerteCle(d) {
  const z = document.getElementById('alerte-cle');
  let texte = '';
  const c = d.cle;
  if (!('cle' in d)) {
    texte = '';
  } else if (!c) {
    texte = 'Le jeton Meta n\'a encore jamais été vérifié. La réception des commentaires est peut-être arrêtée.';
  } else if (c.etat === 'a_refaire') {
    texte = 'Le jeton Meta ne marche plus, donc les messages privés ne partent plus. '
      + 'Refaites-le en suivant docs/meta.md, section 4.';
  } else if (Date.now() - Date.parse(c.verifie) > 3 * 3600 * 1000) {
    texte = `Le jeton Meta n'a pas été vérifié depuis le ${dateFr(c.verifie)}. La réception des commentaires est peut-être arrêtée.`;
  } else if (c.etat === 'bientot') {
    texte = `${c.raison} Refaites le jeton avant cette date, ça prend cinq minutes.`;
  }
  z.textContent = texte;
  z.hidden = !texte;
  z.classList.toggle('grave', !!c && c.etat === 'a_refaire');
}

async function charger() {
  const e = document.getElementById('erreur-generale');
  try {
    donnees = await appel('shorts');
    e.hidden = true;
    alerteCle(donnees);
  } catch (err) {
    e.textContent = 'La liste n\'a pas pu être chargée. ' + err.message;
    e.hidden = false;
  }
  afficher();
}

// ---------- nouvelle idée ----------

const dialogue = document.getElementById('dialogue-idee');
const formIdee = document.getElementById('form-idee');

document.getElementById('ouvrir-idee').addEventListener('click', () => {
  formIdee.reset();
  formIdee.querySelector('.erreur').hidden = true;
  dialogue.showModal();
  formIdee.querySelector('[name=nom]').focus();
});
dialogue.querySelector('[data-fermer]').addEventListener('click', () => dialogue.close());

formIdee.addEventListener('submit', async (ev) => {
  ev.preventDefault();
  const bouton = formIdee.querySelector('[type=submit]');
  const err = formIdee.querySelector('.erreur');
  bouton.disabled = true; err.hidden = true;
  try {
    await appel('idee', Object.fromEntries(new FormData(formIdee)));
    dialogue.close();
    await charger();
  } catch (e) {
    err.textContent = e.message; err.hidden = false;
  }
  bouton.disabled = false;
});

charger();
