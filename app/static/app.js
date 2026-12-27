/* Site do buffet: JavaScript puro, sem framework nem etapa de build.
 *
 * 1. Utilitários (criação de elementos, datas, avisos)
 * 2. Comunicação com a API e sessão
 * 3. Estrutura das páginas (cabeçalho, rodapé, rotas)
 * 4. Site público: início, portfólio, evento
 * 5. Entrar, cadastro e pedido de orçamento
 * 6. Área do cliente e conversa
 * 7. Painel da administração
 *    (a aba Gestão: estoque, eventos, despesas, DRE e precificação, fica em gestao.js)
 */
"use strict";

/* ===================== 1. Utilitários ===================== */

function h(tag, attrs, ...children) {
  const el = document.createElement(tag);
  for (const [key, value] of Object.entries(attrs || {})) {
    if (value === null || value === undefined || value === false) continue;
    if (key === "class") el.className = value;
    else if (key === "style") el.setAttribute("style", value);
    else if (key.startsWith("on") && typeof value === "function") el.addEventListener(key.slice(2), value);
    else if (key === "html") el.innerHTML = value; // usado só com SVG fixo deste arquivo
    else if (value === true) el.setAttribute(key, "");
    else el.setAttribute(key, value);
  }
  append(el, children);
  return el;
}

function append(el, children) {
  for (const child of children.flat(Infinity)) {
    if (child === null || child === undefined || child === false) continue;
    el.append(child instanceof Node ? child : document.createTextNode(String(child)));
  }
  return el;
}

function fill(el, ...children) {
  el.replaceChildren();
  return append(el, children);
}

const ICONS = {
  eye: '<path d="M2 12s3.6-7 10-7 10 7 10 7-3.6 7-10 7S2 12 2 12z"/><circle cx="12" cy="12" r="3"/>',
  eyeOff: '<path d="M3 3l18 18M10.6 5.1A10 10 0 0 1 12 5c6.4 0 10 7 10 7a17 17 0 0 1-3.2 4.2M6.6 6.6C3.9 8.4 2 12 2 12s3.6 7 10 7a9.8 9.8 0 0 0 5.4-1.6M9.9 9.9a3 3 0 0 0 4.2 4.2"/>',
  calendar: '<rect x="3" y="5" width="18" height="16" rx="2"/><path d="M3 10h18M8 3v4M16 3v4"/>',
  menu: '<path d="M4 7h16M4 12h16M4 17h16"/>',
  close: '<path d="M6 6l12 12M18 6L6 18"/>',
  left: '<path d="M15 5l-7 7 7 7"/>',
  right: '<path d="M9 5l7 7-7 7"/>',
  send: '<path d="M5 12l14-7-5 14-3-6-6-1z"/>',
  chat: '<path d="M5 5h14v10H9l-4 4z"/>',
  photo: '<rect x="3" y="5" width="18" height="14" rx="2"/><circle cx="9" cy="10" r="2"/><path d="M21 16l-5-5-8 8"/>',
  user: '<circle cx="12" cy="8" r="4"/><path d="M4 21c1.5-4 4.5-6 8-6s6.5 2 8 6"/>',
  whatsapp: '<path d="M4 20l1.3-4A8 8 0 1 1 8 18.7z"/><path d="M9 9.5c.5 2 2.5 4 4.5 4.5l1.2-1.2 2 1-1 1.8c-3.5 0-7.8-4.3-7.8-7.8l1.8-1 1 2z"/>',
  up: '<path d="M5 15l7-7 7 7"/>',
  down: '<path d="M5 9l7 7 7-7"/>',
  trash: '<path d="M4 7h16M9 7V4h6v3M6 7l1 13h10l1-13"/>',
  bell: '<path d="M6 16v-5a6 6 0 0 1 12 0v5l1.5 2h-15z"/><path d="M10 20.5a2 2 0 0 0 4 0"/>',
  star: '<path d="M12 3.5l2.6 5.4 5.9.8-4.3 4.1 1 5.9-5.2-2.8-5.2 2.8 1-5.9-4.3-4.1 5.9-.8z"/>',
  heart: '<path d="M12 20s-7.5-4.6-7.5-10.2A4.3 4.3 0 0 1 12 7.3a4.3 4.3 0 0 1 7.5 2.5C19.5 15.4 12 20 12 20z"/>',
};

function icon(name) {
  const svg = document.createElementNS("http://www.w3.org/2000/svg", "svg");
  svg.setAttribute("viewBox", "0 0 24 24");
  svg.setAttribute("fill", "none");
  svg.setAttribute("stroke", "currentColor");
  svg.setAttribute("stroke-width", "1.8");
  svg.setAttribute("stroke-linecap", "round");
  svg.setAttribute("stroke-linejoin", "round");
  svg.setAttribute("aria-hidden", "true");
  svg.innerHTML = ICONS[name];
  return svg;
}

const media = (id) => (typeof id === "string" ? id : id ? `/media/${id}` : null); // id ou endereço pronto

function img(id, alt = "", attrs = {}) {
  if (!id) return null;
  return h("img", { src: media(id), alt, loading: "lazy", decoding: "async", ...attrs });
}

/** Texto com parágrafos separados por linha em branco. */
function paragraphs(text) {
  return String(text || "").split(/\n\s*\n/).map((p) => p.trim()).filter(Boolean).map((p) => h("p", null, p));
}

const DATE_LONG = new Intl.DateTimeFormat("pt-BR", { day: "numeric", month: "long", year: "numeric", timeZone: "UTC" });
const DATE_SHORT = new Intl.DateTimeFormat("pt-BR", { day: "2-digit", month: "2-digit", year: "numeric", timeZone: "UTC" });
const MONTH_YEAR = new Intl.DateTimeFormat("pt-BR", { month: "long", year: "numeric", timeZone: "UTC" });
const TIME = new Intl.DateTimeFormat("pt-BR", { hour: "2-digit", minute: "2-digit" });
const DAY = new Intl.DateTimeFormat("pt-BR", { day: "numeric", month: "long" });

const isoDate = (s) => (s ? new Date(`${s}T12:00:00Z`) : null);
const fmtDate = (s) => (s ? DATE_LONG.format(isoDate(s)) : "");
const fmtShort = (s) => (s ? DATE_SHORT.format(isoDate(s)) : "");
const fmtMonth = (s) => (s ? MONTH_YEAR.format(isoDate(s)) : "");

function todayISO() {
  const d = new Date();
  return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")}`;
}

function dayLabel(date) {
  const today = new Date();
  const yesterday = new Date(Date.now() - 86400000);
  const same = (a, b) => a.toDateString() === b.toDateString();
  if (same(date, today)) return "Hoje";
  if (same(date, yesterday)) return "Ontem";
  return DAY.format(date);
}

function relative(isoString) {
  const date = new Date(isoString);
  const minutes = Math.round((Date.now() - date) / 60000);
  if (minutes < 1) return "agora";
  if (minutes < 60) return `há ${minutes} min`;
  if (dayLabel(date) === "Hoje") return TIME.format(date);
  if (dayLabel(date) === "Ontem") return "ontem";
  return DATE_SHORT.format(date).slice(0, 5);
}

const plural = (n, one, many) => `${n} ${n === 1 ? one : many}`;

function maskPhone(value) {
  const d = value.replace(/\D/g, "").slice(0, 11);
  if (d.length <= 2) return d ? `(${d}` : "";
  if (d.length <= 6) return `(${d.slice(0, 2)}) ${d.slice(2)}`;
  if (d.length <= 10) return `(${d.slice(0, 2)}) ${d.slice(2, 6)}-${d.slice(6)}`;
  return `(${d.slice(0, 2)}) ${d.slice(2, 7)}-${d.slice(7)}`;
}

function whatsappLink(phone) {
  const digits = String(phone || "").replace(/\D/g, "");
  return digits.length >= 10 ? `https://wa.me/55${digits}` : null;
}

function toast(message, kind = "info") {
  const el = h("div", { class: `toast${kind === "error" ? " toast--error" : ""}`, role: kind === "error" ? "alert" : "status" }, message);
  document.getElementById("toasts").append(el);
  setTimeout(() => el.classList.add("is-out"), 4000);
  setTimeout(() => el.remove(), 4220);
}

const loading = () => h("div", { class: "loading", role: "status" }, h("div", { class: "spinner", "aria-label": "Carregando" }));

function debounce(fn, wait = 300) {
  let t;
  return (...args) => {
    clearTimeout(t);
    t = setTimeout(() => fn(...args), wait);
  };
}

/* ---------- Formulários ---------- */

let fieldSeq = 0;

function field({ label, name, as = "input", hint, options, ...attrs }) {
  const id = `f-${name}-${++fieldSeq}`;
  let control;
  if (as === "select") {
    control = h("select", { id, name, class: "input", ...attrs },
      options.map(([value, text]) => h("option", { value, selected: String(value) === String(attrs.value ?? "") }, text)));
  } else if (as === "textarea") {
    const { value, ...rest } = attrs;
    control = h("textarea", { id, name, class: "input", ...rest });
    control.value = value ?? "";
  } else {
    control = h("input", { id, name, class: "input", ...attrs });
  }
  return h("div", { class: "field" },
    h("label", { class: "field__label", for: id }, label),
    control,
    hint && h("p", { class: "field__hint" }, hint),
    h("p", { class: "field__error", "data-error-for": name, "aria-live": "polite" }));
}

function formValues(form) {
  return Object.fromEntries(new FormData(form).entries());
}

function clearErrors(form) {
  form.querySelectorAll("[data-error-for]").forEach((el) => (el.textContent = ""));
  form.querySelectorAll("[aria-invalid]").forEach((el) => el.removeAttribute("aria-invalid"));
  const general = form.querySelector(".form__error");
  if (general) general.textContent = "";
}

/** Mostra os erros da API ao lado de cada campo (ou no topo, quando não há campo). */
function showErrors(form, err) {
  clearErrors(form);
  let placed = false;
  for (const e of err.errors || []) {
    const slot = form.querySelector(`[data-error-for="${CSS.escape(e.field)}"]`);
    if (slot) {
      slot.textContent = e.message;
      const control = form.elements[e.field];
      const el = control instanceof Element ? control : control?.[0]; // grupo de opções: o 1º item
      if (control instanceof Element) control.setAttribute("aria-invalid", "true");
      if (!placed) el?.focus();
      placed = true;
    }
  }
  if (!placed) {
    const general = form.querySelector(".form__error");
    if (general) {
      general.textContent = err.message;
      general.focus?.();
    } else toast(err.message, "error");
  }
}

async function submitting(form, task) {
  const button = form.querySelector('[type="submit"]');
  const original = button?.textContent;
  if (button) {
    button.disabled = true;
    button.textContent = "Enviando…";
  }
  clearErrors(form);
  try {
    return await task();
  } catch (err) {
    if (err.status !== 401 || form.dataset.auth) showErrors(form, err);
    return undefined;
  } finally {
    if (button) {
      button.disabled = false;
      button.textContent = original;
    }
  }
}

/* ---------- Diálogo ---------- */

function openModal(title, build, { onClose, className = "", guard = false } = {}) {
  let closed = false;
  let dirty = false;
  const close = () => {
    if (closed) return;
    closed = true;
    onClose?.(); // devolve ao formulário o que estava na aba, antes de ela sumir
    dialog.close();
    dialog.remove();
  };
  const dialog = h("dialog", { class: `modal ${className}`.trim(), "aria-label": title });
  // Fechar, Esc e Cancelar passam por aqui; `close` (depois de salvar) não pergunta.
  const dismiss = () => {
    if (!guard || !dirty || confirm("Descartar o que você preencheu? Nada foi salvo ainda.")) close();
  };
  if (guard) {
    dialog.addEventListener("input", () => { dirty = true; dialog.dataset.dirty = ""; });
    // Um segundo Esc fecha o diálogo sem perguntar: ele volta, com o que foi digitado.
    dialog.addEventListener("close", () => { if (!closed) dialog.showModal(); });
  }
  dialog.append(
    h("div", { class: "modal__head" }, h("h2", null, title),
      h("button", { class: "icon-btn", type: "button", "aria-label": "Fechar", onclick: dismiss }, icon("close"))),
    h("div", { class: "modal__body" }, build(close, dismiss)));
  dialog.addEventListener("cancel", (e) => {
    e.preventDefault();
    dismiss();
  });
  document.body.append(dialog);
  dialog.showModal();
  dialog.querySelector("input, textarea, select")?.focus();
  return close;
}

/* ===================== 2. API e sessão ===================== */

const TOKEN_KEY = "buffet.token";

class ApiError extends Error {
  constructor(status, message, errors = []) {
    super(message);
    this.status = status;
    this.errors = errors;
  }
}

const api = {
  get token() {
    try {
      return localStorage.getItem(TOKEN_KEY);
    } catch {
      return null;
    }
  },
  set token(value) {
    try {
      if (value) localStorage.setItem(TOKEN_KEY, value);
      else localStorage.removeItem(TOKEN_KEY);
    } catch {
      /* navegador sem armazenamento: a sessão dura até fechar a aba */
    }
    memoryToken = value;
  },

  async request(method, path, { json, form, body } = {}) {
    const headers = {};
    const token = this.token || memoryToken;
    if (token) headers.Authorization = `Bearer ${token}`;
    let payload = body;
    if (json !== undefined) {
      headers["Content-Type"] = "application/json";
      payload = JSON.stringify(json);
    } else if (form) {
      headers["Content-Type"] = "application/x-www-form-urlencoded";
      payload = new URLSearchParams(form);
    }
    let response;
    try {
      response = await fetch(path, { method, headers, body: payload });
    } catch {
      throw new ApiError(0, "Sem conexão com o servidor. Confira a internet e tente de novo.");
    }
    if (response.status === 204) return null;
    const data = await response.json().catch(() => ({}));
    if (!response.ok) {
      if (response.status === 403 && data.challenge) {
        // Barreira de segurança: confirma na página de verificação e volta para onde estava.
        location.assign(`/_seguranca?volta=${encodeURIComponent(`/${location.hash}`)}`);
        throw new ApiError(403, "Verificação de segurança necessária.");
      }
      if (response.status === 401 && token && path !== "/auth/token") {
        session.clear();
        if (needsLogin(currentPath())) {
          toast("Sua sessão expirou. Entre novamente.", "error");
          go(`/entrar?volta=${encodeURIComponent(currentPath())}`);
        } else if (state.site && !document.querySelector("main form")) {
          render(); // página aberta a todos: continua nela, só sem a conta no topo
          // (com um formulário na tela, nada é redesenhado: o que a pessoa digitou fica)
        }
      }
      const message = typeof data.detail === "string" ? data.detail
        : response.status === 413 ? "Arquivo grande demais." : "Não foi possível concluir. Tente de novo.";
      throw new ApiError(response.status, message, data.errors || []);
    }
    return data;
  },

  get(path, params) {
    const query = new URLSearchParams();
    for (const [k, v] of Object.entries(params || {})) if (v !== undefined && v !== null && v !== "") query.set(k, v);
    const qs = query.toString();
    return this.request("GET", qs ? `${path}?${qs}` : path);
  },
  post: (path, json) => api.request("POST", path, { json }),
  put: (path, json) => api.request("PUT", path, { json }),
  patch: (path, json) => api.request("PATCH", path, { json }),
  del: (path) => api.request("DELETE", path),

  upload(file) {
    const data = new FormData();
    data.append("file", file);
    return this.request("POST", "/admin/images", { body: data });
  },
  sendPhoto(quoteId, file, caption = "") {
    const data = new FormData();
    data.append("file", file);
    if (caption) data.append("caption", caption);
    return this.request("POST", `/quotes/${quoteId}/photos`, { body: data });
  },
};

let memoryToken = null;

const state = { user: null, site: null, demo: false, unread: { unread: 0, new_quotes: 0 } };

const session = {
  async login(email, password) {
    const data = await api.request("POST", "/auth/token", { form: { username: email, password } });
    api.token = data.access_token;
    state.user = await api.get("/auth/me");
    refreshUnread();
    push.sync();
    return state.user;
  },
  async restore() {
    if (!(api.token || memoryToken)) return;
    try {
      state.user = await api.get("/auth/me");
    } catch (err) {
      if (err.status !== 401) throw err; // sem rede: a conta continua, e a tela oferece tentar de novo
      api.token = null;
    }
  },
  clear() {
    api.token = null;
    state.user = null;
    state.unread = { unread: 0, new_quotes: 0 };
  },
  async logout() {
    if (unsaved() && !confirm(LOSE_CHANGES)) return;
    discardChanges();
    await push.disable().catch(() => {}); // o aparelho para de receber avisos desta conta
    document.querySelector(".push-invite")?.remove();
    this.clear();
    signedOut();
    toast("Você saiu da sua conta.");
    go("/");
  },
};

const isOwner = () => state.user?.role === "owner";

/* O pedido ainda não enviado fica nesta aba: o "voltar" do celular ou recarregar não apaga o que foi digitado. */
const QUOTE_DRAFT = "buffet.pedido";
function dropDraft() {
  try {
    sessionStorage.removeItem(QUOTE_DRAFT);
  } catch {
    /* navegador sem armazenamento: não há rascunho */
  }
}

/** A pessoa saiu de propósito: apaga o rascunho e avisa as outras abas. */
const SIGNED_OUT = "buffet.saiu";
function signedOut() {
  dropDraft();
  try {
    localStorage.setItem(SIGNED_OUT, String(Date.now()));
  } catch {
    /* sem armazenamento, as abas também não dividem a conta */
  }
}

/* Alterações que se perderiam ao sair da tela. */
const LOSE_CHANGES = "Sair sem salvar? O que você mudou nesta tela será perdido.";
const unsaved = () => state.user && document.querySelector("#root [data-dirty], dialog.modal[data-dirty]");
const discardChanges = () => document.querySelectorAll("[data-dirty]").forEach((el) => delete el.dataset.dirty);

/* Outra aba saiu ou entrou com outra conta: esta recarrega, para nada ir parar na conta errada. */
window.addEventListener("storage", async (e) => {
  if (!state.user) return;
  if (e.key === SIGNED_OUT) dropDraft();
  else if (e.key !== TOKEN_KEY || !e.newValue || (await api.get("/auth/me").catch(() => null))?.id === state.user.id) return;
  discardChanges();
  location.reload();
});

async function refreshUnread() {
  if (!state.user) return;
  try {
    state.unread = await api.get("/quotes/unread");
    document.querySelectorAll("[data-unread]").forEach(paintBadge);
  } catch {
    /* tenta de novo no próximo ciclo */
  }
}

function paintBadge(el) {
  const n = isOwner() ? state.unread.unread + state.unread.new_quotes : state.unread.unread;
  el.textContent = n > 99 ? "99+" : String(n);
  el.hidden = n === 0;
  el.setAttribute("aria-label", plural(n, "novidade", "novidades"));
}

setInterval(() => {
  if (document.visibilityState === "visible") refreshUnread();
}, 20000);

/* ===================== 3. Estrutura e rotas ===================== */

const root = () => document.getElementById("root");
const currentPath = () => location.hash.replace(/^#/, "") || "/";
/** Páginas que só abrem com a conta (as outras seguem abertas quando o login vence). */
const needsLogin = (path) => /^\/(conta|painel|orcamento)(\/|\?|$)/.test(path);
const go = (path) => {
  if (currentPath() === path) render();
  else location.hash = `#${path}`;
};

/* Tarefas da tela atual (consulta de mensagens, ouvintes) que param ao trocar de página. */
let cleanups = [];
const onLeave = (fn) => cleanups.push(fn);

/** Logo da marca: versão vinho no fundo claro e branca sobre a foto da capa. */
function brandLogo(name = "") {
  return h("a", { class: "brand brand--logo", href: "#/", "aria-label": `${name}, início` },
    h("img", { class: "brand__light", src: "/static/marca-clara.png", alt: name, width: 221, height: 75 }),
    h("img", { class: "brand__dark", src: "/static/marca-escura.png", alt: "", width: 221, height: 75 }));
}

function header({ over = false, minimal = false } = {}) {
  const site = state.site;
  const bar = h("header", { class: `topbar${over ? " topbar--over" : ""}` });
  const nav = h("nav", { class: "nav", "aria-label": "Principal" },
    h("a", { href: "#/" }, "Início"),
    h("a", { href: "#/sobre" }, "Sobre"),
    h("a", { href: "#/historia" }, "Nossa história"),
    h("a", { href: "#/cardapio" }, "Cardápio"),
    h("a", { href: "#/portfolio" }, "Portfólio"),
    h("a", { href: "#/contato" }, "Contato"));
  nav.addEventListener("click", () => bar.classList.remove("is-open"));

  let account;
  if (state.user) {
    const badge = h("span", { class: "badge", "data-unread": true });
    paintBadge(badge);
    account = h("a", { class: "account-link", href: isOwner() ? "#/painel" : "#/conta" },
      icon("user"), h("span", null, isOwner() ? "Painel" : "Minha conta"), badge);
  } else {
    account = h("a", { class: "account-link", href: "#/entrar" }, icon("user"), h("span", null, "Entrar"));
  }

  fill(bar, h("div", { class: "wrap topbar__inner" },
    brandLogo(site?.business_name),
    nav,
    h("button", {
      class: "menu-btn", type: "button", "aria-label": "Abrir menu", "aria-expanded": "false",
      onclick: (e) => {
        const open = bar.classList.toggle("is-open");
        e.currentTarget.setAttribute("aria-expanded", String(open));
      },
    }, icon("menu")),
    // Na tela de entrar, os botões de entrar e agendar do topo só repetiriam a página.
    !minimal && h("div", { class: "topbar__actions" },
      account,
      !isOwner() && h("a", { class: "btn btn--primary btn--small", href: "#/orcamento" }, "Agendar evento"))));

  const onScroll = () => bar.classList.toggle("is-scrolled", window.scrollY > 24);
  window.addEventListener("scroll", onScroll, { passive: true });
  onLeave(() => window.removeEventListener("scroll", onScroll));
  onScroll();
  return bar;
}

function footer() {
  const s = state.site;
  const wa = whatsappLink(s.phone);
  return h("footer", { class: "footer", id: "contato" },
    h("div", { class: "wrap" },
      h("div", { class: "footer__grid" },
        h("div", { style: "display:grid;gap:10px" },
          h("a", { class: "brand brand--logo", href: "#/", "aria-label": `${s.business_name}, início` },
            h("img", { src: "/static/marca-escura.png", alt: s.business_name, width: 221, height: 75 })),
          h("p", { style: "max-width:42ch" }, s.tagline)),
        h("div", null, h("h3", null, "Contato"),
          h("ul", null,
            !(s.phone || s.email || s.instagram || s.city) && h("li", null, h("a", { href: "#/orcamento" }, "Peça um orçamento e respondemos por aqui")),
            s.phone && h("li", null, wa ? h("a", { href: wa, target: "_blank", rel: "noopener" }, s.phone) : s.phone),
            s.email && h("li", null, h("a", { href: `mailto:${s.email}` }, s.email)),
            s.instagram && h("li", null, h("a", { href: `https://instagram.com/${encodeURIComponent(s.instagram)}`, target: "_blank", rel: "noopener" }, `@${s.instagram}`)),
            s.city && h("li", null, s.city))),
        h("div", null, h("h3", null, "Navegue"),
          h("ul", null,
            h("li", null, h("a", { href: "#/portfolio" }, "Portfólio")),
            h("li", null, h("a", { href: "#/orcamento" }, "Pedir orçamento")),
            s.team_url && h("li", null, h("a", { href: s.team_url, target: "_blank", rel: "noopener" }, "Área da equipe")),
            h("li", null, h("a", { href: state.user ? (isOwner() ? "#/painel" : "#/conta") : "#/entrar" }, state.user ? "Minha área" : "Entrar"))))),
      h("div", { class: "footer__bottom" },
        h("span", null, `© ${new Date().getFullYear()} ${s.legal_name || s.business_name}${s.cnpj ? ` · CNPJ ${s.cnpj}` : ""}${s.address ? ` · ${s.address}` : ""}`),
        h("span", { class: "footer__legal" },
          h("a", { href: "#/privacidade" }, "Política de privacidade"), h("a", { href: "#/termos" }, "Termos de uso"), h("a", { href: "#/cancelamento" }, "Cancelamento e reembolso")),
        state.demo && h("a", { href: "/docs" }, "API do site"))));
}

/** Botão do WhatsApp sempre à mão nas páginas do site (não aparece para a administração). */
function whatsappFloat() {
  const wa = whatsappLink(state.site.phone);
  if (!wa || isOwner()) return null;
  const text = encodeURIComponent(`Olá! Vim pelo site da ${state.site.business_name} e queria saber sobre um evento.`);
  return h("aside", { class: "wa-wrap", "aria-label": "Atalho para o WhatsApp" },
    h("a", { class: "wa-float", href: `${wa}?text=${text}`, target: "_blank", rel: "noopener", "aria-label": "Conversar pelo WhatsApp" },
      icon("whatsapp"), h("span", null, "WhatsApp")));
}

/** Aviso curto: o site só usa armazenamento essencial e nenhum rastreador. Lembra a escolha. */
function consentNotice() {
  try {
    if (localStorage.getItem("buffet.aviso")) return null;
  } catch {
    /* sem armazenamento: mostra sempre */
  }
  const box = h("div", { class: "consent", role: "region", "aria-label": "Aviso de privacidade" },
    h("p", null, "Este site não usa cookies de publicidade nem rastreadores. Guardamos no seu aparelho só o que mantém a sua conta aberta. ",
      h("a", { href: "#/privacidade" }, "Saiba mais")),
    h("button", { class: "btn btn--primary btn--small", type: "button", onclick: () => {
      try {
        localStorage.setItem("buffet.aviso", "1");
      } catch {
        /* ignora */
      }
      box.remove();
    } }, "Entendi"));
  return box;
}

function publicPage(content, opts = {}) {
  fill(root(),
    h("a", { class: "skip", href: "#conteudo", onclick: (e) => { e.preventDefault(); document.getElementById("conteudo")?.focus(); } }, "Pular para o conteúdo"),
    header(opts), h("main", { id: "conteudo", tabindex: "-1" }, content), footer(), whatsappFloat(), consentNotice());
  pushInvite();
}

/* ===================== Notificações (celular e computador) ===================== */

const push = {
  registration: null,
  config: null,
  supported: () => "serviceWorker" in navigator && "PushManager" in window && "Notification" in window,
  // No iPhone/iPad, o Safari só entrega notificações com o site adicionado à Tela de Início.
  isIOS: () => /iPad|iPhone|iPod/.test(navigator.userAgent) || (navigator.platform === "MacIntel" && navigator.maxTouchPoints > 1),
  standalone: () => window.matchMedia?.("(display-mode: standalone)").matches || navigator.standalone === true,

  async register() {
    if (!("serviceWorker" in navigator)) return null;
    try {
      this.registration = await navigator.serviceWorker.register("/sw.js");
    } catch {
      this.registration = null;
    }
    return this.registration;
  },
  async subscription() {
    if (!this.supported()) return null;
    const reg = this.registration || (await this.register());
    return reg ? reg.pushManager.getSubscription().catch(() => null) : null;
  },
  async getConfig() {
    this.config = this.config || (await api.get("/push/config"));
    return this.config;
  },
  /** "on" | "off" | "denied" | "ios-install" | "unsupported" */
  async state() {
    if (this.isIOS() && !this.standalone()) return "ios-install";
    if (!this.supported()) return "unsupported";
    if (Notification.permission === "denied") return "denied";
    const sub = await this.subscription();
    return sub && Notification.permission === "granted" ? "on" : "off";
  },
  async enable() {
    const permission = await Notification.requestPermission();
    if (permission !== "granted") {
      throw new ApiError(0, permission === "denied"
        ? "As notificações foram bloqueadas. Dá para liberar nas configurações do navegador."
        : "Tudo bem! Você pode ativar quando quiser.");
    }
    const config = await this.getConfig();
    const reg = (await this.register()) && (await navigator.serviceWorker.ready);
    const key = b64ToBytes(config.public_key);
    let sub = await reg.pushManager.getSubscription();
    const sameKey = (s) => {
      const k = s.options?.applicationServerKey;
      return !k || new Uint8Array(k).every((v, i) => v === key[i]);
    };
    if (sub && !sameKey(sub)) {
      await sub.unsubscribe(); // a chave do site mudou: assina de novo
      sub = null;
    }
    sub = sub || (await reg.pushManager.subscribe({ userVisibleOnly: true, applicationServerKey: key }));
    await api.post("/push/devices", sub.toJSON());
  },
  async disable() {
    const sub = await this.subscription();
    if (!sub) return;
    if (state.user) await api.del(`/push/devices?endpoint=${encodeURIComponent(sub.endpoint)}`).catch(() => {});
    await sub.unsubscribe();
  },
  /** Quem já ativou e entrou de novo: o aparelho fica ligado à conta atual. */
  async sync() {
    if (!state.user || !this.supported() || Notification.permission !== "granted") return;
    const sub = await this.subscription();
    if (sub) api.post("/push/devices", sub.toJSON()).catch(() => {});
  },
};

function b64ToBytes(value) {
  const base64 = (value + "=".repeat((4 - (value.length % 4)) % 4)).replace(/-/g, "+").replace(/_/g, "/");
  return Uint8Array.from(atob(base64), (c) => c.charCodeAt(0));
}

const PUSH_INVITE_KEY = "buffet.push.convite";

/** Convite discreto para ativar, para clientes logados que ainda não decidiram. */
async function pushInvite() {
  if (!state.user || document.querySelector(".push-invite") || pushInvite.shown) return;
  if (document.querySelector(".consent")) { // um aviso de cada vez: espera o de privacidade ser fechado
    if (!pushInvite.waiting) {
      pushInvite.waiting = true;
      setTimeout(() => { pushInvite.waiting = false; pushInvite(); }, 4000);
    }
    return;
  }
  try {
    const last = Number(localStorage.getItem(PUSH_INVITE_KEY) || 0);
    if (Date.now() - last < 14 * 86400000) return; // "agora não": pergunta de novo em 2 semanas
  } catch {
    /* sem armazenamento: segue */
  }
  if ((await push.state()) !== "off") return;
  pushInvite.shown = true;
  const later = () => {
    try {
      localStorage.setItem(PUSH_INVITE_KEY, String(Date.now()));
    } catch {
      /* ignora */
    }
    card.classList.add("is-leaving");
    setTimeout(() => card.remove(), 250);
  };
  const yes = h("button", { class: "btn btn--primary btn--small", type: "button" }, "Ativar");
  const card = h("div", { class: "push-invite", role: "dialog", "aria-label": "Ativar notificações" },
    h("span", { class: "push-invite__icon" }, icon("bell")),
    h("div", null,
      h("strong", null, isOwner() ? "Saber na hora dos pedidos?" : "Quer ser avisado(a) da resposta?"),
      h("p", null, isOwner()
        ? "Receba um aviso neste aparelho quando chegar um pedido de orçamento ou uma mensagem de cliente."
        : "Avisamos no seu celular ou computador quando a resposta do orçamento chegar.")),
    h("div", { class: "push-invite__actions" },
      h("button", { class: "btn btn--ghost btn--small", type: "button", onclick: later }, "Agora não"), yes));
  yes.addEventListener("click", async () => {
    yes.disabled = true;
    try {
      await push.enable();
      toast("Notificações ativadas! 🔔");
      card.remove();
    } catch (err) {
      toast(err.message, err.status === 0 ? undefined : "error");
      later();
    }
  });
  setTimeout(async () => {
    // Confere de novo: nesse meio-tempo a pessoa pode ter ativado ou saído da conta.
    if (state.user && (await push.state()) === "off") document.body.append(card);
  }, 2500);
}

/** Cartão para ativar, testar e desativar as notificações neste aparelho. */
function pushCard({ owner = false } = {}) {
  const body = h("div", { class: "push-card__body" }, h("p", { class: "muted" }, "Verificando este aparelho…"));
  const card = h("section", { class: "push-card", "aria-label": "Notificações" },
    h("span", { class: "push-card__icon" }, icon("bell")),
    h("div", null, h("h2", null, "Notificações"), body));
  const button = (label, cls, action) => {
    const b = h("button", { class: `btn ${cls} btn--small`, type: "button" }, label);
    b.addEventListener("click", async () => {
      b.disabled = true;
      try {
        await action();
      } catch (err) {
        toast(err.message, err.status === 0 ? undefined : "error");
      } finally {
        b.disabled = false;
        paint();
      }
    });
    return b;
  };
  const paint = async () => {
    const st = await push.state();
    const config = await push.getConfig().catch(() => null);
    const window_ = config ? `das ${config.start_hour}h às ${config.end_hour}h` : "durante o dia";
    const texts = {
      off: owner
        ? "Ative neste aparelho para saber na hora quando chegar um pedido de orçamento ou uma mensagem de cliente."
        : "Receba um aviso neste aparelho quando a resposta do seu orçamento chegar.",
      on: "Ativadas neste aparelho. ✅",
      denied: "As notificações estão bloqueadas neste navegador. Para liberar, toque no cadeado ao lado do endereço do site e permita as notificações.",
      "ios-install": "No iPhone, as notificações funcionam com o site na Tela de Início: toque em Compartilhar e depois em \"Adicionar à Tela de Início\". Abra pelo novo ícone e ative aqui.",
      unsupported: "Este navegador não recebe notificações. Tente no Chrome, Edge, Firefox ou Safari.",
    };
    const actions = h("div", { class: "push-card__actions" });
    if (st === "off") actions.append(button("Ativar notificações", "btn--primary", async () => {
      await push.enable();
      document.querySelector(".push-invite")?.remove();
      toast("Notificações ativadas! 🔔");
    }));
    if (st === "on") actions.append(
      button("Enviar uma de teste", "btn--primary", async () => {
        const r = await api.post("/push/test");
        toast(r.sent ? "Enviada! Ela chega em alguns segundos." : "Não foi possível entregar agora. Tente ativar de novo.");
      }),
      button("Desativar", "btn--ghost", async () => {
        await push.disable();
        toast("Notificações desativadas neste aparelho.");
      }));
    // Já ativadas, bloqueadas ou sem suporte: vira uma linha discreta (o que importa são os pedidos).
    card.classList.toggle("push-card--compact", !owner && st !== "off");
    body.replaceChildren(h("p", null, texts[st]), actions);
  };
  paint();
  return card;
}

const ROUTES = [
  [/^\/$/, () => renderHome()],
  [/^\/(sobre|historia|cardapio|contato)$/, (m) => renderHome(m[1])],
  [/^\/portfolio$/, (m, q) => renderPortfolio(q)],
  [/^\/privacidade$/, () => renderPrivacy()],
  [/^\/termos$/, () => renderTerms()],
  [/^\/cancelamento$/, () => renderRefund()],
  [/^\/portfolio\/(\d+)$/, (m) => renderEvent(Number(m[1]))],
  [/^\/entrar$/, (m, q) => renderAuth("login", q)],
  [/^\/cadastro$/, (m, q) => renderAuth("register", q)],
  [/^\/esqueci$/, () => renderForgot()],
  [/^\/nova-senha$/, () => renderNewPassword()],
  [/^\/orcamento$/, () => renderQuoteForm()],
  [/^\/conta$/, () => renderAccount()],
  [/^\/conta\/pedidos\/(\d+)$/, (m) => renderAccount(Number(m[1]))],
  [/^\/painel$/, () => renderAdmin("pedidos")],
  [/^\/painel\/pedidos\/(\d+)$/, (m) => renderAdmin("pedidos", Number(m[1]))],
  [/^\/painel\/resultados$/, () => go("/painel/gestao")], // endereço antigo
  [/^\/painel\/gestao(?:\/([a-z]+))?$/, (m) => renderAdmin("gestao", m[1])],
  [/^\/painel\/(portfolio|site|avaliacoes|clientes|notificacoes)$/, (m) => renderAdmin(m[1])],
];

let renderSeq = 0;

async function render() {
  cleanups.forEach((fn) => fn());
  cleanups = [];
  document.querySelectorAll("dialog.modal, .lightbox").forEach((el) => el.remove());
  const seq = ++renderSeq;
  const [path, queryString] = currentPath().split("?");
  const query = new URLSearchParams(queryString || "");
  const match = ROUTES.map(([re, fn]) => [path.match(re), fn]).find(([m]) => m);
  if (!match) return renderNotFound();
  await match[1](match[0], query, seq);
}

const isCurrent = (seq) => seq === renderSeq;

async function boot() {
  takeResetCode(); // antes do primeiro pedido ao servidor
  fill(root(), loading());
  try {
    const [site, health] = await Promise.all([api.get("/site"), api.get("/health"), session.restore()]);
    state.site = site;
    state.demo = Boolean(health?.demo);
    document.title = site.business_name;
  } catch (err) {
    fill(root(), retryBox(err.message, () => location.reload()));
    return;
  }
  refreshUnread();
  push.register().then(() => push.sync());
  // Recarregou com uma foto aberta: desfaz a entrada dela, senão o "voltar" pediria dois toques.
  if (history.state?.lightbox) history.back();
  // Tela ou diálogo com alteração não salva: pergunta antes de trocar.
  let shown = location.hash;
  window.addEventListener("beforeunload", (e) => { if (unsaved()) e.preventDefault(); });
  window.addEventListener("hashchange", () => {
    if (unsaved() && !confirm(LOSE_CHANGES)) {
      history.replaceState(history.state, "", shown || "#/");
      return;
    }
    shown = location.hash;
    window.scrollTo(0, 0);
    render();
  });
  render();
}

/* ===================== 4. Site público ===================== */

const EVENT_ICONS = {
  Casamento: '<circle cx="9" cy="14" r="5"/><circle cx="15" cy="14" r="5"/><path d="M10 5l2-2 2 2"/>',
  "Aniversário": '<path d="M4 20h16v-7H4z"/><path d="M4 16c2 1.5 4 1.5 6 0s4-1.5 6 0 3 1 4 0"/><path d="M12 13V9M12 6.5a1 1 0 0 1 0-2c.5.6.5 1.4 0 2z"/>',
  "15 anos": '<path d="M5 18h14l1-9-5 4-3-6-3 6-5-4z"/><path d="M5 21h14"/>',
  Corporativo: '<rect x="3" y="7" width="18" height="13" rx="2"/><path d="M9 7V5h6v2M3 12h18"/>',
  Batizado: '<path d="M4.2 10.6c0-1.7 1.2-2.9 2.8-2.9 1.2 0 2.1.6 2.6 1.6l1.2 2c1.6-.3 3.2.2 4.4 1.3l4.6 1.1-2.7 1.7c-.9 2.3-3.1 3.8-5.8 3.8-3.3 0-5.6-2.4-6-5.4"/><path d="M4.2 10.6L2.3 11.4l2.1.5"/><path d="M10.8 11.5c.3-3.5 2.5-6.2 6.2-7.3 0 3.2-1.4 5.8-4.1 7.6"/><circle cx="6.9" cy="9.9" r=".45" fill="currentColor" stroke="none"/>',
  "Chá de bebê": '<path d="M10.6 6V4.4a1.4 1.4 0 0 1 2.8 0V6"/><rect x="8.5" y="6" width="7" height="2.4" rx="1"/><path d="M9.2 8.4h5.6l.7 2.6v8.3a1.7 1.7 0 0 1-1.7 1.7h-3.6a1.7 1.7 0 0 1-1.7-1.7V11z"/><path d="M11 12.8h2.2M11 15.6h2.2M11 18.2h1.4"/>',
  Formatura: '<path d="M2 9l10-5 10 5-10 5z"/><path d="M6 11v5c3 2 9 2 12 0v-5M22 9v6"/>',
  Outro: '<path d="M12 3l2.2 5.8L20 11l-5.8 2.2L12 19l-2.2-5.8L4 11l5.8-2.2z"/>',
};

function eventIcon(type) {
  const svg = icon("photo");
  svg.innerHTML = EVENT_ICONS[type] || EVENT_ICONS.Outro;
  return svg;
}

const firstName = (name, fallback = "") => (name ? name.split(" ")[0] : fallback);
const NUMBER = new Intl.NumberFormat("pt-BR");

/** Anima a entrada dos blocos marcados com .reveal e os contadores com [data-count]. */
function animateOnScroll(scope = document) {
  const reduce = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
  const items = scope.querySelectorAll(".reveal, [data-count]");
  if (reduce || !("IntersectionObserver" in window)) {
    items.forEach((el) => {
      el.classList.add("is-in");
      if (el.dataset.count) el.textContent = NUMBER.format(Number(el.dataset.count));
    });
    return;
  }
  const observer = new IntersectionObserver((entries) => {
    for (const entry of entries) {
      if (!entry.isIntersecting) continue;
      const el = entry.target;
      observer.unobserve(el);
      el.classList.add("is-in");
      if (el.dataset.count) countUp(el, Number(el.dataset.count));
    }
  }, { rootMargin: "0px 0px -8% 0px", threshold: 0.12 });
  items.forEach((el) => observer.observe(el));
  onLeave(() => observer.disconnect());
}

function countUp(el, target) {
  const start = performance.now();
  const duration = 1400;
  const step = (now) => {
    const t = Math.min(1, (now - start) / duration);
    const eased = 1 - Math.pow(1 - t, 3);
    el.textContent = NUMBER.format(Math.round(target * eased));
    if (t < 1) requestAnimationFrame(step);
  };
  requestAnimationFrame(step);
}

function sectionHead(eyebrow, title, lede, id, center = false) {
  return h("div", { class: `section__head reveal${center ? " section__head--center" : ""}` },
    h("h2", { class: "section__title", id }, title),
    lede && h("p", { class: "section__lede" }, lede));
}

/** Texto longo no celular: mostra o começo e um botão "Ler mais" (no computador, tudo). */
function readMore(prose, text) {
  if ((text || "").length < 400) return prose;
  const box = h("div", { class: "read-more" }, prose);
  const button = h("button", { class: "read-more__btn", type: "button", "aria-expanded": "false" }, "Ler mais");
  button.addEventListener("click", () => {
    const open = box.classList.toggle("is-open");
    button.setAttribute("aria-expanded", String(open));
    button.textContent = open ? "Ler menos" : "Ler mais";
  });
  box.append(button);
  return box;
}

/** Política de privacidade (LGPD), montada com os dados de contato do site. */
function renderNotFound() {
  document.title = `Página não encontrada | ${state.site.business_name}`;
  publicPage(h("section", { class: "section" },
    h("div", { class: "wrap legal prose" },
      h("h1", null, "Não encontramos esta página"),
      h("p", null, "O endereço pode ter mudado ou ter sido digitado errado. Que tal voltar para o início ou ver os eventos que já servimos?"),
      h("p", { class: "legal__actions" },
        h("a", { class: "btn btn--primary", href: "#/" }, "Voltar ao início"),
        " ",
        h("a", { class: "btn btn--ghost", href: "#/portfolio" }, "Ver portfólio")))));
}

const LEGAL_UPDATED = "26 de dezembro de 2026"; // mude junto com TERMS_VERSION (app/legal.py)

/** Identificação da empresa: só mostra o que a administração preencheu (nada inventado). */
function companyLines() {
  const s = state.site;
  const contact = [s.phone && `WhatsApp ${s.phone}`, s.email].filter(Boolean).join(" ou ");
  return {
    identity: [s.legal_name || s.business_name, s.cnpj && `CNPJ ${s.cnpj}`, s.address || s.city].filter(Boolean).join(" · "),
    contact: contact || "o chat do seu pedido de orçamento ou o contato do rodapé",
  };
}

/** Página de texto legal: título, data e seções (texto = parágrafo, lista = marcadores). */
function legalPage(title, intro, sections) {
  const s = state.site;
  document.title = `${title} | ${s.business_name}`;
  publicPage(h("section", { class: "section" },
    h("div", { class: "wrap legal prose" },
      h("h1", null, title),
      h("p", { class: "muted" }, `Atualizada em ${LEGAL_UPDATED}.`),
      h("p", null, intro),
      sections.flatMap(([heading, ...parts]) => [
        h("h2", null, heading),
        ...parts.map((part) => (Array.isArray(part) ? h("ul", null, part.map((li) => h("li", null, li))) : h("p", null, part))),
      ]),
      h("p", { class: "muted" }, companyLines().identity),
      h("p", { class: "legal__actions" },
        h("a", { href: "#/privacidade" }, "Privacidade"), " · ", h("a", { href: "#/termos" }, "Termos de uso"), " · ",
        h("a", { href: "#/cancelamento" }, "Cancelamento e reembolso")))));
}

function renderPrivacy() {
  const s = state.site;
  const { identity, contact } = companyLines();
  legalPage("Política de privacidade",
    `Esta página explica, em linguagem simples e conforme a Lei Geral de Proteção de Dados (LGPD, Lei 13.709/2018), quais dados a ${s.business_name} guarda neste site, para que, por quanto tempo e como você pode controlá-los.`, [
      ["Quem é responsável pelos seus dados",
        `${identity}.`,
        `Dúvidas, pedidos sobre os seus dados e reclamações de privacidade: ${contact}. Quem atende é a própria administração do buffet (encarregada pelo tratamento de dados).`],
      ["Quais dados guardamos e por quê",
        ["Cadastro (nome, e-mail, telefone/WhatsApp, cidade e senha): para criar a sua conta e falar com você. A senha é guardada de forma embaralhada, que nem nós conseguimos ler. Base legal: procedimentos preliminares a um contrato, a seu pedido.",
          "Pedido de orçamento (tipo de festa, data, convidados, local, faixa de investimento, detalhes, mensagens e fotos da conversa): para preparar e acompanhar a proposta. Mesma base legal.",
          s.team_url && "Evento fechado: seu nome, telefone, e-mail, o local, os horários e as observações vão para a agenda interna do buffet, para organizar a equipe. O telefone e o e-mail só aparecem para a administração e para quem vai trabalhar no seu evento. Base legal: execução do contrato.",
          "Comentários e corações no portfólio: aparecem com o seu primeiro nome e a inicial do sobrenome. Base legal: o seu consentimento ao publicar.",
          "A avaliação que você envia após o evento só aparece no site, com seu primeiro nome e a inicial, se você autorizar e o buffet publicar; para tirá-la, fale com o buffet ou exclua a conta.",
          "Notificações no aparelho (endereço técnico do navegador): só se você ativar. Base legal: consentimento, que você retira quando quiser.",
          "Novidades e ideias de festa por notificação: só se você marcar a caixa específica, que nunca vem marcada. Base legal: consentimento.",
          "Endereço IP: usado na hora para limitar tentativas de senha e barrar acessos suspeitos, e pode constar nos registros de acesso da hospedagem. Base legal: legítimo interesse em manter o site seguro."].filter(Boolean),
        "Não coletamos CPF, dados de cartão, localização nem dados sensíveis. Pedimos só o necessário para o orçamento.",
        "Quando um evento é fechado, o buffet registra o nome do cliente e os valores na sua contabilidade. Esses registros financeiros são mantidos pelo prazo da lei (5 anos) mesmo que você exclua a conta."],
      ["Com quem os dados são compartilhados",
        "Não vendemos seus dados e não os usamos para propaganda de terceiros. Eles ficam com empresas que prestam o serviço técnico em nosso nome (operadores):",
        ["Render Services, Inc.: hospedagem do site e do banco de dados (servidores fora do Brasil, o que caracteriza transferência internacional de dados, feita para a prestação deste serviço).",
          "Serviços de notificação do navegador (Google, Mozilla, Apple ou Microsoft, conforme o seu aparelho): recebem apenas o endereço técnico e o conteúdo da notificação, e só se você ativar.",
          "Dropbox, Inc.: guarda a cópia de segurança do banco de dados quando o sistema roda em computador do buffet (servidores fora do Brasil).",
          s.reset_by_email && "Provedor de e-mail do buffet: recebe o seu endereço de e-mail para entregar o link de senha nova, só quando você pede."].filter(Boolean),
        "Os links para WhatsApp e Instagram abrem os serviços deles; ao clicar, valem as regras de privacidade de cada um. Este site não usa Google Analytics, Meta Pixel, anúncios nem outros rastreadores."],
      ["Cookies e armazenamento no aparelho",
        "O site usa um único cookie, essencial, chamado seguranca: ele só é gravado se o seu acesso passar pela verificação de segurança, comprova que ela foi feita e vale por até 24 horas. Além dele, o site guarda no seu navegador apenas: o acesso à sua conta (para você continuar logado), o lembrete de que você já viu o aviso de privacidade ou o convite de notificações, e o rascunho do cadastro e do pedido de orçamento enquanto a aba está aberta. São itens essenciais ao funcionamento e não rastreiam você. As fontes de letra são servidas pelo próprio site."],
      ["Por quanto tempo guardamos",
        ["Pedidos que não fecharam: 12 meses depois da última mensagem, e depois são apagados.",
          "Pedidos fechados: 5 anos depois da última mensagem (prazo fiscal e de defesa do consumidor).",
          "Contas que nunca pediram orçamento nem comentaram: 24 meses, e depois são apagadas.",
          "Conta excluída por você: apagamos na hora a conta, os pedidos, as conversas, as fotos enviadas, os comentários e as notificações, exceto os registros financeiros acima. De um evento já fechado fica só o registro sem os seus dados (data, tipo de festa, número de convidados e faixa de investimento).",
          s.team_url && "Na agenda interna do buffet, a exclusão da conta também apaga seu nome, telefone, e-mail, o endereço e as observações enviadas pelo site. Se ela estiver desligada na hora, isso acontece assim que voltar a funcionar.",
          "Cópias de segurança: só as mais recentes são guardadas (no máximo 30); o que foi apagado some delas conforme são substituídas."].filter(Boolean)],
      ["Seus direitos (LGPD, art. 18)",
        "Você pode, a qualquer momento e sem custo:",
        ["confirmar que tratamos seus dados e acessá-los: em Minha conta, botão Baixar meus dados (arquivo que serve também para portabilidade);",
          "corrigir dados incompletos ou errados: em Minha conta, Meus dados;",
          "apagar a conta e os dados: em Minha conta, Excluir minha conta;",
          "retirar o consentimento de notificações e novidades: em Minha conta;",
          "saber com quem compartilhamos os dados (a lista está acima) e pedir revisão de qualquer decisão: pelo contato acima."],
        `Se preferir, peça por ${contact}. Respondemos em até 15 dias. Você também pode reclamar à Autoridade Nacional de Proteção de Dados (ANPD), em gov.br/anpd.`],
      ["Segurança",
        "O site usa conexão segura (HTTPS), limita tentativas de senha, guarda as senhas embaralhadas e cada cliente só enxerga os próprios pedidos. As fotos enviadas têm a localização (GPS) removida. Nenhum sistema é 100% imune a falhas: se houver um incidente que afete seus dados, avisaremos você e a ANPD, como a lei exige."],
      ["Crianças e adolescentes", "O site é para maiores de 18 anos, que contratam eventos. Se um menor criar conta por engano, pedimos que um responsável nos avise para apagarmos."],
      ["Mudanças nesta política", "Se algo mudar de forma relevante, atualizamos a data no topo desta página e, quando necessário, pedimos um novo aceite."],
    ]);
}

function renderTerms() {
  const s = state.site;
  const { contact } = companyLines();
  legalPage("Termos de uso",
    `Estas são as regras para usar o site da ${s.business_name}. Ao criar uma conta você declara que leu e concorda com elas e com a Política de privacidade.`, [
      ["O que o site oferece",
        "Apresentação do buffet, portfólio de eventos, pedido de orçamento sem custo e conversa com a administração. O site não vende nem cobra nada: não há pagamento, assinatura ou renovação automática por aqui."],
      ["Orçamento não é contrato",
        "O pedido de orçamento e a conversa não obrigam nenhum dos lados. O evento só é contratado quando você aceita a proposta enviada pelo buffet, que traz o valor total, o que está incluído, as formas de pagamento e as condições de cancelamento. O valor não muda depois do seu aceite, e o site nunca cobra nada além do que consta na proposta."],
      ["Sua conta",
        ["Informe dados verdadeiros e mantenha a senha em segredo; você responde pelo que for feito com a sua conta.",
          "Você pode excluir a conta quando quiser, em Minha conta.",
          "Podemos suspender contas usadas para spam, ofensas ou fraude."]],
      ["O que você publica",
        "Comentários e fotos que você enviar devem ser seus (ou autorizados) e respeitar as pessoas. Ao comentar no portfólio, você autoriza a exibição do texto com o seu primeiro nome e a inicial do sobrenome. Podemos remover conteúdo ofensivo, ilegal ou que viole direitos de terceiros. Não envie fotos de terceiros sem permissão."],
      ["Fotos, textos e marca do site",
        `As fotos, os textos e a marca são da ${s.business_name} ou usados com autorização, e não podem ser copiados ou usados por terceiros sem permissão por escrito.`],
      ["Disponibilidade",
        "Fazemos o possível para manter o site no ar, mas não prometemos funcionamento ininterrupto: pode haver paradas para manutenção ou por falhas de terceiros. Para datas próximas ou assuntos urgentes, fale também pelo WhatsApp ou pelo telefone."],
      ["Responsabilidade",
        "As informações do site são de apresentação. Valores, cardápio e disponibilidade de datas valem apenas quando confirmados na proposta. Nada aqui limita direitos que o Código de Defesa do Consumidor garante a você."],
      ["Lei aplicável e foro", "Valem as leis do Brasil. Em caso de conflito, você pode escolher o foro do seu domicílio (Código de Defesa do Consumidor, art. 101, I)."],
      ["Fale com a gente", `Dúvidas sobre estes termos: ${contact}.`],
    ]);
}

function renderRefund() {
  const s = state.site;
  const { contact } = companyLines();
  legalPage("Cancelamento e reembolso",
    "Como funciona desistir do pedido de orçamento ou de um evento já contratado com a " + s.business_name + ".", [
      ["Pedido de orçamento", "É gratuito e não obriga. Você pode parar a conversa ou excluir a sua conta a qualquer momento, sem nenhum custo."],
      ["Evento contratado",
        "As regras do seu evento (sinal, prazos de cancelamento, remarcação e eventual multa) ficam escritas na proposta que você aceitou, antes de qualquer pagamento. Elas valem para aquele evento."],
      ["Direito de arrependimento",
        "Quando a contratação é feita a distância (pelo site, chat ou telefone), você pode desistir em até 7 dias a contar do aceite da proposta ou do primeiro pagamento, com devolução integral dos valores já pagos, como prevê o art. 49 do Código de Defesa do Consumidor."],
      ["Sem assinatura e sem renovação automática", "Não existem planos, mensalidades ou renovações automáticas. Cada evento é contratado uma única vez."],
      ["Como pedir", `Fale por ${contact} ou pelo chat do seu pedido, informando o evento. A resposta e o reembolso seguem o prazo combinado na proposta e a lei.`],
    ]);
}

/** Quem entrou é recebido pelo nome, com o que há de novo nos pedidos. */
async function welcomeBar() {
  if (!state.user) return;
  const hero = document.querySelector("main .hero");
  if (!hero) return;
  const name = firstName(state.user.name);
  const bar = (text, href, action) => h("div", { class: "welcome" },
    h("div", { class: "wrap welcome__inner" },
      h("p", null, text),
      h("a", { class: "btn btn--primary btn--small", href }, action)));
  if (isOwner()) {
    hero.after(bar("Você está vendo o site como os clientes veem.", "#/painel", "Ir para o painel"));
    return;
  }
  let quotes = [];
  try {
    quotes = await api.get("/quotes");
  } catch {
    return;
  }
  if (!document.body.contains(hero)) return; // a pessoa já mudou de página
  const chef = firstName(state.site.owner_name, "A gente");
  const answered = quotes.find((q) => q.unread > 0);
  const latest = quotes[0];
  hero.after(answered
    ? bar(h("span", null, `Olá, ${name}! `, h("strong", null, `${chef} respondeu o seu pedido de ${answered.event_type}.`)), `#/conta/pedidos/${answered.id}`, "Ver conversa")
    : latest
      ? bar(`Olá, ${name}! Seu pedido de ${latest.event_type} está: ${STATUS[latest.status] || latest.status}.`, `#/conta/pedidos/${latest.id}`, "Ver meu pedido")
      : bar(`Olá, ${name}! Que tal contar sobre o seu evento?`, "#/orcamento", "Pedir orçamento"));
}

async function renderHome(anchor) {
  const s = state.site;
  document.title = `${s.business_name} | ${s.tagline || "Buffet"}`;
  const occasions = h("div", { class: "occasions" });
  const menuSlot = h("section", { class: "section menu", id: "cardapio", "aria-labelledby": "t-cardapio" });
  const featured = h("div", { class: "featured" }, loading());
  const years = s.founded_year ? new Date().getFullYear() - s.founded_year : 0;
  const ownerFirst = firstName(s.owner_name, "a gente");

  // Só números que impressionam: os pequenos ficam escondidos até crescerem.
  const stats = [
    years > 0 && [years, years === 1 ? "ano de história" : "anos de história"],
    s.stats.events >= 10 && [s.stats.events, "eventos no portfólio"],
    s.stats.guests >= 300 && [s.stats.guests, "convidados servidos"],
    s.stats.photos >= 30 && [s.stats.photos, "fotos para você conhecer"],
  ].filter(Boolean);

  const marqueeWords = [...new Set(s.event_types.filter((t) => t !== "Outro"))];
  const marqueeRow = () => h("div", { class: "marquee__row", "aria-hidden": "true" },
    marqueeWords.map((w) => [h("span", null, w), h("span", { class: "marquee__dot" }, "✦")]));

  const paragraphsWithCap = (text) => {
    const ps = paragraphs(text);
    if (ps[0]) ps[0].classList.add("dropcap");
    return ps;
  };

  publicPage([
    h("section", { class: `hero${s.hero_image_id ? "" : " hero--plain"}`, "aria-label": "Apresentação" },
      s.hero_image_id ? h("img", { class: "hero__img", src: media(s.hero_image_id), alt: "", fetchpriority: "high" }) : null,
      h("div", { class: "wrap hero__content" },
        s.tagline && h("p", { class: "hero__eyebrow" }, h("span", null, s.tagline)),
        h("h1", { class: "hero__title" }, s.hero_title || s.business_name),
        s.hero_text && h("p", { class: "hero__text" }, s.hero_text),
        h("div", { class: "hero__actions" },
          h("a", { class: "btn btn--primary btn--lg", href: "#/orcamento" }, "Agendar evento"),
          h("a", { class: "btn btn--outline-light btn--lg", href: "#/portfolio" }, "Ver portfólio"))),
      h("a", { class: "hero__scroll", href: "#/sobre" }, h("span", null, "Conheça"), icon("down"))),

    stats.length > 0 && h("section", { class: "stats", "aria-label": "Em números" },
      h("div", { class: "wrap stats__grid" },
        stats.map(([n, label]) => h("div", { class: "stat reveal" },
          h("strong", { class: "stat__n", "data-count": n }, "0"),
          h("span", { class: "stat__label" }, label))))),

    marqueeWords.length > 2 && h("div", { class: "marquee" },
      h("span", { class: "marquee__label" }, "Atendemos"),
      h("p", { class: "sr-only" }, `Atendemos: ${marqueeWords.join(", ")}.`),
      h("div", { class: "marquee__window", "aria-hidden": "true" },
        marqueeRow())),

    h("section", { class: "section", id: "sobre", "aria-labelledby": "t-sobre" },
      h("div", { class: "wrap" },
        h("div", { class: "about" },
          s.owner_image_id && h("figure", { class: "about__photo reveal" },
            img(s.owner_image_id, s.owner_name),
            s.founded_year && h("figcaption", { class: "about__badge" }, h("small", null, "Desde"), s.founded_year)),
          h("div", { class: "about__text reveal" },
            h("h2", { class: "about__name", id: "t-sobre" }, s.owner_name || "Sobre mim"),
            s.owner_role && h("p", { class: "about__role" }, s.owner_role),
            readMore(h("div", { class: "prose" }, paragraphsWithCap(s.bio)), s.bio),
            s.owner_name && h("p", { class: "signature" }, firstName(s.owner_name)))),
        s.bio_photos.length > 0 && h("div", { class: `collage collage--${Math.min(s.bio_photos.length, 3)}` },
          s.bio_photos.map((p) => h("figure", { class: "reveal" }, img(p.image_id, p.caption), p.caption && h("figcaption", null, p.caption)))))),

    h("section", { class: "section section--sand", id: "historia", "aria-labelledby": "t-historia" },
      h("div", { class: "wrap history" },
        h("div", { class: "history__text reveal" },
          s.founded_year && h("p", { class: "history__year" }, h("small", null, "Desde"), s.founded_year),
          h("h2", { class: "section__title", id: "t-historia" }, s.history_title || "Nossa história"),
          readMore(h("div", { class: "prose" }, paragraphs(s.history)), s.history)),
        s.history_image_id && h("figure", { class: "history__img reveal" }, img(s.history_image_id, "")))),

    h("section", { class: "section", "aria-labelledby": "t-ocasioes" },
      h("div", { class: "wrap" },
        sectionHead("Para cada ocasião", "Do brinde ao último doce", "Cardápio, montagem e serviço pensados para o tipo de festa que você vai receber.", "t-ocasioes"),
        occasions)),

    menuSlot,

    s.included.length > 0 && h("section", { class: "section section--dark incl", "aria-labelledby": "t-inclui" },
      h("div", { class: "wrap incl__grid" },
        h("div", { class: "incl__lead reveal" },
          h("h2", { id: "t-inclui" }, "O que está incluído"),
          h("p", null, "Você cuida dos convidados; o resto é com a gente."),
          h("a", { class: "btn btn--light", href: "#/orcamento" }, "Agendar evento")),
        h("ul", { class: "incl__list" }, s.included.map((item) => h("li", { class: "incl__item reveal" },
          h("span", { class: "incl__mark", "aria-hidden": "true" }),
          h("div", null, h("h3", null, item.title), item.text && h("p", null, item.text))))))),

    h("section", { class: "section section--tight", "aria-labelledby": "t-portfolio" },
      h("div", { class: "wrap" },
        h("div", { class: "section__row" },
          sectionHead("Portfólio", "Eventos que já servimos", null, "t-portfolio"),
          h("a", { class: "link-arrow reveal", href: "#/portfolio" }, "Ver todos os eventos", icon("right"))),
        featured)),

    s.testimonials.length > 0 && h("section", { class: "section section--sand", "aria-labelledby": "t-depoimentos" },
      h("div", { class: "wrap" },
        sectionHead("Quem já festejou com a gente", "O que dizem os clientes", null, "t-depoimentos"),
        h("div", { class: "quotes-grid" }, s.testimonials.map((t) => h("figure", { class: "testimonial reveal" },
          h("blockquote", null, h("p", null, t.text)),
          h("figcaption", null, h("strong", null, t.name), t.event && h("span", null, t.event))))))),

    h("section", { class: "section section--dark", "aria-labelledby": "t-como" },
      h("div", { class: "wrap" },
        sectionHead("Orçamento", "Como pedir o seu orçamento", "A conversa acontece aqui no site e fica guardada na sua conta. Nada de mensagem perdida.", "t-como"),
        h("ol", { class: "steps" },
          state.user
            ? h("li", { class: "step step--done reveal" }, h("h3", null, "Sua conta está pronta"), h("p", null, "Você já entrou. Agora é só contar sobre o evento."))
            : h("li", { class: "step reveal" }, h("h3", null, "Crie sua conta"), h("p", null, "Nome, e-mail, telefone e cidade. Leva um minuto.")),
          h("li", { class: "step reveal" }, h("h3", null, "Conte sobre o evento"), h("p", null, "Tipo de festa, data, convidados, local e o que você imagina.")),
          h("li", { class: "step reveal" }, h("h3", null, `Converse com ${ownerFirst}`), h("p", null, "A resposta chega aqui mesmo, com aviso no celular."))),
        state.user && !isOwner() && h("div", { class: "steps__cta reveal" },
          h("a", { class: "btn btn--light btn--lg", href: "#/orcamento" }, "Pedir orçamento agora")))),

    s.faq.length > 0 && h("section", { class: "section", "aria-labelledby": "t-faq" },
      h("div", { class: "wrap faq" },
        sectionHead("Dúvidas", "Perguntas frequentes", null, "t-faq"),
        h("div", { class: "faq__list" }, s.faq.map((item) => h("details", { class: "faq__item reveal" },
          h("summary", null, item.question),
          h("div", { class: "prose" }, paragraphs(item.answer))))))),

    h("section", { class: "cta-band", "aria-labelledby": "t-cta" },
      (s.hero_image_id || s.history_image_id) && h("img", { src: media(s.hero_image_id || s.history_image_id), alt: "", loading: "lazy" }),
      h("div", { class: "wrap cta-band__inner reveal" },
        h("h2", { id: "t-cta" }, "Conte como você imagina a sua festa"),
        h("a", { class: "btn btn--light btn--lg", href: "#/orcamento" }, "Agendar evento"))),
  ], { over: Boolean(s.hero_image_id) });

  animateOnScroll();
  const menuReady = renderMenu(menuSlot);
  welcomeBar();

  let events = [];
  try {
    events = await api.get("/events", { limit: 200 });
  } catch {
    /* mostra o vazio abaixo */
  }
  const byType = new Map();
  for (const e of events) {
    if (!byType.has(e.event_type)) byType.set(e.event_type, { cover: null, count: 0 });
    const t = byType.get(e.event_type);
    t.count += 1;
    t.cover ||= e.photos[0]?.image_id;
  }
  occasions.classList.add(`occasions--${Math.min(byType.size || s.event_types.length, 6)}`);
  fill(occasions, byType.size
    ? [...byType.entries()].slice(0, 6).map(([type, info]) => h("a", { class: "occasion reveal", href: `#/portfolio?tipo=${encodeURIComponent(type)}` },
      info.cover && img(info.cover, ""),
      h("div", { class: "occasion__body" },
        h("span", { class: "occasion__icon" }, eventIcon(type)),
        h("h3", null, type),
        h("p", null, plural(info.count, "evento", "eventos"), " no portfólio"))))
    : s.event_types.slice(0, 6).map((type) => h("div", { class: "occasion occasion--plain reveal" },
      h("div", { class: "occasion__body" }, h("span", { class: "occasion__icon" }, eventIcon(type)), h("h3", null, type)))));

  fill(featured, events.length
    ? events.slice(0, 3).map((e, i) => eventCard(e, i === 0 ? "card--wide" : ""))
    : h("div", { class: "empty" }, "Os primeiros eventos aparecem aqui em breve."));
  animateOnScroll(occasions.parentElement);
  animateOnScroll(featured);
  if (anchor) {
    await menuReady; // cardápio e ocasiões já ocupam o lugar certo: só agora a página tem a altura final
    requestAnimationFrame(() => (anchor === "cardapio" ? menuSlot : document.getElementById(anchor))?.scrollIntoView());
  }
}

/* ---------- Cardápio (página inicial) ---------- */

const MENU_BRL = new Intl.NumberFormat("pt-BR", { style: "currency", currency: "BRL", maximumFractionDigits: 0 });

async function renderMenu(slot) {
  let menu;
  try {
    menu = await api.get("/menu");
  } catch {
    slot.remove();
    return;
  }
  if (!menu.packages.length && !menu.dishes.length) return slot.remove();
  let current = 0;
  const panel = h("div", { class: "menu__panel", role: "tabpanel", id: "menu-painel" });
  const tabs = h("div", { class: "menu__tabs", role: "tablist", "aria-label": "Pacotes de buffet" });

  const paintTabs = () => fill(tabs, menu.packages.map((p, i) => h("button", {
    class: "menu__tab", type: "button", role: "tab", id: `menu-tab-${i}`, "aria-controls": "menu-painel",
    "aria-selected": String(i === current), tabindex: i === current ? "0" : "-1",
    onclick: () => { current = i; paintTabs(); paintPanel(); },
    onkeydown: (e) => {
      const step = { ArrowRight: 1, ArrowLeft: -1 }[e.key];
      if (!step) return;
      current = (current + step + menu.packages.length) % menu.packages.length;
      paintTabs(); paintPanel();
      tabs.children[current].focus();
    },
  }, h("strong", null, p.name), p.subtitle && h("span", null, p.subtitle))));

  const paintPanel = () => {
    const p = menu.packages[current];
    if (!p) return fill(panel);
    panel.setAttribute("aria-labelledby", `menu-tab-${current}`);
    const minPrice = p.prices.length ? Math.min(...p.prices.map((x) => x.value)) : null;
    fill(panel,
      h("figure", { class: "menu__photo" },
        p.image ? h("img", { src: media(p.image), alt: `${p.name}: ${p.subtitle}`, loading: "lazy" }) : h("div", { class: "menu__noimg" }),
        minPrice !== null && h("figcaption", null, h("small", null, "a partir de"), MENU_BRL.format(minPrice), h("small", null, "por pessoa"))),
      h("div", { class: "menu__body" },
        h("p", { class: "eyebrow" }, p.name),
        h("h3", { class: "menu__title" }, p.subtitle || p.name),
        p.description && h("p", { class: "menu__desc" }, p.description),
        p.prices.length > 0 && h("div", { class: "menu__prices" },
          h("ul", null, p.prices.map((x) => h("li", null, h("span", null, `com ${x.label}`), h("strong", null, MENU_BRL.format(x.value))))),
          menu.price_note && h("p", null, menu.price_note)),
        h("div", { class: "menu__courses" }, p.sections.map((sec) => h("section", { class: "menu__course" },
          h("h4", null, sec.title),
          sec.groups.map((g) => h("div", { class: "menu__group" },
            g.title && h("h5", null, g.title),
            h("ul", { class: g.items.length > 6 ? "menu__list menu__list--cols" : "menu__list" }, g.items.map((it) => h("li", null, it)))))))),
        h("a", { class: "btn btn--primary", href: "#/orcamento" }, `Pedir orçamento do ${p.name}`)));
  };

  const cocktails = menu.cocktails.length > 0 && h("div", { class: "menu__box menu__box--drinks reveal" },
    h("h3", null, "Bebidas e coquetéis"),
    menu.drinks.length > 0 && h("p", { class: "menu__muted" }, menu.drinks.join(" · ")),
    h("ul", { class: "menu__cocktails" }, menu.cocktails.map((c) => h("li", null, h("strong", null, c.name), c.text && h("span", null, c.text)))));
  const info = (menu.included.length || menu.notes.length) && h("div", { class: "menu__box reveal" },
    menu.included.length > 0 && [h("h3", null, "Incluso em todos"), h("ul", { class: "menu__checks" }, menu.included.map((t) => h("li", null, t)))],
    menu.notes.length > 0 && [h("h3", null, "Bom saber"), h("ul", { class: "menu__notes" }, menu.notes.map((t) => h("li", null, t)))]);
  const dishes = menu.dishes.length > 0 && h("div", { class: "menu__dishes" },
    h("div", { class: "menu__dishes-head" },
      h("h3", null, "Pratos à escolha"),
      h("p", null, "Monte o seu cardápio com a chef. ", menu.dishes_note)),
    h("div", { class: "menu__dish-grid" }, menu.dishes.map((d) => h("details", { class: "menu__dish" },
      h("summary", null, h("span", null, d.title), h("small", null, plural(d.items.length, "opção", "opções"))),
      h("ul", null, d.items.map((it) => h("li", null, it)))))));

  fill(slot, h("div", { class: "wrap" },
    sectionHead("Cardápio", "Nossos buffets", menu.intro, "t-cardapio", true),
    menu.packages.length > 0 && h("div", { class: "menu__packages" }, tabs, panel),
    h("div", { class: "menu__extras" }, cocktails, info),
    dishes));
  paintTabs();
  paintPanel();
  animateOnScroll(slot);
}

function eventCard(e, extra = "", level = "h3") {
  const cover = e.photos[0]?.image_id;
  const meta = [e.event_date && fmtMonth(e.event_date), e.guests && plural(e.guests, "convidado", "convidados")].filter(Boolean).join(" · ");
  return h("a", { class: `card reveal ${extra}`, href: `#/portfolio/${e.id}` },
    h("div", { class: "card__img" },
      cover ? img(cover, e.title) : h("div", { class: "loading" }, icon("photo")),
      h("div", { class: "card__overlay" },
        h("span", { class: "card__type" }, e.event_type),
        h(level, { class: "card__title" }, e.title),
        meta && h("p", { class: "card__meta" }, meta)),
      e.photos.length > 1 && h("span", { class: "card__count" }, icon("photo"), e.photos.length),
      (e.likes > 0 || e.comments > 0) && h("span", { class: "card__reactions", "aria-label": `${plural(e.likes, "coração", "corações")}, ${plural(e.comments, "comentário", "comentários")}` },
        e.likes > 0 && h("span", null, icon("heart"), e.likes),
        e.comments > 0 && h("span", null, icon("chat"), e.comments))));
}

async function renderPortfolio(query) {
  document.title = `Portfólio | ${state.site.business_name}`;
  const chips = h("div", { class: "chips", role: "group", "aria-label": "Filtrar por tipo de evento" });
  const grid = h("div", { class: "event-grid" }, loading());
  publicPage(h("div", { class: "wrap", style: "padding-bottom:96px" },
    h("div", { class: "page-head page-head--center" },
      h("h1", null, "Eventos que ", h("em", null, "já servimos")),
      h("p", { class: "section__lede" }, "Clique em um evento para ver todas as fotos.")),
    chips, grid));

  let all;
  try {
    all = await api.get("/events", { limit: 200 });
  } catch (err) {
    fill(grid, h("div", { class: "empty" }, err.message));
    return;
  }
  const types = [...new Set(all.map((e) => e.event_type))];
  let current = types.includes(query?.get("tipo")) ? query.get("tipo") : "";
  const draw = () => {
    fill(chips, ["", ...types].map((t) => h("button", {
      class: "chip", type: "button", "aria-pressed": String(current === t),
      onclick: () => {
        current = t;
        history.replaceState(null, "", t ? `#/portfolio?tipo=${encodeURIComponent(t)}` : "#/portfolio");
        draw();
      },
    }, t || "Todos", h("small", null, t ? all.filter((e) => e.event_type === t).length : all.length))));
    const list = all.filter((e) => !current || e.event_type === current);
    fill(grid, list.length ? list.map((e) => eventCard(e, "", "h2")) : h("div", { class: "empty" }, "Nenhum evento publicado ainda."));
    animateOnScroll(grid);
  };
  draw();
}

async function renderEvent(id) {
  const area = h("div", null, loading());
  publicPage(area);
  let e, all;
  try {
    [e, all] = await Promise.all([api.get(`/events/${id}`), api.get("/events", { limit: 200 }).catch(() => [])]);
  } catch (err) {
    fill(area, h("div", { class: "wrap", style: "padding:80px 0" },
      h("div", { class: "empty" }, err.message, h("a", { class: "btn btn--ghost", href: "#/portfolio" }, "Voltar ao portfólio"))));
    return;
  }
  document.title = `${e.title} | ${state.site.business_name}`;
  const photos = e.photos.map((p) => p.image_id);
  const index = all.findIndex((x) => x.id === e.id);
  const prev = index > 0 ? all[index - 1] : null;
  const next = index >= 0 && index < all.length - 1 ? all[index + 1] : null;

  fill(area,
    h("header", { class: `event-hero${photos[0] ? "" : " event-hero--plain"}` },
      photos[0] && h("img", { src: media(photos[0]), alt: "" }),
      h("div", { class: "wrap event-hero__content" },
        h("a", { class: "back back--light", href: "#/portfolio" }, icon("left"), "Portfólio"),
        h("p", { class: "eyebrow" }, e.event_type),
        h("h1", null, e.title),
        h("ul", { class: "facts" },
          e.event_date && h("li", null, h("small", null, "Data"), fmtDate(e.event_date)),
          e.guests && h("li", null, h("small", null, "Convidados"), NUMBER.format(e.guests)),
          e.location && h("li", null, h("small", null, "Local"), e.location),
          photos.length > 0 && h("li", null, h("small", null, "Fotos"), photos.length)))),
    h("div", { class: "wrap event" },
      e.description && h("div", { class: "event__desc reveal" }, h("div", { class: "prose prose--lg" }, paragraphs(e.description))),
      photos.length ? h("div", { class: "masonry masonry--photos" },
        photos.map((imageId, i) => h("button", {
          class: "photo reveal", type: "button", "aria-label": `Ampliar foto ${i + 1} de ${photos.length}`,
          onclick: () => lightbox(photos, i, e.title),
        }, img(imageId, `${e.title}, foto ${i + 1}`)))) : null,
      reactionsSection(e),
      (prev || next) && h("nav", { class: "pager-events", "aria-label": "Outros eventos" },
        prev ? h("a", { href: `#/portfolio/${prev.id}` }, h("small", null, "Anterior"), prev.title) : h("span"),
        next ? h("a", { href: `#/portfolio/${next.id}`, class: "is-next" }, h("small", null, "Próximo"), next.title) : h("span")),
      h("div", { class: "cta reveal" },
        h("h2", null, "Quer uma festa assim?"),
        h("a", { class: "btn btn--light", href: "#/orcamento" }, "Agendar evento"))));
  animateOnScroll(area);
}

/* Corações e comentários de um evento do portfólio. Ver é livre; reagir pede a conta. */
function reactionsSection(e) {
  const loginLink = (label) => h("a", { class: "btn btn--primary btn--small", href: `#/entrar?volta=${encodeURIComponent(currentPath())}` }, label);
  const heartCount = h("b");
  const heart = h("button", { class: "heart-btn", type: "button" }, icon("heart"), h("span", null, "Amei"), heartCount);
  const paintHeart = () => {
    heart.classList.toggle("is-on", e.liked);
    heart.setAttribute("aria-pressed", String(e.liked));
    heart.setAttribute("aria-label", `${e.liked ? "Tirar o coração" : "Deixar um coração"} (${plural(e.likes, "coração", "corações")})`);
    heartCount.textContent = e.likes ? NUMBER.format(e.likes) : "";
  };
  paintHeart();
  heart.addEventListener("click", async () => {
    if (!state.user) {
      toast("Entre na sua conta para deixar um coração.");
      go(`/entrar?volta=${encodeURIComponent(currentPath())}`);
      return;
    }
    // Responde na hora e confirma com o servidor; se falhar, volta como estava.
    const before = { liked: e.liked, likes: e.likes };
    e.liked = !e.liked;
    e.likes += e.liked ? 1 : -1;
    paintHeart();
    if (e.liked) {
      heart.classList.remove("is-pop");
      void heart.offsetWidth;
      heart.classList.add("is-pop");
    }
    try {
      const r = await (e.liked ? api.put(`/events/${e.id}/like`) : api.del(`/events/${e.id}/like`));
      Object.assign(e, r);
    } catch (err) {
      Object.assign(e, before);
      if (err.status !== 401) toast(err.message, "error");
    }
    paintHeart();
  });

  const countLabel = h("span", { class: "reactions__count" });
  const list = h("ol", { class: "comments" });
  const empty = h("p", { class: "comments__empty" }, "Ainda não há comentários. Conte o que achou deste evento!");
  let total = e.comments;
  const paintCount = () => {
    countLabel.replaceChildren(icon("chat"), total ? plural(total, "comentário", "comentários") : "Nenhum comentário");
    empty.hidden = total > 0;
  };
  paintCount();

  const commentItem = (c) => {
    const remove = c.can_delete && h("button", { class: "comment__delete", type: "button" }, "Apagar");
    const item = h("li", { class: `comment${c.from_owner ? " comment--owner" : ""}` },
      h("span", { class: "comment__avatar", "aria-hidden": "true" }, c.from_owner ? brandInitial() : c.author.charAt(0).toUpperCase()),
      h("div", { class: "comment__main" },
        h("p", { class: "comment__head" },
          h("b", null, c.author),
          c.from_owner && h("span", { class: "comment__badge" }, state.site.business_name),
          h("time", { datetime: c.created_at, title: new Date(c.created_at).toLocaleString("pt-BR") }, relative(c.created_at)),
          remove),
        h("p", { class: "comment__body" }, c.body)));
    if (remove) remove.addEventListener("click", async () => {
      if (remove.dataset.confirm !== "1") {
        remove.dataset.confirm = "1";
        remove.textContent = "Confirmar";
        setTimeout(() => { remove.dataset.confirm = ""; remove.textContent = "Apagar"; }, 4000);
        return;
      }
      try {
        await api.del(`/comments/${c.id}`);
        item.remove();
        total -= 1;
        paintCount();
        toast("Comentário apagado.");
      } catch (err) {
        if (err.status !== 401) toast(err.message, "error");
      }
    });
    return item;
  };

  let composer;
  if (state.user) {
    const text = h("textarea", { class: "input", name: "body", rows: "2", maxlength: "1000", placeholder: isOwner() ? "Responder como " + state.site.business_name + "…" : "Escreva seu comentário ou feedback…", "aria-label": "Comentário" });
    const send = h("button", { class: "btn btn--primary", type: "submit" }, "Comentar");
    composer = h("form", { class: "comment-form" },
      h("span", { class: "comment__avatar", "aria-hidden": "true" }, isOwner() ? brandInitial() : state.user.name.charAt(0).toUpperCase()),
      h("div", { class: "comment-form__main" }, text,
        h("div", { class: "comment-form__foot" },
          h("small", { class: "muted" }, isOwner() ? "Sua resposta aparece com o selo do buffet." : "Aparece com seu primeiro nome e a inicial do sobrenome."),
          send)));
    composer.addEventListener("submit", async (ev) => {
      ev.preventDefault();
      const body = text.value.trim();
      if (!body) {
        text.focus();
        return;
      }
      send.disabled = true;
      try {
        const c = await api.post(`/events/${e.id}/comments`, { body });
        list.append(commentItem(c));
        total += 1;
        paintCount();
        text.value = "";
        toast("Comentário publicado. Obrigado!");
      } catch (err) {
        if (err.status !== 401) toast(err.message, "error");
      } finally {
        send.disabled = false;
      }
    });
  } else {
    composer = h("div", { class: "comment-login" },
      h("p", null, "Entre na sua conta para deixar um coração ou comentar."),
      h("div", { class: "comment-login__actions" },
        loginLink("Entrar"),
        h("a", { class: "btn btn--ghost btn--small", href: `#/cadastro?volta=${encodeURIComponent(currentPath())}` }, "Criar conta")));
  }

  const section = h("section", { class: "reactions reveal", "aria-label": "Reações e comentários" },
    h("div", { class: "reactions__bar" }, heart, countLabel),
    h("h2", { class: "reactions__title" }, "Comentários"),
    empty, list, composer);

  api.get(`/events/${e.id}/comments`).then((comments) => {
    total = comments.length;
    list.replaceChildren(...comments.map(commentItem));
    paintCount();
  }).catch(() => {
    empty.textContent = "Não foi possível carregar os comentários agora.";
    empty.hidden = false;
  });
  return section;
}

const brandInitial = () => (state.site.business_name || "B").charAt(0).toUpperCase();

function lightbox(ids, start, title) {
  let index = start;
  const picture = h("img", { alt: "" });
  const counter = h("span");
  const thumbs = h("div", { class: "lightbox__thumbs" },
    ids.map((id, i) => h("button", { type: "button", "aria-label": `Foto ${i + 1}`, onclick: () => { index = i; show(); } }, h("img", { src: media(id), alt: "" }))));
  const show = () => {
    picture.src = media(ids[index]);
    picture.alt = `${title}, foto ${index + 1}`;
    counter.textContent = `${index + 1} / ${ids.length}`;
    [...thumbs.children].forEach((b, i) => b.setAttribute("aria-current", String(i === index)));
    thumbs.children[index]?.scrollIntoView({ block: "nearest", inline: "center" });
  };
  const step = (d) => {
    index = (index + d + ids.length) % ids.length;
    show();
  };
  let open = true;
  const teardown = () => {
    if (!open) return;
    open = false;
    box.remove();
    document.removeEventListener("keydown", keys);
    window.removeEventListener("popstate", teardown);
    document.body.style.overflow = "";
    opener?.focus();
  };
  // Fechando pela tela, desfaz a entrada que a foto criou no histórico.
  const close = () => {
    teardown();
    if (history.state?.lightbox) history.back();
  };
  const keys = (e) => {
    if (e.key === "Escape") close();
    if (e.key === "ArrowRight") step(1);
    if (e.key === "ArrowLeft") step(-1);
  };
  const opener = document.activeElement;
  const closeBtn = h("button", { class: "icon-btn", type: "button", "aria-label": "Fechar", onclick: close }, icon("close"));
  const stage = h("div", { class: "lightbox__stage", onclick: (e) => e.target === e.currentTarget && close() }, picture);
  let touchX = null;
  stage.addEventListener("touchstart", (e) => (touchX = e.touches[0].clientX), { passive: true });
  stage.addEventListener("touchend", (e) => {
    if (touchX === null) return;
    const dx = e.changedTouches[0].clientX - touchX;
    if (Math.abs(dx) > 40) step(dx < 0 ? 1 : -1);
    touchX = null;
  });
  const box = h("div", { class: "lightbox", role: "dialog", "aria-modal": "true", "aria-label": title },
    h("div", { class: "lightbox__top" }, h("span", { class: "lightbox__title" }, title), counter, closeBtn),
    stage,
    ids.length > 1 && thumbs,
    ids.length > 1 && h("button", { class: "lightbox__nav lightbox__nav--prev", type: "button", "aria-label": "Foto anterior", onclick: () => step(-1) }, icon("left")),
    ids.length > 1 && h("button", { class: "lightbox__nav lightbox__nav--next", type: "button", "aria-label": "Próxima foto", onclick: () => step(1) }, icon("right")));
  document.body.append(box);
  document.body.style.overflow = "hidden";
  show();
  document.addEventListener("keydown", keys);
  history.pushState({ lightbox: true }, "");
  window.addEventListener("popstate", teardown);
  onLeave(teardown);
  closeBtn.focus();
}

/* ===================== 5. Entrar, cadastro e orçamento ===================== */

function splitPage(asideTitle, asideText, content, { minimal = false, form = false } = {}) {
  const s = state.site;
  fill(root(), header({ minimal }), h("main", { id: "conteudo", class: `split${form ? " split--form" : ""}` },
    h("aside", { class: "split__aside" },
      s.hero_image_id && h("img", { src: media(s.hero_image_id), alt: "" }),
      h("div", null,
        s.tagline && h("p", { class: "eyebrow" }, s.tagline),
        h("h2", null, asideTitle),
        h("p", null, asideText))),
    h("div", { class: "split__main" }, content)));
}

/** Campo de senha com o botão de mostrar e esconder. */
function passwordField(attrs) {
  const wrap = field({ type: "password", ...attrs });
  const input = wrap.querySelector("input");
  const toggle = h("button", { class: "reveal-btn", type: "button", "aria-label": "Mostrar senha", "aria-pressed": "false" }, icon("eye"));
  toggle.addEventListener("click", () => {
    const show = input.type === "password";
    input.type = show ? "text" : "password";
    toggle.setAttribute("aria-label", show ? "Esconder senha" : "Mostrar senha");
    toggle.setAttribute("aria-pressed", String(show));
    fill(toggle, icon(show ? "eyeOff" : "eye"));
    input.focus();
  });
  const box = h("div", { class: "input-wrap" });
  input.before(box);
  box.append(input, toggle);
  return wrap;
}

/** Quem responde os pedidos: foto pequena e nome, como uma assinatura. */
function chefNote() {
  const s = state.site;
  if (!s.owner_name) return null;
  return h("div", { class: "chef-note" },
    s.owner_image_id ? img(s.owner_image_id, "") : h("span", { class: "chef-note__initial", "aria-hidden": "true" }, s.owner_name[0]),
    h("p", null,
      h("span", null, "Quem responde o seu pedido"),
      h("strong", { class: "signature" }, s.owner_name),
      s.owner_role && h("small", null, s.owner_role)));
}

function afterLogin(user, back) {
  if (user.role === "owner") return go(back && back.startsWith("/painel") ? back : "/painel");
  go(back && !back.startsWith("/painel") && !back.startsWith("/entrar") ? back : "/conta");
}

function renderAuth(mode, query) {
  const back = query.get("volta") || "";
  const isLogin = mode === "login";
  if (state.user) return afterLogin(state.user, back);
  document.title = `${isLogin ? "Entrar" : "Criar conta"} | ${state.site.business_name}`;
  const suffix = back ? `?volta=${encodeURIComponent(back)}` : "";

  const form = h("form", { class: "form", novalidate: true, "data-auth": "1" },
    h("p", { class: "form__error", role: "alert", tabindex: "-1" }),
    !isLogin && field({ label: "Nome completo", name: "name", autocomplete: "name", required: true }),
    field({ label: "E-mail", name: "email", type: "email", inputmode: "email", autocapitalize: "none", spellcheck: "false", autocomplete: "email", required: true }),
    !isLogin && h("div", { class: "form__row" },
      field({ label: "Telefone / WhatsApp", name: "phone", type: "tel", inputmode: "tel", autocomplete: "tel", placeholder: "(00) 00000-0000", required: true }),
      field({ label: "Cidade", name: "city", autocomplete: "address-level2", required: true })),
    passwordField({ label: "Senha", name: "password", autocomplete: isLogin ? "current-password" : "new-password", required: true, hint: isLogin ? null : "Pelo menos 8 caracteres." }),
    !isLogin && consentBoxes(),
    isLogin && forgotLink(),
    h("button", { class: "btn btn--primary btn--block", type: "submit" }, isLogin ? "Entrar" : "Criar minha conta"));

  form.elements.phone?.addEventListener("input", (e) => (e.target.value = maskPhone(e.target.value)));
  // O que já foi digitado (menos a senha) volta se a página recarregar no meio do cadastro.
  const DRAFT_KEY = "buffet.cadastro";
  const draftFields = ["name", "email", "phone", "city"];
  try {
    const draft = JSON.parse(sessionStorage.getItem(DRAFT_KEY) || "{}");
    for (const name of draftFields) if (form.elements[name] && draft[name]) form.elements[name].value = draft[name];
  } catch {
    /* sem armazenamento: começa vazio */
  }
  form.addEventListener("input", () => {
    try {
      const v = formValues(form);
      sessionStorage.setItem(DRAFT_KEY, JSON.stringify(Object.fromEntries(draftFields.map((n) => [n, v[n] || ""]))));
    } catch {
      /* ignora */
    }
  });
  form.addEventListener("submit", (event) => {
    event.preventDefault();
    const v = formValues(form);
    submitting(form, async () => {
      if (!isLogin) {
        // Todos os erros de uma vez, na ordem da tela.
        const errors = draftFields.concat("password").filter((name) => !v[name].trim())
          .map((field) => ({ field, message: "Campo obrigatório." }));
        if (v.password.trim() && v.password.length < 8) errors.push({ field: "password", message: "Use pelo menos 8 caracteres." });
        if (!form.elements.accept_terms.checked) errors.push({ field: "accept_terms", message: "Para criar a conta, aceite os Termos de uso e a Política de privacidade." });
        if (errors.length) {
          showErrors(form, { errors });
          return;
        }
        await api.post("/auth/register", { name: v.name, email: v.email, phone: v.phone, city: v.city, password: v.password, accept_terms: true, marketing_consent: form.elements.marketing_consent.checked });
      }
      let user;
      try {
        user = await session.login(v.email, v.password);
      } catch (err) {
        if (isLogin) throw err;
        // A conta já foi criada: tentar "criar" de novo diria que o e-mail já existe.
        toast("Conta criada! Agora entre com o seu e-mail e senha.");
        go(`/entrar${suffix}`);
        return;
      }
      try {
        sessionStorage.removeItem(DRAFT_KEY);
      } catch {
        /* ignora */
      }
      toast(isLogin ? `Olá, ${user.name.split(" ")[0]}!` : "Conta criada. Bem-vindo(a)!");
      afterLogin(user, back);
    });
  });

  const demo = state.demo && h("div", { class: "demo-box" },
    h("p", null, "Demonstração: entre com uma das contas de exemplo."),
    h("div", null,
      h("button", { class: "btn btn--ghost btn--small", type: "button", onclick: () => demoLogin("marcos@cliente.dev") }, "Entrar como cliente"),
      h("button", { class: "btn btn--dark btn--small", type: "button", onclick: () => demoLogin("helena@buffet.dev") }, "Entrar como administração")));

  async function demoLogin(email) {
    try {
      afterLogin(await session.login(email, "demo12345"), back);
    } catch (err) {
      toast(err.message, "error");
    }
  }

  const chef = firstName(state.site.owner_name, "a gente");
  const forQuote = back === "/orcamento";
  const aside = forQuote
    ? ["Falta pouco, é só entrar na sua conta", "Entre ou crie sua conta para contar sobre o evento. A conversa fica guardada e você recebe a resposta aqui no site."]
    : isLogin
      ? ["Que bom ver você, de novo por aqui", "Na sua conta você acompanha os pedidos de orçamento e conversa direto com a gente."]
      : ["Seu evento começa aqui, com uma boa conversa", "Crie sua conta para pedir o orçamento e acompanhar tudo num lugar só."];
  const perks = !isLogin && h("ul", { class: "perks" },
    [["calendar", "Peça e acompanhe o seu orçamento"], ["chat", `Converse direto com ${chef}`], ["bell", "Receba um aviso quando a resposta chegar"]]
      .map(([name, text]) => h("li", null, h("span", { class: "perks__icon" }, icon(name)), text)));

  splitPage(aside[0], aside[1],
    h("div", { class: "panel-card panel-card--auth" },
      h("div", { class: "panel-card__head" },
        h("h1", null, isLogin ? "Bem-vindo(a) de volta" : "Crie sua conta em 1 minuto")),
      h("div", { class: "tabs", role: "tablist", "aria-label": "Entrar ou criar conta" },
        h("button", { type: "button", role: "tab", "aria-selected": String(isLogin), onclick: () => go(`/entrar${suffix}`) }, "Já tenho conta"),
        h("button", { type: "button", role: "tab", "aria-selected": String(!isLogin), onclick: () => go(`/cadastro${suffix}`) }, "Sou novo(a) aqui")),
      perks, demo, form, chefNote()),
    { minimal: true });
  if (matchMedia("(min-width: 900px)").matches) form.querySelector("input")?.focus(); // no celular o teclado cobriria a tela
}

/** Aceite obrigatório e consentimento de novidades, separados e nunca pré-marcados. */
function consentBoxes() {
  const box = (name, ...label) => h("label", { class: "check" },
    h("input", { type: "checkbox", name }), h("span", null, ...label));
  return h("div", { class: "consent-boxes" },
    box("accept_terms", "Li e concordo com os ",
      h("a", { href: "#/termos", target: "_blank", rel: "noopener" }, "Termos de uso"), " e a ",
      h("a", { href: "#/privacidade", target: "_blank", rel: "noopener" }, "Política de privacidade"), "."),
    h("p", { class: "field__error", "data-error-for": "accept_terms", "aria-live": "polite" }),
    box("marketing_consent", "Quero receber ideias de festa e novidades por notificação (opcional). Posso desligar quando quiser."));
}

/** Conversa no WhatsApp do buffet já com o pedido de uma senha nova, ou nada se não houver número. */
function forgotWhatsapp(label) {
  const wa = whatsappLink(state.site.phone);
  const text = encodeURIComponent(`Olá! Esqueci a senha da minha conta no site da ${state.site.business_name}.`);
  return wa && h("a", { href: `${wa}?text=${text}`, target: "_blank", rel: "noopener" }, label);
}

/** Senha esquecida: link por e-mail; sem o e-mail configurado no servidor, o WhatsApp do buffet. */
function forgotLink() {
  return h("p", { class: "forgot" },
    state.site.reset_by_email ? h("a", { href: "#/esqueci" }, "Esqueci minha senha")
      : forgotWhatsapp("Esqueci minha senha")
        || h("span", { class: "muted" }, "Esqueceu a senha? Chame a gente no WhatsApp ou pelo telefone do rodapé: criamos uma nova para você."));
}

function passwordPage(title, ...content) {
  document.title = `${title} | ${state.site.business_name}`;
  splitPage("Vamos recuperar o seu acesso", "Em poucos passos você volta para os seus pedidos e conversas.",
    h("div", { class: "panel-card panel-card--auth" },
      h("div", { class: "panel-card__head" }, h("h1", null, title)), content),
    { minimal: true });
}

function renderForgot() {
  if (state.user) return go("/conta");
  if (!state.site.reset_by_email) return go("/entrar");
  let typed = "";
  try {
    typed = JSON.parse(sessionStorage.getItem("buffet.cadastro") || "{}").email || ""; // o que digitou ao tentar entrar
  } catch {
    /* sem armazenamento: começa vazio */
  }
  const back = () => h("a", { class: "btn btn--ghost btn--block", href: "#/entrar" }, "Voltar para entrar");
  const form = h("form", { class: "form", novalidate: true },
    h("p", { class: "form__error", role: "alert", tabindex: "-1" }),
    h("p", null, "Digite o e-mail da sua conta. Vamos mandar um link para você criar uma senha nova."),
    field({ label: "E-mail", name: "email", type: "email", inputmode: "email", autocapitalize: "none", spellcheck: "false", autocomplete: "email", required: true, value: typed }),
    h("button", { class: "btn btn--primary btn--block", type: "submit" }, "Enviar o link"),
    back());
  form.addEventListener("submit", (e) => {
    e.preventDefault();
    submitting(form, async () => {
      const email = formValues(form).email.trim();
      await api.post("/auth/forgot", { email });
      const wa = forgotWhatsapp("Fale com a gente no WhatsApp");
      const done = h("div", { class: "form", role: "status", tabindex: "-1" },
        h("p", null, "Se houver uma conta com ", h("strong", { style: "overflow-wrap:anywhere" }, email), ", o link chega em alguns minutos."),
        h("p", { class: "muted" }, "Ele vale por 30 minutos. Não chegou? Confira a caixa de spam. ", wa, wa && "."),
        back());
      form.replaceWith(done);
      done.focus();
    });
  });
  passwordPage("Esqueci minha senha", form);
}

const RESET_KEY = "buffet.codigo";
let resetCode = null;

/** O código do e-mail vem depois do "#" e sai do endereço logo: não fica no histórico nem vai ao servidor. */
function takeResetCode() {
  const [path, query] = currentPath().split("?");
  const code = path === "/nova-senha" && new URLSearchParams(query || "").get("codigo");
  if (!code) return;
  resetCode = code;
  try {
    sessionStorage.setItem(RESET_KEY, code); // continua valendo se a página recarregar
  } catch {
    /* sem armazenamento: vale até recarregar */
  }
  history.replaceState(null, "", "#/nova-senha");
}

function forgetResetCode() {
  resetCode = null;
  try {
    sessionStorage.removeItem(RESET_KEY);
  } catch {
    /* ignora */
  }
}

function renderNewPassword() {
  takeResetCode();
  try {
    resetCode ||= sessionStorage.getItem(RESET_KEY);
  } catch {
    /* sem armazenamento */
  }
  const another = () => h("a", { class: "btn btn--ghost btn--block", href: state.site.reset_by_email ? "#/esqueci" : "#/entrar" },
    state.site.reset_by_email ? "Pedir outro link" : "Voltar para entrar");
  if (!resetCode) {
    passwordPage("Criar uma senha nova", h("div", { class: "form" },
      h("p", null, "Para criar uma senha nova, abra o link que chegou no seu e-mail."), another()));
    return;
  }
  const form = h("form", { class: "form", novalidate: true },
    h("p", { class: "form__error", role: "alert", tabindex: "-1" }),
    passwordField({ label: "Nova senha", name: "new_password", autocomplete: "new-password", required: true, minlength: 8, hint: "Pelo menos 8 caracteres." }),
    passwordField({ label: "Repita a nova senha", name: "confirm", autocomplete: "new-password", required: true }),
    h("p", { class: "muted", style: "font-size:14px" }, "Todos os aparelhos em que você entrou vão sair da conta."),
    h("button", { class: "btn btn--primary btn--block", type: "submit" }, "Salvar a senha nova"),
    another());
  form.addEventListener("submit", (e) => {
    e.preventDefault();
    const { new_password, confirm } = formValues(form);
    if (new_password !== confirm) {
      showErrors(form, { errors: [{ field: "confirm", message: "As duas senhas não são iguais." }] });
      return;
    }
    submitting(form, async () => {
      await api.post("/auth/reset", { token: resetCode, new_password });
      forgetResetCode();
      session.clear();
      toast("Senha nova criada. Agora entre com ela.");
      go("/entrar");
    });
  });
  passwordPage("Criar uma senha nova", form);
}

const MAX_GUESTS = 100000;
const TOO_MANY_GUESTS = "Confira o número de convidados: o máximo é 100.000.";

function renderQuoteForm() {
  if (!state.user) return go(`/cadastro?volta=${encodeURIComponent("/orcamento")}`);
  if (isOwner()) {
    toast("Pedidos de orçamento são feitos pelos clientes. Veja os recebidos no painel.");
    return go("/painel");
  }
  const s = state.site;
  document.title = `Pedir orçamento | ${s.business_name}`;
  const STEPS = ["O evento", "Detalhes", "Revisar"];
  let current = 0;

  const typeTiles = h("div", { class: "tiles", role: "radiogroup", "aria-label": "Tipo de evento" },
    s.event_types.map((t) => h("label", { class: "tile" },
      h("input", { type: "radio", name: "event_type", value: t, class: "sr-only" }),
      h("span", { class: "tile__icon" }, eventIcon(t)), h("span", null, t))));

  const guests = h("input", { class: "input stepper__input", id: "f-guests", name: "guests", type: "number", min: 1, max: MAX_GUESTS, inputmode: "numeric", autocomplete: "off", placeholder: "ex.: 80" });
  const bump = (d) => {
    guests.value = Math.min(MAX_GUESTS, Math.max(1, (Number(guests.value) || 0) + d));
    guests.dispatchEvent(new Event("input", { bubbles: true }));
  };
  const stepper = h("div", { class: "field" },
    h("label", { class: "field__label", for: "f-guests" }, "Número de convidados"),
    h("div", { class: "stepper" },
      h("button", { type: "button", "aria-label": "Menos 10 convidados", onclick: () => bump(-10) }, "−"),
      guests,
      h("button", { type: "button", "aria-label": "Mais 10 convidados", onclick: () => bump(10) }, "+")),
    h("p", { class: "field__error", "data-error-for": "guests" }));

  const budgetChips = h("div", { class: "field" },
    h("span", { class: "field__label" }, "Quanto pretende investir"),
    h("div", { class: "chips chips--choice", role: "radiogroup", "aria-label": "Faixa de investimento" },
      s.budgets.map((b) => h("label", { class: "chip" },
        h("input", { type: "radio", name: "budget", value: b, class: "sr-only", checked: b === "" }),
        b || "Prefiro conversar"))),
    h("p", { class: "field__error", "data-error-for": "budget" }));

  const typeField = h("div", { class: "field" }, h("span", { class: "field__label" }, "Que tipo de evento?"), typeTiles,
    h("p", { class: "field__error", "data-error-for": "event_type" }));
  const dateField = field({ label: "Data do evento", name: "event_date", type: "date", required: true, min: todayISO() });
  const busyNote = h("p", { class: "field__hint busy-note", role: "status", hidden: true },
    "Já temos evento marcado nessa data. Ainda dá para pedir o orçamento: a Gracielle confirma se há como atender.");
  dateField.append(busyNote);
  dateField.querySelector("input").addEventListener("change", async (e) => {
    busyNote.hidden = true;
    if (!e.target.value) return;
    try {
      busyNote.hidden = !(await api.get(`/quotes/data-ocupada?data=${e.target.value}`)).busy;
    } catch { /* sem aviso: o pedido segue normalmente */ }
  });
  const locationField = field({ label: "Local do evento", name: "location", required: true, maxlength: 120, placeholder: "Salão, chácara, casa… e a cidade" });
  const detailsField = field({ label: "Conte como você imagina a festa", name: "details", as: "textarea", maxlength: 4000, placeholder: "Cardápio que gosta, restrições alimentares, horário, estilo da festa…", hint: "Opcional, mas ajuda a preparar uma proposta certeira." });
  // Cada item da revisão abre só o campo dele numa aba, sem voltar ao começo.
  const editors = {
    event_type: { node: typeField, title: "Tipo de evento" },
    event_date: { node: dateField, title: "Data do evento" },
    guests: { node: stepper, title: "Número de convidados" },
    location: { node: locationField, title: "Local do evento" },
    budget: { node: budgetChips, title: "Quanto pretende investir" },
    details: { node: detailsField, title: "Detalhes da festa" },
  };

  const review = h("dl", { class: "review" });
  const panes = [
    h("fieldset", { class: "wizard__pane" },
      h("legend", { class: "sr-only" }, STEPS[0]),
      typeField,
      h("div", { class: "form__row" }, dateField, stepper)),
    h("fieldset", { class: "wizard__pane" },
      h("legend", { class: "sr-only" }, STEPS[1]),
      locationField,
      budgetChips,
      detailsField),
    h("fieldset", { class: "wizard__pane" },
      h("legend", { class: "sr-only" }, STEPS[2]),
      h("p", { class: "muted" }, "Confira antes de enviar. Depois, a conversa continua na sua conta."),
      review),
  ];

  const progress = h("ol", { class: "wizard__progress" }, STEPS.map((label, i) => h("li", null, h("span", null, i + 1), label)));
  const back = h("button", { class: "btn btn--ghost", type: "button", onclick: () => show(current - 1) }, "Voltar");
  const nextBtn = h("button", { class: "btn btn--primary", type: "submit" });
  const form = h("form", { class: "form wizard", novalidate: true },
    progress,
    h("p", { class: "form__error", role: "alert", tabindex: "-1" }),
    panes,
    h("div", { class: "wizard__actions" }, back, nextBtn));

  const v = () => formValues(form);
  const fieldStep = { event_type: 0, event_date: 0, guests: 0, location: 1, budget: 1, details: 1 };

  function keep() {
    try {
      sessionStorage.setItem(QUOTE_DRAFT, JSON.stringify({ user: state.user.id, step: current, values: v() }));
    } catch {
      /* sem armazenamento: segue sem rascunho */
    }
  }

  function show(i) {
    current = i;
    panes.forEach((p, n) => (p.hidden = n !== i));
    [...progress.children].forEach((li, n) => {
      li.classList.toggle("is-done", n < i);
      li.classList.toggle("is-current", n === i);
    });
    back.hidden = i === 0;
    nextBtn.textContent = i === STEPS.length - 1 ? "Enviar pedido e abrir conversa" : "Continuar";
    if (i === 2) {
      const d = v();
      const row = (label, value, key) => [h("dt", null, label), h("dd", null, value || h("span", { class: "muted" }, "—"),
        h("button", { class: "link-btn", type: "button", "aria-label": `Alterar ${label.toLowerCase()}`, onclick: () => editField(key) }, "alterar"))];
      fill(review,
        row("Evento", d.event_type, "event_type"),
        row("Data", fmtDate(d.event_date), "event_date"),
        row("Convidados", d.guests && plural(Number(d.guests), "convidado", "convidados"), "guests"),
        row("Local", d.location, "location"),
        row("Investimento", d.budget || "Prefiro conversar", "budget"),
        row("Detalhes", d.details, "details"));
    }
    panes[i].querySelector("input:not([type=radio]), textarea, input")?.focus({ preventScroll: true });
    keep();
  }

  /** Erros de um campo só (as mesmas regras das etapas). */
  function fieldErrors(key, d) {
    if (key === "event_type" && !d.event_type) return "Escolha o tipo de evento.";
    if (key === "event_date" && !d.event_date) return "Informe a data.";
    if (key === "event_date" && d.event_date < todayISO()) return "A data já passou.";
    if (key === "guests" && !(Number(d.guests) > 0)) return "Informe quantos convidados.";
    if (key === "guests" && Number(d.guests) > MAX_GUESTS) return TOO_MANY_GUESTS;
    if (key === "location" && (d.location || "").trim().length < 2) return "Informe o local do evento.";
    return null;
  }

  /** Abre uma aba com o campo escolhido, já preenchido; ao salvar, volta para a revisão. */
  function editField(key) {
    const { node, title } = editors[key];
    const spot = document.createComment("campo");
    const controls = () => [...node.querySelectorAll("input, textarea")];
    const before = controls().map((el) => (el.type === "radio" ? el.checked : el.value));
    let saved = false;
    node.replaceWith(spot);
    openModal(`Alterar: ${title.toLowerCase()}`, (close) => {
      const save = h("button", { class: "btn btn--primary", type: "button" }, "Salvar alteração");
      save.addEventListener("click", () => {
        const values = Object.fromEntries(controls().filter((el) => el.type !== "radio" || el.checked).map((el) => [el.name, el.value]));
        const message = fieldErrors(key, values);
        const slot = node.querySelector(`[data-error-for="${key}"]`);
        if (slot) slot.textContent = message || "";
        if (message) return;
        saved = true;
        close();
        toast("Alteração salva.");
      });
      return h("div", { class: "form" }, node,
        h("div", { class: "form__actions" },
          h("button", { class: "btn btn--ghost", type: "button", onclick: close }, "Cancelar"), save));
    }, {
      className: "modal--sheet",
      onClose: () => {
        if (!saved) controls().forEach((el, i) => (el.type === "radio" ? (el.checked = before[i]) : (el.value = before[i])));
        node.querySelectorAll("[data-error-for]").forEach((el) => (el.textContent = ""));
        spot.replaceWith(node);
        show(2); // continua na revisão, com o valor novo
      },
    });
  }

  function checkStep(i) {
    clearErrors(form);
    const d = v();
    const errors = [];
    if (i === 0) {
      if (!d.event_type) errors.push({ field: "event_type", message: "Escolha o tipo de evento." });
      if (!d.event_date) errors.push({ field: "event_date", message: "Informe a data." });
      else if (d.event_date < todayISO()) errors.push({ field: "event_date", message: "A data já passou." });
      const count = fieldErrors("guests", d);
      if (count) errors.push({ field: "guests", message: count });
    }
    if (i === 1 && (d.location || "").trim().length < 2) errors.push({ field: "location", message: "Informe o local do evento." });
    if (errors.length) showErrors(form, { errors, message: errors[0].message });
    return errors.length === 0;
  }

  form.addEventListener("submit", (event) => {
    event.preventDefault();
    if (current < STEPS.length - 1) {
      if (checkStep(current)) show(current + 1);
      return;
    }
    const d = v();
    submitting(form, async () => {
      try {
        const quote = await api.post("/quotes", { ...d, guests: Number(d.guests) || null });
        dropDraft();
        toast("Pedido enviado! Agora é só conversar por aqui.");
        go(`/conta/pedidos/${quote.id}`);
      } catch (err) {
        const step = Math.min(...(err.errors || []).map((e) => fieldStep[e.field] ?? 2), 2);
        show(Number.isFinite(step) ? step : 2);
        throw err;
      }
    }).then(() => {
      // o envio restaura o texto do botão; recoloca o do passo em que a pessoa está
      nextBtn.textContent = current === STEPS.length - 1 ? "Enviar pedido e abrir conversa" : "Continuar";
    });
  });

  let draft = null;
  try {
    draft = JSON.parse(sessionStorage.getItem(QUOTE_DRAFT));
  } catch {
    /* idem */
  }
  if (draft?.user === state.user.id) {
    for (const [name, value] of Object.entries(draft.values)) if (form.elements[name]) form.elements[name].value = value;
    if (draft.values.event_date) dateField.querySelector("input").dispatchEvent(new Event("change"));
  } else draft = null;
  // Volta ao passo em que estava, sem pular um que ainda tenha erro.
  let step = 0;
  while (step < (draft?.step || 0) && checkStep(step)) step += 1;
  clearErrors(form);
  form.addEventListener("input", keep);
  form.addEventListener("change", keep);
  show(step);
  const ownerFirst = firstName(s.owner_name, "a gente");
  splitPage("Conte sobre o seu evento",
    `Com essas informações, ${ownerFirst} prepara a proposta e responde aqui no site. Você recebe as mensagens na sua conta.`,
    h("div", { class: "panel-card panel-card--wide" },
      h("p", { class: "eyebrow" }, `Olá, ${firstName(state.user.name)}`),
      h("h1", null, "Pedir orçamento"),
      form), { form: true });
}

/* ===================== 6. Área do cliente e conversa ===================== */

const STATUS = {
  novo: "Novo",
  em_conversa: "Em conversa",
  proposta_enviada: "Proposta enviada",
  fechado: "Fechado",
  nao_fechado: "Não fechado",
};

const statusPill = (s) => h("span", { class: `status status--${s}` }, STATUS[s] || s);

function quoteItem(q, href, active, showClient) {
  const isNew = showClient && q.status === "novo"; // painel: pedido que ainda espera a primeira resposta
  return h("a", { class: `quote-item${q.unread ? " has-unread" : ""}${isNew ? " quote-item--new" : ""}`, href, "aria-current": active ? "true" : null },
    h("div", null,
      h("p", { class: "quote-item__title" }, showClient ? q.client.name : q.event_type, statusPill(q.status)),
      h("p", { class: "quote-item__meta" },
        [showClient && q.event_type, fmtShort(q.event_date), plural(q.guests, "convidado", "convidados"),
          q.agenda?.state === "pending" && "Envio à Agenda pendente",
          q.agenda?.state === "cancelled" && "Evento cancelado na Agenda"].filter(Boolean).join(" · "))),
    h("div", { class: "quote-item__side" },
      h("span", null, relative(q.last_message_at)),
      q.unread ? h("span", { class: "badge", "aria-label": plural(q.unread, "mensagem nova", "mensagens novas") }, q.unread) : null),
    h("p", { class: "quote-item__last" }, q.last_message || "Ainda sem mensagens."));
}

/** Erro de carga: botão de tentar de novo, e tenta sozinha quando a internet volta. */
function retryBox(message, retry = render) {
  const box = h("div", { class: "empty", role: "alert" }, h("p", null, message),
    h("button", { class: "btn btn--primary", type: "button", onclick: () => retry() }, "Tentar de novo"));
  const again = () => { if (box.isConnected) retry(); };
  window.addEventListener("online", again, { once: true });
  onLeave(() => window.removeEventListener("online", again));
  return box;
}

async function renderAccount(openId) {
  if (!state.user) return go(`/entrar?volta=${encodeURIComponent(currentPath())}`);
  if (isOwner()) return go(openId ? `/painel/pedidos/${openId}` : "/painel");
  document.title = `Minha conta | ${state.site.business_name}`;
  const area = h("div", { class: "wrap account" }, loading());
  fill(root(), header(), h("main", { id: "conteudo" }, area));
  pushInvite();

  if (openId) {
    const chat = await chatView(openId, { back: "#/conta" });
    if (chat) fill(area, chat);
    return;
  }

  let quotes;
  try {
    quotes = await api.get("/quotes");
  } catch (err) {
    fill(area, retryBox(err.message));
    return;
  }
  const u = state.user;
  const owner = firstName(state.site.owner_name, "a equipe");
  const open = quotes.filter((q) => q.status !== "fechado" && q.status !== "nao_fechado");
  const unread = quotes.reduce((n, q) => n + (q.unread || 0), 0);
  const today = todayISO();
  const next = quotes
    .filter((q) => q.status === "fechado" && q.event_date >= today)
    .sort((a, b) => a.event_date.localeCompare(b.event_date))[0];
  const daysTo = (iso) => Math.round((isoDate(iso) - isoDate(today)) / 86400000);
  const stat = (value, label) => h("div", { class: "acc-stat" }, h("strong", null, value), h("span", null, label));

  fill(area,
    h("section", { class: "acc-hero", "aria-labelledby": "t-ola" },
      h("div", { class: "acc-hero__text" },
        h("h1", { id: "t-ola" }, `Olá, ${firstName(u.name)}`),
        h("p", null, quotes.length
          ? `Acompanhe aqui o andamento dos seus pedidos e converse direto com ${owner}.`
          : `Peça um orçamento e converse direto com ${owner}. Tudo fica registrado aqui.`),
        h("a", { class: "btn btn--copper", href: "#/orcamento" }, "Pedir novo orçamento")),
      h("div", { class: "acc-hero__stats" },
        stat(String(open.length), open.length === 1 ? "pedido em andamento" : "pedidos em andamento"),
        stat(String(unread), unread === 1 ? "mensagem nova" : "mensagens novas"),
        stat(next ? isoDate(next.event_date).toLocaleDateString("pt-BR", { day: "numeric", month: "short", timeZone: "UTC" }).replace(".", "") : "–", next ? (daysTo(next.event_date) === 0 ? "seu evento é hoje" : `próximo evento, em ${plural(daysTo(next.event_date), "dia", "dias")}`) : "nenhum evento marcado"))),

    h("div", { class: "acc-grid" },
      h("section", { class: "acc-main", "aria-labelledby": "t-pedidos" },
        h("h2", { id: "t-pedidos" }, "Meus pedidos de orçamento"),
        quotes.length
          ? h("div", { class: "quote-list" }, quotes.map((q) => clientQuote(q, `#/conta/pedidos/${q.id}`)))
          : h("div", { class: "empty" }, "Você ainda não pediu nenhum orçamento.",
            h("a", { class: "btn btn--primary", href: "#/orcamento" }, "Agendar evento"))),

      h("aside", { class: "acc-side", "aria-label": "Sua conta" },
        h("section", { class: "profile-card", "aria-labelledby": "t-perfil" },
          h("div", { class: "profile-card__who" },
            h("span", { class: "profile-card__avatar", "aria-hidden": "true" }, u.name.charAt(0).toUpperCase()),
            h("div", null, h("h2", { id: "t-perfil" }, u.name), h("p", null, "Cliente"))),
          h("dl", { class: "profile-card__info" },
            h("div", null, h("dt", null, "E-mail"), h("dd", null, u.email)),
            u.phone && h("div", null, h("dt", null, "WhatsApp"), h("dd", null, u.phone)),
            u.city && h("div", null, h("dt", null, "Cidade"), h("dd", null, u.city))),
          h("div", { class: "profile-card__actions" },
            h("button", { class: "btn btn--ghost btn--small", type: "button", onclick: editProfile }, "Editar dados"),
            h("button", { class: "btn btn--ghost btn--small", type: "button", onclick: changePassword }, "Trocar senha"),
            h("button", { class: "btn btn--ghost btn--small", type: "button", onclick: () => session.logout() }, "Sair"))),
        pushCard(),
        privacyCard())));
}

const QUOTE_STEPS = ["Enviado", "Conversa", "Proposta", "Fechado"];
const QUOTE_STEP_AT = { novo: 0, em_conversa: 1, proposta_enviada: 2, fechado: 3 };

/** Cartão de um pedido na área do cliente: data do evento, etapa do andamento e última mensagem. */
function clientQuote(q, href) {
  const d = isoDate(q.event_date);
  const step = QUOTE_STEP_AT[q.status];
  return h("a", { class: `cq${q.unread ? " has-unread" : ""}`, href },
    h("div", { class: "cq__date", "aria-hidden": "true" },
      h("strong", null, String(d.getUTCDate()).padStart(2, "0")),
      h("span", null, d.toLocaleDateString("pt-BR", { month: "short", timeZone: "UTC" }).replace(".", "")),
      h("small", null, String(d.getUTCFullYear()))),
    h("div", { class: "cq__body" },
      h("p", { class: "cq__title" }, q.event_type, statusPill(q.status)),
      h("p", { class: "cq__meta" }, [fmtDate(q.event_date), plural(q.guests, "convidado", "convidados"), q.location].filter(Boolean).join(" · ")),
      step !== undefined && h("ol", { class: "cq__steps", "aria-label": `Etapa ${step + 1} de 4: ${QUOTE_STEPS[step]}` },
        QUOTE_STEPS.map((name, n) => h("li", { class: n < step ? "is-done" : n === step ? "is-current" : "", "aria-hidden": "true" }, name))),
      h("p", { class: "cq__last" }, q.last_message || "Ainda sem mensagens.")),
    h("div", { class: "cq__side" },
      q.unread ? h("span", { class: "badge", "aria-label": plural(q.unread, "mensagem nova", "mensagens novas") }, q.unread) : null,
      h("span", { class: "cq__go" }, relative(q.last_message_at), h("em", null, "Abrir conversa"))));
}

/** Resumo do pedido e da conversa para imprimir ou salvar em PDF (sem biblioteca: usa a impressão do navegador). */
function printQuote(quote) {
  const sheet = h("div", { class: "print-sheet" },
    h("h1", null, `${state.site.business_name} · Pedido de orçamento`),
    h("p", null, h("b", null, quote.event_type), ` em ${fmtDate(quote.event_date)} · ${plural(quote.guests, "convidado", "convidados")}${quote.location && ` · ${quote.location}`}`),
    quote.budget && h("p", null, `Investimento previsto: ${quote.budget}`),
    h("p", null, "Situação: ", STATUS[quote.status] || quote.status),
    quote.details && h("p", { style: "white-space:pre-wrap" }, quote.details),
    h("h2", null, "Conversa"),
    quote.messages.filter((m) => m.body).map((m) => h("p", { class: "print-sheet__msg" },
      h("b", null, `${m.from_owner ? firstName(state.site.owner_name, "Buffet") : "Cliente"} · ${new Date(m.created_at).toLocaleString("pt-BR", { dateStyle: "short", timeStyle: "short" })}: `), m.body)),
    h("p", { class: "print-sheet__foot" }, `Gerado em ${new Date().toLocaleDateString("pt-BR")}. Valores e condições valem só quando confirmados pelo buffet.`));
  document.body.append(sheet);
  document.body.classList.add("is-printing");
  const done = () => { sheet.remove(); document.body.classList.remove("is-printing"); window.removeEventListener("afterprint", done); };
  window.addEventListener("afterprint", done);
  window.print();
}

function withdrawQuote(quote, onDone) {
  openModal("Desistir do pedido?", (close) => h("div", { class: "form" },
    h("p", null, "O pedido será encerrado e a Gracielle recebe um aviso. Se mudar de ideia, é só abrir um novo pedido."),
    h("p", { class: "form__error", role: "alert", tabindex: "-1" }),
    h("div", { class: "form__actions" },
      h("button", { class: "btn btn--ghost", type: "button", onclick: close }, "Voltar"),
      h("button", { class: "btn btn--primary", type: "button", onclick: async (e) => {
        e.currentTarget.disabled = true;
        try {
          await api.post(`/quotes/${quote.id}/desistir`);
          close();
          toast("Pedido encerrado.");
          onDone();
        } catch (err) {
          e.currentTarget.disabled = false;
          e.currentTarget.closest(".form").querySelector(".form__error").textContent = err.message;
        }
      } }, "Desistir do pedido"))));
}

/** Direitos do titular: novidades, baixar os dados e excluir a conta. */
function privacyCard() {
  const u = state.user;
  const news = h("input", { type: "checkbox", checked: u.marketing_consent });
  news.addEventListener("change", async () => {
    try {
      state.user = await api.patch("/auth/me", { marketing_consent: news.checked });
      toast(news.checked ? "Pronto, você vai receber as novidades." : "Novidades desligadas.");
    } catch (err) {
      news.checked = !news.checked;
      toast(err.message, "error");
    }
  });
  const download = async () => {
    try {
      const data = await api.get("/auth/me/export");
      const url = URL.createObjectURL(new Blob([JSON.stringify(data, null, 2)], { type: "application/json" }));
      const a = h("a", { href: url, download: "meus-dados.json" });
      document.body.append(a);
      a.click();
      a.remove();
      URL.revokeObjectURL(url);
    } catch (err) {
      toast(err.message, "error");
    }
  };
  return h("section", { class: "privacy-card", "aria-labelledby": "t-priv" },
    h("h2", { id: "t-priv", style: "font-size:22px" }, "Privacidade e meus dados"),
    h("label", { class: "check" }, news, h("span", null, "Receber ideias de festa e novidades por notificação")),
    h("div", { class: "privacy-card__actions" },
      h("button", { class: "btn btn--ghost btn--small", type: "button", onclick: download }, "Baixar meus dados"),
      h("button", { class: "btn btn--ghost btn--small btn--danger", type: "button", onclick: deleteAccount }, "Excluir minha conta")),
    h("p", { class: "muted", style: "font-size:14px" }, "Veja como cuidamos dos seus dados na ", h("a", { href: "#/privacidade" }, "Política de privacidade"), "."));
}

function deleteAccount() {
  openModal("Excluir minha conta", (close) => {
    const form = h("form", { class: "form", novalidate: true },
      h("p", { class: "form__error", role: "alert", tabindex: "-1" }),
      h("p", null, "Isto apaga a sua conta, os pedidos de orçamento, as conversas, as fotos enviadas, os comentários e as avaliações. Não dá para desfazer."),
      h("p", { class: "muted" }, "De um evento já fechado fica só o registro, sem os seus dados: data, tipo de festa, número de convidados e faixa de investimento. Seu contato e o endereço também saem da agenda da equipe."),
      passwordField({ label: "Digite a sua senha para confirmar", name: "password", autocomplete: "current-password", required: true }),
      h("div", { class: "form__actions" },
        h("button", { class: "btn btn--ghost", type: "button", onclick: close }, "Cancelar"),
        h("button", { class: "btn btn--primary", type: "submit" }, "Excluir para sempre")));
    form.addEventListener("submit", (e) => {
      e.preventDefault();
      submitting(form, async () => {
        await api.post("/auth/me/delete", { password: formValues(form).password });
        close();
        session.clear();
        signedOut();
        toast("Conta excluída.");
        go("/");
      });
    });
    return form;
  });
}

function editProfile() {
  const u = state.user;
  openModal("Meus dados", (close) => {
    const form = h("form", { class: "form", novalidate: true },
      h("p", { class: "form__error", role: "alert", tabindex: "-1" }),
      field({ label: "Nome completo", name: "name", value: u.name, required: true }),
      h("div", { class: "form__row" },
        field({ label: "Telefone / WhatsApp", name: "phone", type: "tel", value: u.phone || "", required: true }),
        field({ label: "Cidade", name: "city", value: u.city || "", required: true })),
      h("p", { class: "muted", style: "font-size:14px" }, `E-mail: ${u.email}`),
      h("div", { class: "form__actions" },
        h("button", { class: "btn btn--ghost", type: "button", onclick: close }, "Cancelar"),
        h("button", { class: "btn btn--primary", type: "submit" }, "Salvar")));
    form.elements.phone.addEventListener("input", (e) => (e.target.value = maskPhone(e.target.value)));
    form.addEventListener("submit", (e) => {
      e.preventDefault();
      submitting(form, async () => {
        state.user = await api.patch("/auth/me", formValues(form));
        close();
        toast("Dados atualizados.");
      });
    });
    return form;
  });
}

function changePassword() {
  openModal("Trocar senha", (close) => {
    const form = h("form", { class: "form", novalidate: true },
      h("p", { class: "form__error", role: "alert", tabindex: "-1" }),
      h("input", { type: "email", name: "username", value: state.user.email, autocomplete: "username", hidden: true }),
      field({ label: "Senha atual", name: "current_password", type: "password", autocomplete: "current-password", required: true }),
      field({ label: "Nova senha", name: "new_password", type: "password", autocomplete: "new-password", required: true, minlength: 8, hint: "Pelo menos 8 caracteres." }),
      field({ label: "Repita a nova senha", name: "confirm", type: "password", autocomplete: "new-password", required: true }),
      h("p", { class: "muted", style: "font-size:14px" }, "Os outros aparelhos em que você entrou vão sair da conta."),
      h("div", { class: "form__actions" },
        h("button", { class: "btn btn--ghost", type: "button", onclick: close }, "Cancelar"),
        h("button", { class: "btn btn--primary", type: "submit" }, "Trocar senha")));
    form.addEventListener("submit", (e) => {
      e.preventDefault();
      const { current_password, new_password, confirm } = formValues(form);
      if (new_password !== confirm) {
        showErrors(form, { errors: [{ field: "confirm", message: "As duas senhas não são iguais." }] });
        return;
      }
      submitting(form, async () => {
        const data = await api.post("/auth/me/password", { current_password, new_password });
        api.token = data.access_token;
        dropDraft();
        close();
        toast("Senha trocada.");
      });
    });
    return form;
  });
}

/** A conversa de um pedido. Serve ao cliente e à administração. */
async function chatView(quoteId, { back, onStatus } = {}) {
  let quote;
  try {
    quote = await api.get(`/quotes/${quoteId}`);
  } catch (err) {
    return h("div", { class: "empty" }, err.message, back && h("a", { class: "btn btn--ghost", href: back }, "Voltar"));
  }
  refreshUnread();
  const owner = isOwner();
  const ownerFirst = state.site.owner_name ? state.site.owner_name.split(" ")[0] : "A equipe";
  const body = h("div", { class: "chat__body", role: "log", "aria-live": "polite", "aria-label": "Mensagens" });
  let lastId = 0;
  let lastDay = "";

  const addMessage = (m) => {
    if (m.id <= lastId) return;
    lastId = m.id;
    const date = new Date(m.created_at);
    const day = date.toDateString();
    if (day !== lastDay) {
      lastDay = day;
      body.append(h("p", { class: "chat__day" }, dayLabel(date)));
    }
    const mine = m.from_owner === owner;
    let photo = null;
    if (m.image_url) {
      const index = photos.push(m.image_url) - 1;
      photo = h("button", { class: "bubble__photo", type: "button", "aria-label": "Ampliar foto", onclick: () => lightbox(photos, index, "Foto da conversa") },
        h("img", { src: m.image_url, alt: m.body || "Foto enviada na conversa", width: m.image_width, height: m.image_height, loading: "lazy" }));
      photo.querySelector("img").addEventListener("load", () => {
        if (stick) body.scrollTop = body.scrollHeight; // a foto carregou depois: continua no fim
      });
    }
    const who = m.from_owner ? state.site.owner_name || state.site.business_name : quote.client.name;
    const bubble = h("div", { class: `bubble ${mine ? "bubble--me" : "bubble--them"}${photo ? " bubble--photo" : ""}` },
      !mine && h("span", { class: "bubble__who" }, who),
      photo,
      m.body && h("span", null, m.body),
      h("time", { datetime: m.created_at }, TIME.format(date)));
    if (mine) {
      body.append(bubble);
    } else {
      const avatar = m.from_owner && state.site.owner_image_id
        ? h("img", { class: "msg__avatar", src: media(state.site.owner_image_id), alt: "" })
        : h("span", { class: "msg__avatar", "aria-hidden": "true" }, (who || "?").charAt(0).toUpperCase());
      body.append(h("div", { class: "msg" }, avatar, bubble));
    }
  };
  const photos = [];
  let stick = true; // a conversa está no fim (as fotos que chegarem mantêm o fim à vista)
  body.addEventListener("scroll", () => {
    stick = body.scrollHeight - body.scrollTop - body.clientHeight < 120;
  });

  const gone = quote.client.deleted; // o cliente excluiu a conta: sobrou só o registro do evento
  body.append(h("p", { class: "chat__notice" }, gone
    ? "Este cliente excluiu a conta. A conversa e os dados pessoais foram apagados; ficou só o registro do evento."
    : owner
    ? `Pedido enviado em ${DATE_SHORT.format(new Date(quote.created_at))}. As mensagens que você escrever aqui aparecem na conta de ${quote.client.name.split(" ")[0]}.`
    : `Pedido enviado! ${ownerFirst} responde por aqui. Você também pode mandar mais detalhes, fotos de referência ou dúvidas.`));
  quote.messages.forEach(addMessage);

  const text = h("textarea", { class: "input", name: "body", rows: "1", placeholder: "Escreva sua mensagem…", "aria-label": "Mensagem", maxlength: "4000" });
  const sendBtn = h("button", { class: "btn btn--primary", type: "submit", "aria-label": "Enviar" }, icon("send"), h("span", null, "Enviar"));
  const picker = h("input", { type: "file", accept: "image/jpeg,image/png,image/webp", multiple: true, hidden: true });
  const attachBtn = h("button", { class: "chat__attach", type: "button", "aria-label": "Enviar fotos", title: "Enviar fotos", onclick: () => picker.click() }, icon("photo"));
  const compose = h("form", { class: "chat__compose" }, attachBtn, picker, text, sendBtn,
    h("p", { class: "chat__hint" }, "Enter envia · Shift + Enter quebra a linha · Cole ou arraste fotos aqui"));

  const afterSend = (m) => {
    addMessage(m);
    body.scrollTop = body.scrollHeight;
    if (owner && quote.status === "novo") {
      quote.status = "em_conversa";
      statusSlot.replaceChildren(statusControl());
      onStatus?.();
    }
  };

  // Fotos: escolher, colar ou arrastar abre uma prévia com legenda antes de enviar.
  const MAX_PHOTOS = 10;
  const sendPhotos = (fileList) => {
    let files = [...fileList].filter((f) => /^image\/(jpeg|png|webp)$/.test(f.type));
    if (!files.length) {
      toast("Envie fotos em JPG, PNG ou WebP.", "error");
      return;
    }
    if (files.length > MAX_PHOTOS) {
      toast(`Até ${MAX_PHOTOS} fotos por vez.`, "error");
      files = files.slice(0, MAX_PHOTOS);
    }
    openModal(files.length > 1 ? `Enviar ${files.length} fotos` : "Enviar foto", (close) => {
      const grid = h("div", { class: `photo-preview${files.length === 1 ? " photo-preview--one" : ""}` },
        files.map((file) => {
          const img = h("img", { alt: file.name });
          const reader = new FileReader();
          reader.onload = () => { img.src = reader.result; };
          reader.readAsDataURL(file);
          return h("figure", null, img);
        }));
      const caption = h("textarea", { class: "input", rows: "2", maxlength: "4000", placeholder: "Legenda (opcional)", "aria-label": "Legenda" });
      const send = h("button", { class: "btn btn--primary", type: "submit" }, icon("send"), h("span", null, "Enviar"));
      const form = h("form", { class: "form" }, grid,
        h("div", { class: "field" }, caption),
        h("div", { class: "form__actions" },
          h("button", { class: "btn btn--ghost", type: "button", onclick: close }, "Cancelar"), send));
      caption.addEventListener("keydown", (e) => {
        if (e.key === "Enter" && !e.shiftKey && !e.isComposing) {
          e.preventDefault();
          form.requestSubmit();
        }
      });
      form.addEventListener("submit", async (e) => {
        e.preventDefault();
        send.disabled = true;
        const label = send.querySelector("span");
        let sent = 0;
        try {
          for (const file of files) {
            label.textContent = files.length > 1 ? `Enviando ${sent + 1} de ${files.length}…` : "Enviando…";
            // A legenda vai junto com a primeira foto.
            afterSend(await api.sendPhoto(quote.id, file, sent === 0 ? caption.value.trim() : ""));
            sent += 1;
          }
          close();
        } catch (err) {
          if (err.status !== 401) toast(sent ? `${sent} de ${files.length} enviadas. ${err.message}` : err.message, "error");
          files = files.slice(sent);
          [...grid.children].slice(0, sent).forEach((f) => f.remove());
          label.textContent = "Tentar de novo";
          send.disabled = false;
        }
      });
      return form;
    }, { className: "modal--sheet" });
  };
  picker.addEventListener("change", () => {
    if (picker.files.length) sendPhotos(picker.files);
    picker.value = "";
  });
  text.addEventListener("paste", (e) => {
    const images = [...(e.clipboardData?.files || [])].filter((f) => f.type.startsWith("image/"));
    if (images.length) {
      e.preventDefault();
      sendPhotos(images);
    }
  });
  const grow = () => {
    text.style.height = "auto";
    text.style.height = `${Math.min(text.scrollHeight + 2, 160)}px`;
  };
  text.addEventListener("input", grow);
  text.addEventListener("keydown", (e) => {
    if (e.key === "Enter" && !e.shiftKey && !e.isComposing) {
      e.preventDefault();
      compose.requestSubmit();
    }
  });
  compose.addEventListener("submit", async (e) => {
    e.preventDefault();
    const value = text.value.trim();
    if (!value) return;
    sendBtn.disabled = true;
    try {
      const m = await api.post(`/quotes/${quote.id}/messages`, { body: value });
      text.value = "";
      grow();
      afterSend(m);
    } catch (err) {
      if (err.status !== 401) toast(err.message, "error");
    } finally {
      sendBtn.disabled = false;
      text.focus();
    }
  });

  const statusSlot = h("span");
  const statusControl = () => {
    if (!owner) return statusPill(quote.status);
    const select = h("select", { class: "input", "aria-label": "Situação do pedido", style: "min-height:38px;width:auto;padding-top:4px;padding-bottom:4px" },
      Object.entries(STATUS).map(([v, label]) => h("option", { value: v, selected: v === quote.status }, label)));
    select.addEventListener("change", async () => {
      const next = select.value;
      select.value = quote.status; // só muda de verdade depois que o servidor aceitar
      if (next === "fechado" && quote.agenda?.enabled) return closingForm(quote, applyUpdate);
      if (quote.status === "fechado" && ["sent", "pending"].includes(quote.agenda?.state) && !(await confirmReopen(quote))) return undefined;
      select.disabled = true;
      try {
        applyUpdate(await api.patch(`/admin/quotes/${quote.id}`, { status: next }));
      } catch (err) {
        select.disabled = false;
        toast(err.message, "error");
      }
      return undefined;
    });
    return select;
  };
  const agendaSlot = h("div", { class: "agenda-slot" });
  const reviewSlot = h("div", { class: "agenda-slot" });
  const refreshReview = ({ review, can_review, review_request }) => {
    Object.assign(quote, { review, can_review, review_request });
    fill(reviewSlot, owner ? reviewStrip(quote) : reviewBox(quote));
  };
  refreshReview(quote);
  const applyUpdate = (updated, { silent = false } = {}) => {
    const changed = updated.status !== quote.status;
    quote.status = updated.status;
    quote.agenda = updated.agenda;
    statusSlot.replaceChildren(statusControl());
    fill(agendaSlot, agendaStrip(quote, applyUpdate));
    if (changed && !silent) toast(`Situação: ${STATUS[updated.status]}.`);
    if (changed) api.get(`/quotes/${quote.id}`).then(refreshReview).catch(() => {}); // o pedido de avaliação depende da situação
    onStatus?.();
    refreshUnread();
  };
  statusSlot.append(statusControl());
  if (owner) fill(agendaSlot, agendaStrip(quote, applyUpdate));

  const facts = h("div", { class: "quote-facts" },
    h("span", null, h("b", null, quote.event_type), ` em ${fmtDate(quote.event_date)}`),
    h("span", null, plural(quote.guests, "convidado", "convidados")),
    quote.location && h("span", null, quote.location),
    quote.budget && h("span", null, `Investimento: ${quote.budget}`));

  const head = h("div", { class: "chat__head" },
    back && h("a", { class: "back", href: back }, icon("left"), owner ? "Todos os pedidos" : "Meus pedidos"),
    h("div", { class: "chat__title" },
      h("h2", null, owner ? quote.client.name : `Pedido de orçamento · ${quote.event_type}`), statusSlot),
    h("details", { class: "chat__details", open: window.innerWidth > 700 && window.innerHeight > 900 },
      h("summary", null, "Detalhes do pedido"),
      h("div", null, facts,
        quote.details && h("p", { style: "font-size:14px;color:var(--ink-soft);white-space:pre-wrap" }, quote.details),
        owner && quoteFinanceLink(quote),
        h("div", { class: "quote-tools" },
          h("button", { class: "btn btn--ghost btn--small", type: "button", onclick: () => printQuote(quote) }, "Imprimir ou salvar em PDF"),
          !owner && !["fechado", "nao_fechado"].includes(quote.status) && h("button", { class: "btn btn--ghost btn--small", type: "button", onclick: () => withdrawQuote(quote, () => { quote.status = "nao_fechado"; statusSlot.replaceChildren(statusControl()); onStatus?.(); }) }, "Desistir do pedido")))));

  const replies = h("div", { class: "chat__replies", role: "group", "aria-label": "Respostas prontas", hidden: true });
  if (owner) {
    api.get("/admin/quick-replies").then((list) => {
      replies.replaceChildren(...list.map((r) => h("button", { class: "chip", type: "button", title: r.text, onclick: () => {
        text.value = text.value.trim() ? `${text.value.trim()}\n${r.text}` : r.text;
        text.dispatchEvent(new Event("input"));
        text.focus();
      } }, r.title)));
      replies.hidden = !list.length;
    }).catch(() => {});
  }
  const chat = h("section", { class: "chat", "aria-label": "Conversa do pedido" }, head, body, !gone && replies, !gone && compose);
  chat.addEventListener("dragover", (e) => {
    if (![...e.dataTransfer.types].includes("Files")) return;
    e.preventDefault();
    chat.classList.add("is-dragging");
  });
  chat.addEventListener("dragleave", (e) => {
    if (!chat.contains(e.relatedTarget)) chat.classList.remove("is-dragging");
  });
  chat.addEventListener("drop", (e) => {
    e.preventDefault();
    chat.classList.remove("is-dragging");
    if (e.dataTransfer.files.length) sendPhotos(e.dataTransfer.files);
  });

  // Mensagens novas a cada 4 segundos, enquanto esta tela estiver aberta e visível.
  const poll = setInterval(async () => {
    if (document.visibilityState !== "visible") return;
    try {
      const fresh = await api.get(`/quotes/${quote.id}/messages`, { after: lastId });
      if (fresh.length) {
        const nearBottom = body.scrollHeight - body.scrollTop - body.clientHeight < 120;
        fresh.forEach(addMessage);
        if (nearBottom) body.scrollTop = body.scrollHeight;
        refreshUnread();
        // A situação pode ter mudado do outro lado (ex.: a primeira resposta tira de "Novo").
        if (!owner) {
          const latest = await api.get(`/quotes/${quote.id}`);
          if (latest.status !== quote.status) {
            quote.status = latest.status;
            statusSlot.replaceChildren(statusControl());
            refreshReview(latest);
          }
        }
      }
    } catch {
      /* tenta de novo no próximo ciclo */
    }
  }, 4000);
  onLeave(() => clearInterval(poll));
  requestAnimationFrame(() => {
    body.scrollTop = body.scrollHeight;
  });

  const wrapper = h("div", { style: "display:grid;gap:14px;min-width:0" });
  if (owner) {
    // No celular os dados ficam recolhidos: a conversa aparece logo, sem rolar a tela.
    wrapper.append(h("details", { class: "client-details", open: matchMedia("(min-width: 900px)").matches },
      h("summary", null, `Dados do cliente · ${quote.client.name}`), clientCard(quote.client)), agendaSlot);
  }
  wrapper.append(reviewSlot);
  wrapper.append(chat);
  return wrapper;
}

/* ---------- Avaliação depois do evento ---------- */

const starRow = (rating) => h("span", { class: "stars", role: "img", "aria-label": `Nota ${rating} de 5` },
  [1, 2, 3, 4, 5].map((n) => h("span", { class: n <= rating ? "is-on" : "" }, icon("star"))));

/** Área do cliente: enviar a avaliação, ver a enviada e editar enquanto não está no site. */
function reviewBox(quote) {
  if (!quote.review && !quote.can_review) return null;
  const box = h("section", { class: "box", "aria-labelledby": "t-avaliacao" });

  const showSent = () => {
    const r = quote.review;
    fill(box,
      h("div", { class: "box__head" }, h("h2", { id: "t-avaliacao", tabindex: "-1" }, "Sua avaliação"), starRow(r.rating)),
      h("p", { class: "review-text" }, r.text),
      h("p", { class: "field__hint" }, r.published
        ? "Está no site. Para mudar ou tirar, fale com o buffet pela conversa."
        : r.publish_consent
        ? "Você autorizou publicar. O buffet decide se ela vai para o site."
        : "Só o buffet vê. Você não autorizou publicar no site."),
      quote.can_review && h("div", null,
        h("button", { class: "btn btn--ghost", type: "button", onclick: () => { showForm(); box.querySelector("input:checked").focus(); } }, "Editar avaliação")));
  };

  const showForm = () => {
    const r = quote.review;
    const form = h("form", { class: "form", novalidate: true },
      h("p", { class: "form__error", role: "alert", tabindex: "-1" }),
      h("fieldset", { class: "field stars-field" },
        h("legend", { class: "field__label" }, "Sua nota"),
        h("div", { class: "stars stars--pick" }, [1, 2, 3, 4, 5].map((n) => h("label", { title: plural(n, "estrela", "estrelas") },
          h("input", { class: "sr-only", type: "radio", name: "rating", value: n, checked: r?.rating === n, "aria-label": plural(n, "estrela", "estrelas") }),
          icon("star")))),
        h("p", { class: "field__error", "data-error-for": "rating", "aria-live": "polite" })),
      field({ label: "Conte como foi", name: "text", as: "textarea", rows: 4, maxlength: 600, value: r?.text, hint: "Até 600 letras." }),
      h("label", { class: "check" }, h("input", { type: "checkbox", name: "publish_consent", checked: Boolean(r?.publish_consent) }),
        h("span", null, "Autorizo publicar meu texto no site, com meu primeiro nome, a inicial do sobrenome e o tipo de festa (opcional).")),
      h("div", { class: "form__actions" },
        r && h("button", { class: "btn btn--ghost", type: "button", onclick: () => { showSent(); box.querySelector("h2").focus(); } }, "Cancelar"),
        h("button", { class: "btn btn--primary", type: "submit" }, r ? "Salvar avaliação" : "Enviar avaliação")));
    form.addEventListener("submit", (e) => {
      e.preventDefault();
      submitting(form, async () => {
        const data = formValues(form);
        const text = data.text.trim();
        const errors = [
          !data.rating && { field: "rating", message: "Escolha de 1 a 5 estrelas." },
          text.length < 3 && { field: "text", message: "Escreva pelo menos uma palavra." },
        ].filter(Boolean);
        if (errors.length) throw new ApiError(422, "Confira os campos.", errors);
        quote.review = await api.put(`/quotes/${quote.id}/review`, { rating: Number(data.rating), text, publish_consent: form.elements.publish_consent.checked });
        toast(r ? "Avaliação salva." : "Avaliação enviada. Obrigado!");
        showSent();
        box.querySelector("h2").focus();
      });
    });
    fill(box,
      h("div", { class: "box__head" }, h("h2", { id: "t-avaliacao" }, r ? "Editar avaliação" : "Como foi o seu evento?")),
      form);
  };

  if (quote.review) showSent();
  else showForm();
  return box;
}

/** Painel, dentro do pedido: pedir a avaliação ou ver a que chegou. */
function reviewStrip(quote) {
  const { review: r, review_request: ask } = quote;
  if (r) {
    return h("div", { class: "agenda-strip" },
      h("div", null, h("strong", null, "Avaliação do cliente "), starRow(r.rating), h("p", { class: "review-text" }, r.text)),
      h("div", { class: "agenda-strip__actions" }, h("a", { class: "btn btn--ghost btn--small", href: "#/painel/avaliacoes" }, "Ver avaliações")));
  }
  if (!ask) return null;
  return h("div", { class: "agenda-strip" },
    h("div", null, h("strong", null, "O evento já aconteceu"), h("p", null, "O WhatsApp abre com a mensagem pronta. É só conferir e enviar.")),
    h("div", { class: "agenda-strip__actions" },
      h("a", { class: "btn btn--primary btn--small", href: ask.whatsapp_url, target: "_blank", rel: "noopener" }, "Pedir avaliação")));
}

/* ---------- Ligação com a Agenda da equipe ---------- */

/** O que aconteceu com o evento deste pedido na Agenda, e o que dá para fazer. */
function agendaStrip(quote, onUpdate) {
  const { enabled, state: sent, note, event } = quote.agenda || {};
  const closed = quote.status === "fechado";
  if (!enabled || (!closed && !(sent === "pending" || note))) return null;
  const when = event && `${fmtDate(event.date)}, das ${event.starts.slice(0, 5)} às ${event.ends.slice(0, 5)}, ${plural(event.staff_needed, "garçom", "garçons")}.`;
  const [title, text] = sent === "pending"
    ? [closed ? "O evento ainda não foi para a Agenda" : "O evento ainda não saiu da Agenda",
      `${note || "O envio não terminou."} A situação do pedido já está salva.`]
    : sent === "cancelled" ? ["Evento cancelado na Agenda", "Aqui o pedido continua Fechado. Se a festa não vai acontecer, mude a situação do pedido. Se vai, reative o evento na Agenda, ou reabra o pedido e feche de novo."]
    : sent === "sent" && closed ? ["Evento na Agenda", when]
    : sent === "sent" ? ["Agenda", ""] : ["Este pedido ainda não está na Agenda", "Informe os horários e a equipe para lançar o evento."];
  const retry = h("button", { class: "btn btn--primary btn--small", type: "button", onclick: async () => {
    retry.disabled = true;
    try {
      const updated = await api.post(`/admin/quotes/${quote.id}/agenda`);
      onUpdate(updated);
      toast(updated.agenda.state === "sent" ? "Agenda atualizada." : "Ainda não foi. Confira o aviso no pedido.", updated.agenda.state === "sent" ? "info" : "error");
    } catch (err) {
      retry.disabled = false;
      toast(err.message, "error");
    }
  } }, closed ? "Enviar para a Agenda" : "Retirar da Agenda");
  const edit = h("button", { class: `btn btn--small ${sent ? "btn--ghost" : "btn--primary"}`, type: "button", onclick: () => closingForm(quote, onUpdate) },
    sent ? "Mudar dados do evento" : "Enviar para a Agenda");
  return h("div", { class: `agenda-strip${["pending", "cancelled"].includes(sent) ? " agenda-strip--pending" : ""}`, role: "status" },
    h("div", null, h("strong", null, title), text && h("p", null, text), sent === "sent" && note && h("p", null, note)),
    h("div", { class: "agenda-strip__actions" }, sent === "pending" && retry, closed && sent !== "cancelled" && edit));
}

const closingDrafts = new Map(); // pedido -> o que foi digitado e ainda não enviado

/** Os dados que o pedido não tem (horários e equipe), com o resto já preenchido. */
function closingForm(quote, onUpdate) {
  const saved = quote.agenda?.event;
  const draft = closingDrafts.get(quote.id);
  const base = draft || saved || {
    title: `${quote.event_type}: ${quote.client.name}`.slice(0, 120), date: quote.event_date, guests: quote.guests,
    address: quote.location, phone: quote.client.phone, details: "",
  };
  const clock = (value) => value?.slice(0, 5) || "";
  let form;
  let typed = false;
  openModal(quote.status === "fechado" ? "Dados do evento" : "Fechar pedido", (close) => {
    form = h("form", { class: "form", novalidate: true, oninput: () => { typed = true; } },
      h("p", { class: "form__error", role: "alert", tabindex: "-1" }),
      h("p", { class: "muted" }, quote.status === "fechado"
        ? "As mudanças vão para a Agenda. Se mudar data, horário ou local, a equipe confirmada é avisada."
        : "O evento vai sozinho para a Agenda e a equipe com acesso é avisada. Confira tudo antes de salvar."),
      draft && h("p", null, "Aqui está o que você tinha digitado e ainda não enviou."),
      field({ label: "Nome do evento", name: "title", value: base.title, maxlength: 120 }),
      h("div", { class: "form__row" },
        field({ label: "Data", name: "date", type: "date", value: base.date }),
        field({ label: "Chegada da equipe", name: "arrives", type: "time", value: clock(base.arrives), hint: "Em branco, vale o início." })),
      h("div", { class: "form__row" },
        field({ label: "Início", name: "starts", type: "time", value: clock(base.starts) }),
        field({ label: "Fim", name: "ends", type: "time", value: clock(base.ends), hint: "Antes do início, é no dia seguinte." })),
      h("div", { class: "form__row" },
        field({ label: "Convidados", name: "guests", type: "number", inputmode: "numeric", min: 1, value: base.guests }),
        field({ label: "Garçons", name: "staff_needed", type: "number", inputmode: "numeric", min: 1, max: 200, value: base.staff_needed ?? "", hint: "O maître ocupa uma vaga." })),
      field({ label: "Local", name: "address", value: base.address, maxlength: 240 }),
      field({ label: "Telefone do cliente", name: "phone", type: "tel", value: base.phone || "", hint: "Só quem estiver confirmado no evento vê." }),
      field({ label: "Informações para a equipe (opcional)", name: "details", as: "textarea", rows: 3, value: base.details, maxlength: 4000, hint: "Toda a equipe lê: não escreva valores do contrato." }),
      h("div", { class: "form__actions" },
        h("button", { class: "btn btn--ghost", type: "button", onclick: close }, "Voltar"),
        h("button", { class: "btn btn--primary", type: "submit" }, quote.status === "fechado" ? "Salvar e enviar" : "Fechar e enviar")));
    form.elements.phone.addEventListener("input", (e) => (e.target.value = maskPhone(e.target.value)));
    form.addEventListener("submit", (e) => {
      e.preventDefault();
      submitting(form, async () => {
        const data = formValues(form);
        const blank = Object.entries({ title: "Informe o nome.", date: "Escolha a data.", starts: "Informe o início.", ends: "Informe o fim.", guests: "Informe quantos.", staff_needed: "Informe quantos.", address: "Informe o local." })
          .filter(([name]) => !data[name].trim());
        if (blank.length) throw new ApiError(422, "Confira os campos.", blank.map(([name, message]) => ({ field: name, message })));
        const event = { ...data, arrives: data.arrives || null, guests: Number(data.guests), staff_needed: Number(data.staff_needed) };
        try {
          const updated = await api.patch(`/admin/quotes/${quote.id}`, { status: "fechado", event });
          typed = false;
          closingDrafts.delete(quote.id);
          close();
          onUpdate(updated, { silent: true });
          if (updated.agenda.state === "pending") toast("Pedido fechado, mas a Agenda não recebeu. Veja o aviso no pedido.", "error");
          else toast("Evento na Agenda.");
        } catch (err) {
          // O servidor diz "event.starts"; o campo daqui se chama "starts".
          for (const item of err.errors || []) item.field = item.field.replace(/^event\.?/, "");
          if (err.errors?.length === 1 && !err.errors[0].field) err.message = err.errors[0].message;
          throw err;
        }
      });
    });
    return form;
  }, { onClose: () => { if (typed) closingDrafts.set(quote.id, formValues(form)); } }); // fechou sem enviar: volta como estava
}

function confirmReopen(quote) {
  return new Promise((resolve) => {
    let sure = false;
    openModal("Tirar o evento da Agenda?", (close) => h("div", { class: "form" },
      h("p", null, `O pedido de ${quote.client.name} deixa de estar fechado. O evento é cancelado na Agenda e a equipe confirmada recebe o aviso.`),
      h("p", { class: "muted" }, "Se fechar de novo, o evento volta."),
      h("div", { class: "form__actions" },
        h("button", { class: "btn btn--ghost", type: "button", onclick: close }, "Manter fechado"),
        h("button", { class: "btn btn--danger", type: "button", onclick: () => { sure = true; close(); } }, "Cancelar o evento"))),
    { onClose: () => resolve(sure) });
  });
}

function clientCard(c) {
  const wa = whatsappLink(c.phone);
  return h("dl", { class: "client-card", "aria-label": "Dados do cliente" },
    h("div", null, h("dt", null, "Cliente"), h("dd", null, c.name)),
    h("div", null, h("dt", null, "E-mail"), h("dd", null, c.deleted ? "—" : h("a", { href: `mailto:${c.email}` }, c.email))),
    h("div", null, h("dt", null, "Telefone"), h("dd", null, c.phone || "—",
      wa && h("a", { href: wa, target: "_blank", rel: "noopener", style: "margin-left:8px;font-size:13px" }, "WhatsApp"))),
    h("div", null, h("dt", null, "Cidade"), h("dd", null, c.city || "—")),
    h("div", null, h("dt", null, "Cliente desde"), h("dd", null, DATE_SHORT.format(new Date(c.created_at)))));
}

/* ===================== 7. Painel da administração ===================== */

const ADMIN_TABS = [
  ["pedidos", "Orçamentos", "#/painel"],
  ["gestao", "Gestão", "#/painel/gestao"],
  ["portfolio", "Portfólio", "#/painel/portfolio"],
  ["site", "Textos e fotos do site", "#/painel/site"],
  ["avaliacoes", "Avaliações", "#/painel/avaliacoes"],
  ["clientes", "Clientes", "#/painel/clientes"],
  ["notificacoes", "Notificações", "#/painel/notificacoes"],
];

async function renderAdmin(tab, openId) {
  if (!state.user) return go(`/entrar?volta=${encodeURIComponent(currentPath())}`);
  if (!isOwner()) return go("/conta");
  document.title = `Painel | ${state.site.business_name}`;
  const main = h("main", { class: "admin__main" }, loading());
  const badge = h("span", { class: "badge", "data-unread": true });
  paintBadge(badge);
  fill(root(), header(), h("div", { class: "admin", id: "conteudo" },
    h("nav", { class: "admin__side", "aria-label": "Painel" },
      h("p", { class: "eyebrow" }, "Painel"),
      ADMIN_TABS.map(([key, label, href]) => h("a", { href, "aria-current": key === tab ? "page" : null }, label, key === "pedidos" && badge)),
      h("a", { href: "#/" }, "Ver o site"),
      h("a", { href: "#", onclick: (e) => { e.preventDefault(); changePassword(); } }, "Trocar senha"),
      h("a", { href: "#", onclick: (e) => { e.preventDefault(); session.logout(); } }, "Sair")),
    main));
  pushInvite();
  const views = { pedidos: adminQuotes, gestao: adminGestao, portfolio: adminPortfolio, site: adminSite, avaliacoes: adminReviews, clientes: adminClients, notificacoes: adminPush };
  await views[tab](main, openId);
}

/* ---------- Orçamentos ---------- */

const adminFilters = { status: "", q: "" };

async function adminQuotes(main, openId) {
  const list = h("div", { class: "inbox__list" }, loading());
  const chatArea = h("div", { class: "inbox__chat" },
    h("div", { class: "placeholder" }, h("div", null, icon("chat"), h("p", null, "Escolha um pedido para ver a conversa e os dados do cliente."))));
  const status = h("select", { class: "input", "aria-label": "Filtrar por situação" },
    h("option", { value: "" }, "Todas as situações"),
    Object.entries(STATUS).map(([v, label]) => h("option", { value: v, selected: v === adminFilters.status }, label)));
  const search = h("input", { class: "input", type: "search", autocomplete: "off", spellcheck: false, placeholder: "Buscar cliente", "aria-label": "Buscar cliente", value: adminFilters.q });
  const inbox = h("div", { class: `inbox${openId ? " has-open" : ""}` },
    h("div", { style: "display:grid;gap:12px;align-content:start;min-width:0" }, h("div", { class: "inbox__filters" }, status, search), list),
    chatArea);

  fill(main,
    h("div", { class: "admin__head" },
      h("div", null, h("h1", null, "Pedidos de orçamento"))),
    inbox);

  async function load() {
    try {
      const quotes = await api.get("/quotes", { status: adminFilters.status, q: adminFilters.q });
      fill(list, quotes.length
        ? quotes.map((q) => quoteItem(q, `#/painel/pedidos/${q.id}`, q.id === openId, true))
        : h("div", { class: "empty" }, adminFilters.status || adminFilters.q ? "Nenhum pedido com esse filtro." : "Os pedidos de orçamento aparecem aqui."));
    } catch (err) {
      fill(list, h("div", { class: "empty" }, err.message));
    }
  }
  status.addEventListener("change", () => {
    adminFilters.status = status.value;
    load();
  });
  search.addEventListener("input", debounce(() => {
    adminFilters.q = search.value.trim();
    load();
  }));
  await load();

  const refresh = setInterval(() => document.visibilityState === "visible" && load(), 15000);
  onLeave(() => clearInterval(refresh));

  if (openId) {
    fill(chatArea, loading());
    const chat = await chatView(openId, { back: "#/painel", onStatus: load });
    fill(chatArea, chat);
    load();
  }
}

/* ---------- Envio de fotos ---------- */

/** Envia as fotos uma por vez e devolve os ids, avisando o progresso. */
async function uploadFiles(files, onProgress) {
  const ids = [];
  const list = [...files].filter((f) => f.type.startsWith("image/") || /\.(jpe?g|png|webp|heic)$/i.test(f.name));
  for (let i = 0; i < list.length; i++) {
    onProgress?.(i + 1, list.length);
    try {
      const image = await api.upload(list[i]);
      ids.push(image.id);
    } catch (err) {
      toast(`${list[i].name}: ${err.message}`, "error");
    }
  }
  return ids;
}

function uploader({ multiple = true, label = "Arraste fotos para cá ou clique para escolher", onFiles }) {
  const input = h("input", { type: "file", accept: "image/jpeg,image/png,image/webp", multiple, class: "sr-only" });
  const text = h("span", null, label);
  const zone = h("label", { class: "uploader" }, icon("photo"), h("strong", null, multiple ? "Adicionar fotos" : "Escolher foto"), text, input);
  const busy = (msg) => (text.textContent = msg || label);
  const handle = async (files) => {
    if (!files.length) return;
    zone.style.pointerEvents = "none";
    await onFiles(files, busy);
    zone.style.pointerEvents = "";
    busy();
    input.value = "";
  };
  input.addEventListener("change", () => handle(input.files));
  zone.addEventListener("dragover", (e) => {
    e.preventDefault();
    zone.classList.add("is-over");
  });
  zone.addEventListener("dragleave", () => zone.classList.remove("is-over"));
  zone.addEventListener("drop", (e) => {
    e.preventDefault();
    zone.classList.remove("is-over");
    handle(e.dataTransfer.files);
  });
  return zone;
}

/* ---------- Portfólio ---------- */

async function adminPortfolio(main) {
  const list = h("div", { class: "admin-events" }, loading());
  fill(main,
    h("div", { class: "admin__head" },
      h("div", null, h("h1", null, "Portfólio")),
      h("button", { class: "btn btn--primary", type: "button", onclick: () => eventEditor(null, load) }, "Publicar evento")),
    h("p", { class: "muted" }, "Os eventos aparecem no site em ordem de data, do mais recente para o mais antigo. A primeira foto de cada evento é a capa."),
    list);

  async function load() {
    try {
      const events = await api.get("/events", { limit: 200 });
      fill(list, events.length ? events.map((e) => h("div", { class: "admin-event" },
        e.photos[0] ? img(e.photos[0].image_id, "") : h("div", { class: "noimg" }),
        h("div", null,
          h("h3", null, e.title),
          h("p", { class: "muted", style: "font-size:14px" },
            [e.event_type, e.event_date && fmtShort(e.event_date), plural(e.photos.length, "foto", "fotos"),
              e.likes && plural(e.likes, "coração", "corações"), e.comments && plural(e.comments, "comentário", "comentários")].filter(Boolean).join(" · "))),
        h("div", { class: "admin-event__actions" },
          h("a", { class: "btn btn--ghost btn--small", href: `#/portfolio/${e.id}`, target: "_blank" }, "Ver"),
          h("button", { class: "btn btn--ghost btn--small", type: "button", onclick: () => eventEditor(e, load) }, "Editar"),
          h("button", {
            class: "btn btn--danger btn--small", type: "button",
            onclick: async (ev) => {
              const button = ev.currentTarget;
              if (button.dataset.confirm !== "1") {
                button.dataset.confirm = "1";
                button.textContent = "Confirmar exclusão";
                setTimeout(() => {
                  button.dataset.confirm = "";
                  button.textContent = "Excluir";
                }, 4000);
                return;
              }
              try {
                await api.del(`/admin/events/${e.id}`);
                toast(`"${e.title}" saiu do portfólio.`);
                load();
              } catch (err) {
                toast(err.message, "error");
              }
            },
          }, "Excluir"))))
        : h("div", { class: "empty" }, "Nenhum evento publicado ainda.",
          h("button", { class: "btn btn--primary", type: "button", onclick: () => eventEditor(null, load) }, "Publicar o primeiro evento")));
    } catch (err) {
      fill(list, h("div", { class: "empty" }, err.message));
    }
  }
  await load();
}

function eventEditor(event, onSaved) {
  const e = event || { title: "", event_type: "", event_date: "", guests: "", location: "", description: "", photos: [] };
  let photos = e.photos.map((p) => p.image_id);
  openModal(event ? "Editar evento" : "Publicar evento", (close, dismiss) => {
    const thumbs = h("div", { class: "thumbs" });
    const drawThumbs = () => fill(thumbs, photos.map((id, i) => h("div", { class: "thumb" },
      img(id, `Foto ${i + 1}`),
      i === 0 && h("span", { class: "thumb__tag" }, "CAPA"),
      h("div", { class: "thumb__bar" },
        h("button", { type: "button", "aria-label": "Mover para antes", disabled: i === 0, onclick: () => move(i, -1) }, icon("left")),
        h("button", { type: "button", "aria-label": "Mover para depois", disabled: i === photos.length - 1, onclick: () => move(i, 1) }, icon("right")),
        h("button", { type: "button", "aria-label": "Tirar foto", onclick: () => { photos.splice(i, 1); drawThumbs(); touched(); } }, icon("trash"))))));
    // Tirar, mover ou acrescentar foto também é alteração (botão não dispara "input" sozinho).
    const touched = () => thumbs.dispatchEvent(new Event("input", { bubbles: true }));
    const move = (i, d) => {
      [photos[i], photos[i + d]] = [photos[i + d], photos[i]];
      drawThumbs();
      touched();
    };
    drawThumbs();

    const types = [...new Set([...state.site.event_types, e.event_type].filter(Boolean))];
    const form = h("form", { class: "form", novalidate: true },
      h("p", { class: "form__error", role: "alert", tabindex: "-1" }),
      field({ label: "Título", name: "title", value: e.title, required: true, placeholder: "Ex.: Casamento de Júlia e Rafael" }),
      h("div", { class: "form__row" },
        field({ label: "Tipo de evento", name: "event_type", as: "select", value: e.event_type, options: [["", "Escolha…"], ...types.map((t) => [t, t])] }),
        field({ label: "Data", name: "event_date", type: "date", value: e.event_date || "" })),
      h("div", { class: "form__row" },
        field({ label: "Convidados", name: "guests", type: "number", min: 1, value: e.guests ?? "" }),
        field({ label: "Local", name: "location", value: e.location, placeholder: "Ex.: Chácara em Valinhos" })),
      field({ label: "Descrição", name: "description", as: "textarea", value: e.description, placeholder: "Cardápio, decoração, o que deixou esse evento especial…" }),
      h("div", { class: "field" },
        h("span", { class: "field__label" }, "Fotos"),
        thumbs,
        uploader({
          onFiles: async (files, busy) => {
            const submit = form.querySelector('[type="submit"]');
            submit.disabled = true; // publicar agora deixaria de fora as fotos ainda subindo
            try {
              const ids = await uploadFiles(files, (n, total) => busy(`Enviando ${n} de ${total}…`));
              photos.push(...ids);
              drawThumbs();
              touched();
            } finally {
              submit.disabled = false;
            }
          },
        }),
        h("p", { class: "field__error", "data-error-for": "image_ids" })),
      h("div", { class: "form__actions" },
        h("button", { class: "btn btn--ghost", type: "button", onclick: dismiss }, "Cancelar"),
        h("button", { class: "btn btn--primary", type: "submit" }, event ? "Salvar alterações" : "Publicar")));

    form.addEventListener("submit", (ev) => {
      ev.preventDefault();
      const v = formValues(form);
      const payload = {
        title: v.title, event_type: v.event_type, event_date: v.event_date || null,
        guests: v.guests ? Number(v.guests) : null, location: v.location, description: v.description, image_ids: photos,
      };
      submitting(form, async () => {
        const saved = event ? await api.put(`/admin/events/${event.id}`, payload) : await api.post("/admin/events", payload);
        close();
        toast(event ? "Evento atualizado." : `"${saved.title}" está no portfólio.`);
        onSaved();
      });
    });
    return form;
  }, { guard: true });
}

/* ---------- Textos e fotos do site ---------- */

async function adminSite(main) {
  let s;
  try {
    s = state.site = await api.get("/site");
    s.quick_replies = await api.get("/admin/quick-replies");
  } catch (err) {
    fill(main, h("div", { class: "empty" }, err.message));
    return;
  }
  const save = async (changes, message = "Site atualizado.") => {
    state.site = await api.patch("/admin/site", changes);
    document.title = `Painel | ${state.site.business_name}`;
    toast(message);
    return state.site;
  };

  const textForm = (title, fields, intro) => {
    const form = h("form", { class: "box", novalidate: true },
      h("div", { class: "box__head" }, h("h2", null, title)),
      intro && h("p", { class: "muted", style: "font-size:14px;margin-top:-8px" }, intro),
      h("p", { class: "form__error", role: "alert", tabindex: "-1" }),
      h("div", { class: "form" }, fields),
      h("div", { class: "form__actions" }, h("button", { class: "btn btn--primary", type: "submit" }, "Salvar")));
    form.addEventListener("input", () => { form.dataset.dirty = ""; });
    form.addEventListener("submit", (e) => {
      e.preventDefault();
      const v = formValues(form);
      if ("founded_year" in v) v.founded_year = v.founded_year ? Number(v.founded_year) : null;
      submitting(form, async () => {
        await save(v);
        delete form.dataset.dirty;
      });
    });
    return form;
  };

  const imageField = (label, key, hint) => {
    const preview = h("div", { class: "image-field__preview" });
    const paint = () => fill(preview, state.site[key] ? img(state.site[key], label) : h("span", null, "Sem foto"));
    paint();
    const input = h("input", { type: "file", accept: "image/jpeg,image/png,image/webp", class: "sr-only" });
    const pick = h("label", { class: "btn btn--ghost btn--small" }, "Trocar foto", input);
    input.addEventListener("change", async () => {
      if (!input.files.length) return;
      pick.firstChild.textContent = "Enviando…";
      const [id] = await uploadFiles(input.files);
      if (id) {
        try {
          await save({ [key]: id }, "Foto atualizada.");
          paint();
        } catch (err) {
          toast(err.message, "error");
        }
      }
      pick.firstChild.textContent = "Trocar foto";
      input.value = "";
    });
    return h("div", { class: "image-field" }, preview,
      h("div", { style: "display:grid;gap:6px" },
        h("strong", null, label), hint && h("span", { class: "muted", style: "font-size:14px" }, hint),
        h("div", { class: "image-field__actions" }, pick,
          h("button", {
            class: "btn btn--ghost btn--small", type: "button",
            onclick: async () => {
              try {
                await save({ [key]: null }, "Foto removida.");
                paint();
              } catch (err) {
                toast(err.message, "error");
              }
            },
          }, "Remover"))));
  };

  const bioThumbs = h("div", { class: "thumbs" });
  const drawBio = () => fill(bioThumbs, state.site.bio_photos.map((p) => h("div", { class: "thumb" },
    img(p.image_id, p.caption),
    p.caption && h("span", { class: "muted", style: "font-size:13px" }, p.caption),
    h("div", { class: "thumb__bar" },
      h("button", {
        type: "button", "aria-label": "Tirar foto",
        onclick: async () => {
          try {
            state.site = await api.del(`/admin/site/bio-photos/${p.id}`);
            drawBio();
            toast("Foto removida.");
          } catch (err) {
            toast(err.message, "error");
          }
        },
      }, icon("trash"), " Tirar")))));
  drawBio();

  fill(main,
    h("div", { class: "admin__head" },
      h("div", null, h("h1", null, "Textos e fotos do site")),
      h("a", { class: "btn btn--ghost", href: "#/", target: "_blank" }, "Ver o site")),

    textForm("Capa", [
      field({ label: "Nome da empresa", name: "business_name", value: s.business_name, required: true }),
      field({ label: "Frase curta (aparece acima do título e no rodapé)", name: "tagline", value: s.tagline }),
      field({ label: "Título da capa", name: "hero_title", value: s.hero_title }),
      field({ label: "Texto da capa", name: "hero_text", as: "textarea", value: s.hero_text }),
    ]),
    h("div", { class: "box" }, h("h2", null, "Foto da capa"),
      imageField("Foto de fundo da capa", "hero_image_id", "Foto deitada (horizontal), de preferência de um evento bem iluminado.")),

    textForm("Sobre mim", [
      h("div", { class: "form__row" },
        field({ label: "Seu nome", name: "owner_name", value: s.owner_name }),
        field({ label: "Como você se apresenta", name: "owner_role", value: s.owner_role, placeholder: "Ex.: Chef e fundadora" })),
      field({ label: "Biografia", name: "bio", as: "textarea", value: s.bio, hint: "Deixe uma linha em branco entre os parágrafos.", style: "min-height:220px" }),
    ]),
    h("div", { class: "box" },
      h("h2", null, "Fotos do Sobre mim"),
      imageField("Sua foto", "owner_image_id", "Foto em pé (vertical) fica melhor."),
      h("strong", null, "Mais fotos (aparecem abaixo da biografia)"),
      bioThumbs,
      uploader({
        onFiles: async (files, busy) => {
          const ids = await uploadFiles(files, (n, total) => busy(`Enviando ${n} de ${total}…`));
          for (const id of ids) state.site = await api.post("/admin/site/bio-photos", { image_id: id });
          drawBio();
          if (ids.length) toast(ids.length === 1 ? "Foto adicionada." : `${ids.length} fotos adicionadas.`);
        },
      })),

    textForm("Nossa história", [
      h("div", { class: "form__row" },
        field({ label: "Título", name: "history_title", value: s.history_title, placeholder: "Ex.: Como tudo começou" }),
        field({ label: "Ano de fundação", name: "founded_year", type: "number", min: 1900, max: 2100, value: s.founded_year ?? "" })),
      field({ label: "Como a empresa foi fundada", name: "history", as: "textarea", value: s.history, hint: "Deixe uma linha em branco entre os parágrafos.", style: "min-height:240px" }),
    ]),
    h("div", { class: "box" }, h("h2", null, "Foto da história"), imageField("Foto da seção Nossa história", "history_image_id")),

    listEditor({
      title: "O que está incluído", key: "included", save,
      intro: "Aparece no início do site, em cartões com ✓. Ex.: cardápio, equipe, louças, montagem.",
      fields: [["title", "Item", 80], ["text", "Explicação curta (opcional)", 300]],
      addLabel: "Adicionar item", suggestions: SUGGESTED.included,
    }),
    listEditor({
      title: "Depoimentos de clientes", key: "testimonials", save,
      intro: "Use só depoimentos reais, com a autorização da pessoa. Aparecem no início do site. Os que vieram da aba Avaliações não podem ser alterados; se tirar um daqui, ele sai do ar.",
      fields: [["name", "Nome (ex.: Júlia e Rafael)", 80], ["event", "Festa (ex.: Casamento)", 80], ["text", "O que a pessoa disse", 600, "textarea"]],
      addLabel: "Adicionar depoimento",
    }),
    listEditor({
      title: "Perguntas frequentes", key: "faq", save,
      intro: "As dúvidas que os clientes mais mandam. Aparecem no início do site, antes do convite final.",
      fields: [["question", "Pergunta", 200], ["answer", "Resposta", 1500, "textarea"]],
      addLabel: "Adicionar pergunta", suggestions: SUGGESTED.faq,
    }),

    listEditor({
      title: "Respostas prontas (só você vê)", key: "quick_replies",
      save: async (changes, message) => {
        state.site.quick_replies = await api.put("/admin/quick-replies", { items: changes.quick_replies });
        toast(message);
      },
      intro: "Frases que você insere na conversa com um clique. Edite o texto depois de inserir, se precisar.",
      fields: [["title", "Nome do botão (ex.: Data livre)", 40], ["text", "Mensagem", 1000, "textarea"]],
      addLabel: "Adicionar resposta",
    }),

    textForm("Contato", [
      h("div", { class: "form__row" },
        field({ label: "Telefone / WhatsApp", name: "phone", value: s.phone }),
        field({ label: "E-mail", name: "email", type: "email", value: s.email })),
      h("div", { class: "form__row" },
        field({ label: "Instagram (sem @)", name: "instagram", value: s.instagram }),
        field({ label: "Cidade", name: "city", value: s.city })),
      h("div", { class: "form__row" },
        field({ label: "Razão social", name: "legal_name", value: s.legal_name }),
        field({ label: "CNPJ", name: "cnpj", value: s.cnpj, placeholder: "00.000.000/0000-00" })),
      field({ label: "Endereço completo", name: "address", value: s.address, hint: "A lei exige a identificação da empresa em site de quem vende. Aparece no rodapé e nas páginas de privacidade e termos." }),
    ], "Aparece no rodapé do site."));
}

/* Pontos de partida para a Gracielle ajustar (depoimentos não: precisam ser reais). */
const SUGGESTED = {
  faq: [
    { question: "Com quanto tempo de antecedência devo reservar?", answer: "Para casamentos e festas grandes, o ideal é de 4 a 6 meses. Eventos menores costumam dar certo com 30 dias. Pergunte pela sua data!" },
    { question: "Vocês atendem fora da cidade?", answer: "Sim. Atendemos a cidade e a região; para locais mais distantes, o deslocamento da equipe entra no orçamento." },
    { question: "Dá para fazer uma degustação?", answer: "Sim. Depois de fechar o cardápio, marcamos uma degustação para você provar e ajustar os pratos." },
    { question: "Existe um número mínimo de convidados?", answer: "Conte sobre o evento: a gente vê o que é possível para o seu número de convidados." },
  ],
  included: [
    { title: "Cardápio sob medida", text: "Montado com você, provado na degustação." },
    { title: "Equipe de serviço", text: "Garçons e copeiros durante toda a festa." },
    { title: "Louças e talheres", text: "Pratos, copos, talheres e utensílios de serviço." },
    { title: "Montagem da mesa", text: "Mesa posta e decoração do buffet e dos doces." },
  ],
};

/** Editor de uma lista do site (perguntas, depoimentos, itens): adicionar, ordenar, tirar. */
function listEditor({ title, intro, key, fields, addLabel, suggestions, save }) {
  let items = (state.site[key] || []).map((item) => ({ ...item }));
  // Como a lista estava ao carregar: o servidor recusa se os depoimentos mudaram desde então.
  let base = state.site[key] || [];
  const rows = h("div", { class: "list-editor" });
  const form = h("form", { class: "box", novalidate: true });

  const draw = () => {
    fill(rows, items.length ? items.map((item, i) => h("fieldset", { class: "list-editor__row" },
      h("legend", { class: "sr-only" }, `${title}: item ${i + 1}`),
      h("div", { class: "form" }, fields.map(([name, label, max, as]) => {
        const f = field({ label, name: `${key}.${i}.${name}`, as: as || "input", value: item[name] || "", maxlength: max });
        f.querySelector("input, textarea").addEventListener("input", (e) => (item[name] = e.target.value));
        return f;
      })),
      h("div", { class: "list-editor__tools" },
        h("button", { class: "btn btn--ghost btn--small", type: "button", disabled: i === 0, "aria-label": "Subir", onclick: () => move(i, -1) }, icon("up")),
        h("button", { class: "btn btn--ghost btn--small", type: "button", disabled: i === items.length - 1, "aria-label": "Descer", onclick: () => move(i, 1) }, icon("down")),
        h("button", { class: "btn btn--ghost btn--small", type: "button", onclick: () => { items.splice(i, 1); touched(); draw(); } }, icon("trash"), " Tirar"))))
      : h("p", { class: "muted" }, "Nada aqui ainda: enquanto a lista estiver vazia, esta parte não aparece no site."));
  };
  const touched = () => { form.dataset.dirty = ""; };
  form.addEventListener("input", touched);
  const move = (i, d) => {
    [items[i], items[i + d]] = [items[i + d], items[i]];
    touched();
    draw();
  };
  draw();

  fill(form,
    h("div", { class: "box__head" }, h("h2", null, title)),
    h("p", { class: "muted", style: "font-size:14px;margin-top:-8px" }, intro),
    h("p", { class: "form__error", role: "alert", tabindex: "-1" }),
    rows,
    h("div", { class: "form__actions", style: "justify-content:space-between;flex-wrap:wrap" },
      h("div", { style: "display:flex;gap:8px;flex-wrap:wrap" },
        h("button", { class: "btn btn--ghost", type: "button", disabled: items.length >= 12, onclick: () => { items.push({}); draw(); } }, addLabel),
        suggestions && !items.length && h("button", { class: "btn btn--ghost", type: "button", onclick: (e) => { items = suggestions.map((x) => ({ ...x })); touched(); draw(); e.currentTarget.remove(); } }, "Começar com sugestões")),
      h("button", { class: "btn btn--primary", type: "submit" }, "Salvar")));
  form.addEventListener("submit", (e) => {
    e.preventDefault();
    const clean = items
      .map((item) => Object.fromEntries(fields.map(([name]) => [name, (item[name] || "").trim()])))
      .filter((item) => Object.values(item).some(Boolean));
    submitting(form, async () => {
      const check = key === "testimonials" ? { testimonials_base: base } : {};
      await save({ [key]: clean, ...check }, `${title}: salvo.`);
      delete form.dataset.dirty;
      base = state.site[key] || [];
      items = (state.site[key] || []).map((item) => ({ ...item }));
      draw();
    });
  });
  return form;
}

/* ---------- Avaliações ---------- */

async function adminReviews(main) {
  const area = h("div", { class: "review-list" }, loading());
  fill(main,
    h("div", { class: "admin__head" },
      h("div", null, h("h1", null, "Avaliações dos clientes"),
        h("p", { class: "muted" }, "Só vai para o site o que o cliente autorizou e você publicar."))),
    area);

  async function load() {
    try {
      const list = await api.get("/admin/reviews");
      fill(area, list.length ? list.map(card)
        : h("div", { class: "empty" }, "Nenhuma avaliação ainda. Depois do evento, abra o pedido fechado e toque em Pedir avaliação."));
    } catch (err) {
      fill(area, h("div", { class: "empty" }, err.message));
    }
  }

  /** Faz a ação e mostra a lista como ficou; se o servidor recusar, também (o texto pode ter mudado). */
  async function act(task, message) {
    area.querySelectorAll("button").forEach((b) => (b.disabled = true));
    try {
      await task();
      toast(message);
      state.site = await api.get("/site").catch(() => state.site); // os depoimentos mudaram
    } catch (err) {
      toast(err.message, "error");
    }
    await load();
  }

  const askDelete = (r) => openModal("Apagar avaliação?", (close) => h("div", { class: "form" },
    h("p", null, `A avaliação de ${r.client_name} será apagada${r.published ? " e sai do site" : ""}. Não dá para desfazer.`),
    h("div", { class: "form__actions" },
      h("button", { class: "btn btn--ghost", type: "button", onclick: close }, "Voltar"),
      h("button", { class: "btn btn--danger", type: "button", onclick: () => { close(); act(() => api.del(`/admin/reviews/${r.id}`), "Avaliação apagada."); } }, "Apagar avaliação"))));

  const card = (r) => h("article", { class: "box", "aria-label": `Avaliação de ${r.client_name}` },
    h("div", { class: "box__head" },
      h("div", null, h("h2", null, r.client_name),
        h("p", { class: "muted" }, `${r.event_type} em ${fmtDate(r.event_date)}`)),
      h("span", { class: `status status--${r.published ? "fechado" : "nao_fechado"}` }, r.published ? "No site" : "Fora do site")),
    starRow(r.rating),
    h("p", { class: "review-text" }, r.text),
    h("p", { class: "field__hint" }, r.published ? `Aparece como ${r.public_name}`
      : r.publish_consent ? `O cliente autorizou publicar. Vai aparecer como ${r.public_name}` : "O cliente não autorizou publicar no site."),
    h("div", { class: "form__actions" },
      h("a", { class: "btn btn--ghost btn--small", href: `#/painel/pedidos/${r.quote_id}` }, "Ver pedido"),
      h("button", { class: "btn btn--ghost btn--small btn--danger", type: "button", onclick: () => askDelete(r) }, "Apagar"),
      r.published
        ? h("button", { class: "btn btn--ghost btn--small", type: "button", onclick: () => act(() => api.post(`/admin/reviews/${r.id}/unpublish`), "Avaliação fora do site.") }, "Tirar do site")
        : r.publish_consent && h("button", { class: "btn btn--primary btn--small", type: "button", onclick: () => act(() => api.post(`/admin/reviews/${r.id}/publish`, { updated_at: r.updated_at, public_name: r.public_name }), "Avaliação publicada.") }, "Publicar no site")));

  await load();
}

/* ---------- Clientes ---------- */

/* ---------- Notificações ---------- */

const PLAN_STATUS = { programada: "Programada", enviando: "Enviando", enviada: "Enviada", pulada: "Não enviada" };

async function adminPush(main) {
  fill(main, loading());
  let d;
  try {
    d = await api.get("/admin/push");
  } catch (err) {
    fill(main, h("div", { class: "empty" }, err.message));
    return;
  }
  const stat = (n, label) => h("div", { class: "push-stat" }, h("strong", null, NUMBER.format(n)), h("span", null, label));
  fill(main,
    h("div", { class: "admin__head" },
      h("div", null, h("h1", null, "Notificações"))),
    h("p", { class: "muted", style: "max-width:720px" },
      `Os clientes que ativam as notificações recebem ${plural(d.per_day, "mensagem", "mensagens")} por dia, em horários sorteados entre ${d.start_hour}h e ${d.end_hour}h (horário de Brasília). Depois das ${d.end_hour}h nada é enviado.`),
    h("p", { class: "muted", style: "max-width:720px" },
      "Os avisos da conversa chegam na hora, a qualquer horário: você recebe quando chega um pedido de orçamento ou uma mensagem de cliente, e o cliente recebe quando você responde."),
    h("div", { class: "push-stats" },
      stat(d.clients, d.clients === 1 ? "cliente com notificações" : "clientes com notificações"),
      stat(d.devices, d.devices === 1 ? "aparelho" : "aparelhos"),
      stat(d.sent_7_days, "entregas nos últimos 7 dias")),
    h("section", { class: "push-today" },
      h("h2", null, "Hoje"),
      d.today.length
        ? h("ol", null, d.today.map((p) => h("li", { class: `is-${p.status}` },
            h("time", null, p.time), h("span", null, p.title), h("em", null, PLAN_STATUS[p.status] || p.status))))
        : h("p", { class: "muted" }, `Os horários de hoje já passaram. Amanhã o site sorteia novos horários a partir das ${d.start_hour}h.`)),
    pushCard({ owner: true }),
    h("section", { class: "push-catalog" },
      h("h2", null, "Mensagens que podem ser enviadas"),
      h("p", { class: "muted" }, "O site alterna entre estas mensagens, sem repetir as mais recentes. \"{nome}\" vira o primeiro nome do cliente."),
      h("ul", null, d.messages.map((m) => h("li", null,
        h("span", { class: `push-tone push-tone--${m.tone}` }, m.tone === "divertida" ? "Divertida" : "Convite"),
        h("strong", null, fillPlaceholders(m.title)),
        h("p", null, fillPlaceholders(m.body)))))));
}

function fillPlaceholders(text) {
  return text
    .replaceAll("{empresa}", state.site.business_name)
    .replaceAll("{chef}", firstName(state.site.owner_name, "equipe"));
}

/** Cliente esqueceu a senha: gera uma provisória para mandar pelo WhatsApp. */
function resetClientPassword(c) {
  openModal(`Nova senha para ${firstName(c.name)}`, (close) => {
    const body = h("div", { class: "form" },
      h("p", null, `A senha atual de ${c.name} deixa de valer e a pessoa sai da conta em todos os aparelhos. Depois de entrar, ela pode trocar em Minha conta → Trocar senha.`),
      h("div", { class: "form__actions" },
        h("button", { class: "btn btn--ghost", type: "button", onclick: close }, "Cancelar"),
        h("button", {
          class: "btn btn--primary", type: "button",
          onclick: async (e) => {
            e.currentTarget.disabled = true;
            try {
              const { password } = await api.post(`/admin/clients/${c.id}/password`);
              const wa = whatsappLink(c.phone);
              const text = encodeURIComponent(`Olá, ${firstName(c.name)}! Sua senha provisória no site da ${state.site.business_name} é: ${password}\nDepois de entrar, troque em Minha conta → Trocar senha.`);
              fill(body,
                h("p", null, "Senha provisória criada:"),
                h("p", { class: "temp-password" }, password),
                h("div", { class: "form__actions" },
                  h("button", { class: "btn btn--ghost", type: "button", onclick: close }, "Fechar"),
                  wa && h("a", { class: "btn btn--primary", href: `${wa}?text=${text}`, target: "_blank", rel: "noopener" }, "Enviar pelo WhatsApp")));
            } catch (err) {
              toast(err.message, "error");
              close();
            }
          },
        }, "Criar senha provisória")));
    return body;
  });
}

async function adminClients(main) {
  const area = h("div", null, loading());
  const search = h("input", { class: "input", type: "search", autocomplete: "off", spellcheck: false, placeholder: "Buscar por nome, e-mail ou cidade", "aria-label": "Buscar cliente", style: "max-width:420px" });
  fill(main,
    h("div", { class: "admin__head" },
      h("div", null, h("h1", null, "Clientes cadastrados"))),
    search, area);

  async function load() {
    try {
      const clients = await api.get("/admin/clients", { q: search.value.trim() });
      fill(area, clients.length
        ? h("div", { class: "table-wrap" }, h("table", null,
          h("thead", null, h("tr", null, ["Nome", "Contato", "Cidade", "Cadastro", "Pedidos", "Senha"].map((t) => h("th", { scope: "col" }, t)))),
          h("tbody", null, clients.map((c) => {
            const wa = whatsappLink(c.phone);
            return h("tr", null,
              h("td", null, h("strong", null, c.name)),
              h("td", null, h("a", { href: `mailto:${c.email}` }, c.email), h("br"),
                c.phone || "—", wa && h("a", { href: wa, target: "_blank", rel: "noopener", style: "margin-left:8px;font-size:13px" }, "WhatsApp")),
              h("td", null, c.city || "—"),
              h("td", null, DATE_SHORT.format(new Date(c.created_at))),
              h("td", null, c.quotes
                ? h("a", { href: "#/painel", onclick: () => { adminFilters.q = c.email; adminFilters.status = ""; } }, plural(c.quotes, "pedido", "pedidos"))
                : h("span", { class: "muted" }, "Nenhum")),
              h("td", null, h("button", { class: "btn btn--ghost btn--small", type: "button", onclick: () => resetClientPassword(c) }, "Nova senha")));
          }))))
        : h("div", { class: "empty" }, search.value ? "Nenhum cliente encontrado." : "Os clientes que criarem conta aparecem aqui."));
    } catch (err) {
      fill(area, h("div", { class: "empty" }, err.message));
    }
  }
  search.addEventListener("input", debounce(load));
  await load();
}

boot();
