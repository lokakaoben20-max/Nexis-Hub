// Console d'équipe NexisHub (ordinateur).
// Règles : aucune donnée n'est insérée comme HTML (textContent seulement),
// aucune décision d'argent ne part d'ici sans la confirmation du téléphone.
"use strict";

(function () {
  const API = "/api/console/v1";
  const app = document.getElementById("app");
  const state = { me: null, summary: null, timers: [], payoutTab: "awaiting_approval" };

  // --- Outils -----------------------------------------------------------------

  function el(tag, props, ...children) {
    const node = document.createElement(tag);
    for (const [key, value] of Object.entries(props || {})) {
      if (value === null || value === undefined || value === false) continue;
      if (key === "class") node.className = value;
      else if (key === "text") node.textContent = value;
      else if (key.startsWith("on")) node.addEventListener(key.slice(2), value);
      else node.setAttribute(key, value === true ? "" : String(value));
    }
    for (const child of children.flat()) {
      if (child === null || child === undefined || child === false) continue;
      node.append(child instanceof Node ? child : document.createTextNode(String(child)));
    }
    return node;
  }

  function clearTimers() {
    for (const timer of state.timers) clearInterval(timer);
    state.timers = [];
  }

  function every(ms, fn) {
    const timer = setInterval(fn, ms);
    state.timers.push(timer);
    return timer;
  }

  class ApiError extends Error {
    constructor(status, code) {
      super(code);
      this.status = status;
      this.code = code;
    }
  }

  async function api(method, path, body) {
    const options = { method, credentials: "same-origin", headers: { "X-Nexis-Console": "1" } };
    if (body !== undefined) {
      options.headers["Content-Type"] = "application/json";
      options.body = JSON.stringify(body);
    }
    let response;
    try {
      response = await fetch(API + path, options);
    } catch (error) {
      throw new ApiError(0, "network");
    }
    let data = null;
    try {
      data = await response.json();
    } catch (error) {
      data = null;
    }
    if (!response.ok) {
      const code = data && data.detail && data.detail.code ? data.detail.code : "error";
      if (response.status === 401 && path !== "/logout") {
        showLogin(code === "unauthorized" ? null : code);
      }
      throw new ApiError(response.status, code);
    }
    return data;
  }

  const MESSAGES = {
    network: "La console ne joint pas le serveur. Vérifiez la connexion.",
    too_many_requests: "Trop de tentatives. Réessayez dans quelques minutes.",
    own_payout: "C'est votre propre retrait : un autre admin doit le valider.",
    same_reviewer: "Vous avez pris la première décision : la révision revient à un autre admin.",
    payouts_paused: "Les versements sont coupés. Rouvrez-les d'abord.",
    payments_paused: "Les encaissements sont coupés. Rouvrez-les d'abord.",
    insufficient_balance: "Le solde ne suffit pas pour ce retrait.",
    already_decided: "Une décision a déjà été prise.",
    already_resolved: "Ce paiement a déjà été réglé.",
    already_settled: "Cette mission est déjà réglée.",
    not_disputed: "Cette mission n'est plus en litige.",
    invalid_state: "Cet élément a changé entre-temps. La liste est à jour.",
    invalid_percentage: "La part du prestataire doit aller de 0 à 100.",
    received_amount_too_low: "Le montant reçu ne suffit pas pour payer la mission.",
    gateway_unavailable: "L'opérateur ne répond pas. Réessayez plus tard.",
    gateway_not_confirmed: "L'opérateur n'a pas confirmé. Réessayez plus tard.",
    payout_not_found: "Ce retrait n'existe plus.",
    dispute_not_found: "Ce litige n'est plus ouvert.",
    payment_intent_not_found: "Ce paiement n'existe plus.",
    unknown_switch: "Flux inconnu.",
    invalid_request: "Demande incomplète.",
    confirmation_not_found: "Cette confirmation n'existe plus.",
    session_closed: "La session de la console s'est fermée.",
    replaced: "Une nouvelle confirmation a remplacé celle-ci.",
    cancelled_on_computer: "Confirmation annulée.",
    refused_on_phone: "Refusée sur le téléphone. Par sécurité, la console s'est fermée.",
    wrong_number: "Mauvais nombre choisi sur le téléphone. Par sécurité, la console s'est fermée.",
    phone_revoked: "Ce téléphone n'est plus autorisé. Reconnectez la console.",
    not_admin: "Ce compte n'est pas admin.",
    expired: "La session a expiré. Reconnectez la console.",
    idle: "Session fermée après une heure sans activité.",
    checks_required: "Cochez tous les contrôles avant de valider.",
    identity_not_verified: "L'identité de cette personne n'est pas vérifiée : elle doit la faire dans l'app, puis un vérificateur l'accepte.",
    photo_not_verified: "La photo de profil de ce prestataire n'est pas encore acceptée : un vérificateur la compare d'abord à sa pièce.",
    photo_not_pending: "Cette photo a changé entre-temps. La liste est à jour.",
    photo_not_found: "Cette photo n'existe plus.",
    identity_reviewer_required: "La lecture des pièces d'identité est réservée aux vérificateurs désignés.",
    identity_submission_not_found: "Ce dossier d'identité n'existe plus.",
    identity_submission_not_pending: "Ce dossier a changé entre-temps. La liste est à jour.",
    reviewer_is_subject: "C'est votre propre dossier : un autre vérificateur doit décider.",
    reason_required: "Choisissez une raison.",
    reason_text_too_long: "Le message est trop long.",
    file_deleted: "Ce fichier a été effacé à la fin de sa durée de conservation.",
    file_storage_unavailable: "Le coffre des fichiers est indisponible. Réessayez plus tard.",
    provider_not_pending: "Ce prestataire n'est plus en attente de vérification.",
    provider_not_found: "Ce prestataire n'existe plus.",
    already_reviewed: "Une réponse a déjà été donnée.",
    too_many_services: "Ce prestataire a déjà le nombre maximum de services.",
    unknown_service: "Ce service n'est plus au catalogue.",
    diagnostic_not_held: "Ce diagnostic n'attend plus de décision.",
    admin_is_party: "Vous êtes client ou prestataire de cette mission : un autre admin doit trancher.",
    rate_invalid: "Écrivez le taux en francs pour 1 dollar, par exemple 2850.",
    rate_out_of_bounds: "Ce taux sort des bornes prévues. Vérifiez le nombre de zéros.",
    organization_submission_not_found: "Ce dossier d'entreprise n'existe plus.",
    organization_submission_not_pending: "Ce dossier a changé entre-temps. La liste est à jour.",
    reviewer_is_member: "Vous êtes membre de cette entreprise : un autre admin doit décider.",
    message_too_long: "Le message est trop long.",
  };

  function message(code) {
    return MESSAGES[code] || "Action impossible (" + code + ").";
  }

  function toast(text, tone) {
    const node = el("div", { class: "toast" + (tone === "red" ? " red" : ""), role: "status", text });
    document.body.append(node);
    setTimeout(() => node.remove(), 5000);
  }

  const amountFormat = new Intl.NumberFormat("fr-FR", { maximumFractionDigits: 2 });
  function money(value, currency) {
    if (value === null || value === undefined) return "-";
    const number = Number(value);
    return (Number.isFinite(number) ? amountFormat.format(number) : value) + " " + (currency || "");
  }

  const dateFormat = new Intl.DateTimeFormat("fr-FR", { dateStyle: "medium", timeStyle: "short" });
  function when(value) {
    if (!value) return "-";
    const date = new Date(/Z|[+-]\d\d:\d\d$/.test(value) ? value : value + "Z");
    return Number.isNaN(date.getTime()) ? value : dateFormat.format(date);
  }

  function parseTime(value) {
    return new Date(/Z|[+-]\d\d:\d\d$/.test(value) ? value : value + "Z").getTime();
  }

  function brand(dark) {
    return el(
      "div",
      { class: "brand" },
      el("img", { src: "/console/assets/favicon.svg", alt: "" }),
      dark ? "NexisHub" : "NexisHub Équipe"
    );
  }

  function svgFrom(text) {
    const parsed = new DOMParser().parseFromString(text, "image/svg+xml");
    const root = parsed.documentElement;
    if (!root || root.nodeName.toLowerCase() !== "svg") return el("span", { text: "QR indisponible" });
    for (const script of root.querySelectorAll("script, foreignObject")) script.remove();
    root.removeAttribute("width");
    root.removeAttribute("height");
    root.setAttribute("role", "img");
    root.setAttribute("aria-label", "Code à scanner avec l'application NexisHub");
    return document.importNode(root, true);
  }

  // --- Connexion ----------------------------------------------------------------

  async function showLogin(reason) {
    clearTimers();
    closeDialog();
    state.me = null;
    const qr = el("div", { class: "qr dim" });
    const status = el("p", { class: "muted", text: "Préparation du code…" });
    const renew = el("button", { class: "primary", hidden: true, text: "Nouveau code", onclick: () => start() });
    const card = el(
      "div",
      { class: "login-card" },
      el("h1", { text: "Ouvrir la console" }),
      reason ? el("p", { class: "notice red", text: message(reason) }) : null,
      qr,
      el(
        "ol",
        { class: "steps" },
        el("li", { text: "Ouvrez NexisHub sur votre téléphone." }),
        el("li", { text: "Profil, Espace équipe, Connecter un ordinateur." }),
        el("li", { text: "Scannez ce code, puis confirmez avec Face ID ou votre empreinte." })
      ),
      status,
      renew
    );
    app.replaceChildren(
      el(
        "div",
        { class: "login" },
        el(
          "aside",
          { class: "login-side" },
          brand(false),
          el(
            "div",
            {},
            el("h1", { text: "La console de l'équipe" }),
            el("p", {
              text:
                "Pas de mot de passe : votre téléphone vérifié vous connecte. Chaque décision d'argent se confirme ensuite sur ce téléphone.",
            })
          ),
          el("p", { class: "small", text: "Session de 8 heures au plus, fermée après une heure sans activité." })
        ),
        el("main", { class: "login-main" }, card)
      )
    );

    async function start() {
      clearTimers();
      renew.hidden = true;
      status.textContent = "Préparation du code…";
      qr.classList.add("dim");
      let login;
      try {
        login = await api("POST", "/logins");
      } catch (error) {
        status.textContent = message(error.code);
        renew.hidden = false;
        return;
      }
      qr.replaceChildren(svgFrom(login.qr_svg));
      qr.classList.remove("dim");
      status.textContent = "En attente du téléphone…";
      let busy = false;
      every(2000, async () => {
        if (busy) return;
        busy = true;
        try {
          const result = await api("POST", "/logins/" + encodeURIComponent(login.login_id) + "/finish", {
            browser_secret: login.browser_secret,
          });
          if (result.status === "scanned") {
            status.textContent = "Code scanné. Confirmez sur le téléphone.";
            qr.classList.add("dim");
          } else if (result.status === "approved") {
            clearTimers();
            status.textContent = "Connexion…";
            await openShell();
          } else if (result.status === "refused") {
            clearTimers();
            qr.classList.add("dim");
            status.textContent = "Connexion refusée sur le téléphone.";
            renew.hidden = false;
          } else if (result.status === "expired") {
            clearTimers();
            qr.classList.add("dim");
            status.textContent = "Le code a expiré.";
            renew.hidden = false;
          }
        } catch (error) {
          if (error.code === "console_login_expired" || error.code === "console_login_not_found") {
            clearTimers();
            qr.classList.add("dim");
            status.textContent = "Le code a expiré.";
            renew.hidden = false;
          }
        } finally {
          busy = false;
        }
      });
    }

    start();
  }

  // --- Cadre ----------------------------------------------------------------------

  const PAGES = {
    accueil: { title: "Accueil", render: renderHome },
    retraits: { title: "Retraits", render: renderPayouts, badge: "payouts" },
    litiges: { title: "Litiges", render: renderDisputes, badge: "disputes" },
    montants: { title: "Montants différents", render: renderMismatches, badge: "mismatches" },
    diagnostics: { title: "Diagnostics bloqués", render: renderHeldDiagnostics, badge: "held_diagnostics" },
    taux: { title: "Taux du dollar", render: renderRate },
    prestataires: { title: "Prestataires à vérifier", render: renderProviders, badge: "providers" },
    ajouts: { title: "Ajouts de services", render: renderAdditions, badge: "service_additions" },
    demandes: { title: "Demandes", render: renderRequests, badge: "requests" },
    identites: { title: "Identités", render: renderIdentities, badge: "identities", reviewerOnly: true },
    entreprises: { title: "Entreprises", render: renderOrganizations, badge: "organizations" },
    missions: { title: "Missions", render: renderMissions },
    clients: { title: "Clients", render: renderClients },
    interrupteurs: { title: "Interrupteurs", render: renderSwitches },
  };
  const NAV = [
    { title: null, items: ["accueil"] },
    { title: "Argent", items: ["retraits", "litiges", "montants", "diagnostics", "taux"] },
    { title: "Équipe", items: ["prestataires", "identites", "entreprises", "ajouts", "demandes"] },
    { title: "Suivi", items: ["missions", "clients"] },
    { title: "Sécurité", items: ["interrupteurs"] },
  ];

  function currentPage() {
    const name = location.hash.replace(/^#/, "");
    return PAGES[name] && visible(name) ? name : "accueil";
  }

  function visible(name) {
    return !PAGES[name].reviewerOnly || Boolean(state.me && state.me.identity_reviewer);
  }

  async function openShell() {
    try {
      state.me = await api("GET", "/me");
    } catch (error) {
      if (error.status !== 401) showLogin(error.code);
      return;
    }
    await refreshSummary();
    renderShell();
  }

  async function refreshSummary() {
    try {
      const [money, team] = await Promise.all([api("GET", "/summary"), api("GET", "/team-summary")]);
      const waiting = Object.assign({}, money.waiting, team.waiting);
      waiting.requests = (team.waiting.client_requests || 0) + (team.waiting.service_requests || 0);
      state.summary = { waiting, switches: money.switches };
    } catch (error) {
      state.summary = state.summary || null;
    }
  }

  function renderShell() {
    clearTimers();
    const page = currentPage();
    const nav = NAV.map((group) =>
      el(
        "div",
        { class: "nav-group" },
        group.title ? el("div", { class: "nav-title", text: group.title }) : null,
        group.items.filter(visible).map((name) => {
          const info = PAGES[name];
          const count = info.badge && state.summary ? waitingCount(info.badge) : 0;
          return el(
            "a",
            { class: "nav-item" + (name === page ? " active" : ""), href: "#" + name, "aria-current": name === page ? "page" : null },
            el("span", { text: info.title }),
            count ? el("span", { class: "badge", text: String(count) }) : null
          );
        })
      )
    );
    const main = el("main", { class: "main", id: "page" });
    app.replaceChildren(
      el(
        "div",
        { class: "shell" },
        el(
          "nav",
          { class: "sidebar", "aria-label": "Menu de la console" },
          brand(true),
          nav,
          el(
            "div",
            { class: "sidebar-foot" },
            el("strong", { text: state.me.name }),
            el("span", { class: "muted", text: "Confirmations sur " + state.me.phone_label }),
            el("button", { text: "Se déconnecter", onclick: logout })
          )
        ),
        main
      )
    );
    document.title = PAGES[page].title + " · Console NexisHub";
    PAGES[page].render(main);
    every(30000, async () => {
      await refreshSummary();
      updateBadges();
    });
  }

  // « Identités » attend les dossiers et les photos de profil à comparer.
  function waitingCount(badge) {
    const waiting = state.summary.waiting;
    if (badge === "identities") return (waiting.identities || 0) + (waiting.profile_photos || 0);
    return waiting[badge];
  }

  function updateBadges() {
    if (!state.summary) return;
    for (const link of document.querySelectorAll(".nav-item")) {
      const name = link.getAttribute("href").slice(1);
      const info = PAGES[name];
      if (!info || !info.badge) continue;
      const count = waitingCount(info.badge);
      const old = link.querySelector(".badge");
      if (old) old.remove();
      if (count) link.append(el("span", { class: "badge", text: String(count) }));
    }
  }

  async function logout() {
    try {
      await api("POST", "/logout");
    } catch (error) {
      // La session est fermée côté serveur de toute façon.
    }
    showLogin(null);
  }

  window.addEventListener("hashchange", () => {
    if (state.me) renderShell();
  });

  function head(title, subtitle, ...extra) {
    return el(
      "div",
      { class: "page-head" },
      el("div", {}, el("h1", { text: title }), subtitle ? el("p", { class: "muted", text: subtitle }) : null),
      extra
    );
  }

  function loading(main) {
    main.append(el("p", { class: "muted", text: "Chargement…" }));
  }

  function failure(main, error) {
    main.replaceChildren(el("p", { class: "notice red", text: message(error.code) }));
  }

  async function reload() {
    await refreshSummary();
    renderShell();
  }

  // --- Accueil ---------------------------------------------------------------------

  function renderHome(main) {
    const waiting = state.summary ? state.summary.waiting : {};
    const switches = state.summary ? state.summary.switches : [];
    const stat = (name, label, hint) =>
      el(
        "a",
        { class: "card stat", href: "#" + name },
        el("div", { class: "muted", text: label }),
        el("div", { class: "count", text: String(waiting[PAGES[name].badge] || 0) }),
        el("div", { class: "small muted", text: hint })
      );
    const closed = switches.filter((item) => !item.is_open);
    main.replaceChildren(
      head("Bonjour " + state.me.name, "Ce qui attend l'équipe aujourd'hui."),
      closed.length
        ? el(
            "p",
            { class: "notice red" },
            closed.map((item) => switchText(item.name).closed).join(". ") + ". ",
            el("a", { href: "#interrupteurs", text: "Voir les interrupteurs" })
          )
        : null,
      el(
        "div",
        { class: "grid-3" },
        stat("retraits", "Retraits à valider", "Argent demandé par les prestataires"),
        stat("litiges", "Litiges ouverts", "Missions contestées à trancher"),
        stat("montants", "Montants différents", "Paiements reçus d'un autre montant"),
        stat("diagnostics", "Diagnostics bloqués", "« Ce n'est pas lui » sur un diagnostic payé"),
        stat("prestataires", "Prestataires à vérifier", "Pièce d'identité à contrôler"),
        stat("ajouts", "Ajouts de services", "Prestataires qui proposent un service de plus"),
        stat("demandes", "Demandes", "Besoins de clients et services proposés")
      )
    );
  }

  // --- Confirmation au téléphone ----------------------------------------------------

  let dialogNode = null;
  let confirmationTimer = null;

  function closeDialog() {
    if (confirmationTimer) clearInterval(confirmationTimer);
    confirmationTimer = null;
    if (dialogNode) dialogNode.remove();
    dialogNode = null;
  }

  function dialog(...children) {
    closeDialog();
    dialogNode = el("div", { class: "overlay" }, el("div", { class: "dialog", role: "dialog", "aria-modal": "true" }, children));
    document.body.append(dialogNode);
    const first = dialogNode.querySelector("input, textarea, button.primary, button");
    if (first) first.focus();
    return dialogNode;
  }

  async function askPhone(summaryText, action, target, params) {
    let answer;
    try {
      answer = await api("POST", "/confirmations", { action, target: String(target), params: params || {} });
    } catch (error) {
      if (error.status !== 401) toast(message(error.code), "red");
      return;
    }
    const confirmation = answer.confirmation;
    const countdown = el("p", { class: "countdown" });
    const cancel = el("button", { text: "Annuler" });
    dialog(
      el("h2", { text: "Confirmez sur votre téléphone" }),
      el("p", { class: "muted", text: summaryText }),
      el("div", { class: "number mono", "aria-label": "Nombre à choisir", text: String(confirmation.number) }),
      el("p", { text: "Sur votre " + confirmation.phone_label + ", choisissez ce nombre puis confirmez avec Face ID ou votre empreinte." }),
      countdown,
      el("div", { class: "buttons" }, cancel)
    );
    const expires = parseTime(confirmation.expires_at);
    const path = "/confirmations/" + encodeURIComponent(confirmation.id);
    let busy = false;
    let finished = false;

    cancel.addEventListener("click", async () => {
      finished = true;
      closeDialog();
      try {
        await api("POST", path + "/cancel");
      } catch (error) {
        // Déjà fermée : rien à annuler.
      }
    });

    const tick = async () => {
      const left = Math.max(0, Math.round((expires - Date.now()) / 1000));
      countdown.textContent = "Temps restant : " + Math.floor(left / 60) + ":" + String(left % 60).padStart(2, "0");
      if (busy || finished) return;
      busy = true;
      try {
        const current = (await api("GET", path)).confirmation;
        if (current.status === "pending" || current.status === "executing") return;
        finished = true;
        closeDialog();
        if (current.status === "done") {
          toast("Confirmé sur le téléphone. C'est fait.");
          reload();
        } else if (current.status === "failed") {
          toast(message(current.result_code), "red");
          reload();
        } else if (current.status === "refused") {
          showLogin(current.result_code);
        } else if (current.status === "expired") {
          toast("Temps écoulé : rien n'a été fait.", "red");
        } else if (current.status === "cancelled" && current.result_code !== "cancelled_on_computer") {
          toast(message(current.result_code), "red");
        }
      } catch (error) {
        if (error.status !== 401 && error.status !== 0) {
          finished = true;
          closeDialog();
          toast(message(error.code), "red");
        }
      } finally {
        busy = false;
      }
    };
    tick();
    confirmationTimer = setInterval(tick, 1500);
  }

  function reasonDialog(title, hint, buttonText, onDone, required) {
    const field = el("textarea", { maxlength: "255", "aria-label": "Raison" });
    const go = el("button", { class: "primary", text: buttonText });
    const error = el("p", { class: "notice red", hidden: true, text: "Écrivez la raison." });
    go.addEventListener("click", () => {
      const reason = field.value.trim();
      if (required && !reason) {
        error.hidden = false;
        return;
      }
      closeDialog();
      onDone(reason);
    });
    dialog(
      el("h2", { text: title }),
      el("p", { class: "muted", text: hint }),
      field,
      error,
      el("div", { class: "buttons" }, el("button", { text: "Annuler", onclick: closeDialog }), go)
    );
  }

  // --- Retraits ----------------------------------------------------------------------

  const PAYOUT_TABS = [
    ["awaiting_approval", "À valider"],
    ["processing", "En cours"],
    ["succeeded", "Envoyés"],
    ["failed", "Échoués"],
    ["rejected", "Refusés"],
  ];

  async function renderPayouts(main) {
    const tab = state.payoutTab;
    const tabs = el(
      "div",
      { class: "tabs", role: "tablist" },
      PAYOUT_TABS.map(([status, label]) =>
        el("button", {
          class: status === tab ? "active" : "",
          role: "tab",
          "aria-selected": status === tab ? "true" : "false",
          text: label,
          onclick: () => {
            state.payoutTab = status;
            renderShell();
          },
        })
      )
    );
    main.replaceChildren(head("Retraits", "Vérifiez le numéro et le montant avant de valider."), tabs);
    loading(main);
    let data;
    try {
      data = await api("GET", "/payouts?status=" + encodeURIComponent(tab));
    } catch (error) {
      return failure(main, error);
    }
    main.lastChild.remove();
    if (!data.payouts.length) {
      main.append(el("div", { class: "card empty", text: "Aucun retrait ici." }));
      return;
    }
    const rows = data.payouts.map((payout) => {
      const who = payout.requested_by_name || "Compte " + payout.id;
      const actions = el("td", { class: "actions" });
      if (payout.status === "awaiting_approval") {
        if (payout.own) {
          actions.append(el("span", { class: "small muted", text: "Votre retrait : un autre admin le valide." }));
        } else {
          const summaryText =
            who + " reçoit " + money(payout.net, payout.currency) + " sur " + payout.operator + " " + payout.phone + ".";
          actions.append(
            el("button", {
              class: "danger",
              text: "Refuser",
              onclick: () =>
                reasonDialog(
                  "Refuser le retrait",
                  "La raison est envoyée à " + who + ". L'argent revient sur son solde.",
                  "Continuer",
                  (reason) => askPhone("Refuser le retrait de " + who + ".", "payout_reject", payout.id, { reason }),
                  true
                ),
            }),
            el("button", {
              class: "primary",
              text: "Valider",
              onclick: () => askPhone(summaryText, "payout_approve", payout.id, {}),
            })
          );
        }
      }
      return el(
        "tr",
        {},
        el("td", {}, el("strong", { text: who }), el("div", { class: "small muted", text: when(payout.created_at) })),
        el("td", { class: "mono" }, el("strong", { text: money(payout.net, payout.currency) }), el("div", { class: "small muted", text: "Frais " + money(payout.fee, payout.currency) })),
        el("td", {}, payout.operator, el("div", { class: "small muted mono", text: payout.phone })),
        el(
          "td",
          {},
          payout.needs_review_reason ? el("span", { class: "pill amber", text: "À vérifier" }) : null,
          payout.failure_reason ? el("div", { class: "small muted", text: payout.failure_reason }) : null
        ),
        actions
      );
    });
    main.append(
      el(
        "div",
        { class: "card" },
        el(
          "table",
          {},
          el("thead", {}, el("tr", {}, ["Demandé par", "Net à envoyer", "Vers", "Remarque", ""].map((text) => el("th", { text })))),
          el("tbody", {}, rows)
        )
      )
    );
  }

  // --- Litiges -------------------------------------------------------------------------

  const DECISIONS = { refund: "Rembourser le client", release: "Payer le prestataire", split: "Partager" };

  async function renderDisputes(main) {
    main.replaceChildren(head("Litiges", "Lisez la raison et les deux versions avant de trancher."));
    loading(main);
    let data;
    try {
      data = await api("GET", "/disputes");
    } catch (error) {
      return failure(main, error);
    }
    main.lastChild.remove();
    if (!data.disputes.length) {
      main.append(el("div", { class: "card empty", text: "Aucun litige ouvert." }));
      return;
    }
    const list = el("div", { class: "stack" });
    for (const mission of data.disputes) list.append(disputeCard(mission));
    main.append(list);
  }

  function disputeCard(mission) {
    const client = mission.client_name || "Client";
    const provider = mission.provider_name || "Prestataire";
    const decisions = mission.decisions || [];
    const last = decisions[decisions.length - 1];
    const card = el(
      "div",
      { class: "card" },
      el(
        "div",
        { class: "spread" },
        el("h3", { text: "Mission " + mission.mission_id + " · " + (mission.service || "") }),
        el("span", { class: "pill red", text: "Litige" })
      ),
      el(
        "div",
        { class: "facts" },
        fact("Client", client),
        fact("Prestataire", provider),
        fact("Commune", mission.commune || "-"),
        fact("Payé par le client", money(mission.total_client, mission.currency)),
        fact("Part du prestataire", money(mission.net_provider, mission.currency)),
        fact("Date limite", when(mission.dispute_deadline))
      ),
      el("p", {}, el("strong", { text: "Raison : " }), mission.dispute_reason || "Non précisée.")
    );
    if (last) {
      card.append(
        el(
          "p",
          { class: "notice" },
          "Décision " + last.round + " : " + (DECISIONS[last.decision] || last.decision) +
            (last.state === "contested" ? ", contestée. Elle doit être revue par un autre admin." : ".") +
            (last.decided_by_me ? " Vous l'avez prise." : "")
        )
      );
    }
    const blocked = last && (last.state !== "contested" || last.decided_by_me);
    if (blocked) {
      card.append(el("p", { class: "small muted", text: last.decided_by_me ? "La révision revient à un autre admin." : "En attente de l'exécution ou d'une contestation." }));
      return card;
    }
    const percent = el("input", { type: "number", min: "0", max: "100", step: "1", value: "50", "aria-label": "Part du prestataire en pourcentage" });
    const summary = (decision, share) => {
      if (decision === "refund") return client + " est remboursé de " + money(mission.total_client, mission.currency) + ".";
      if (decision === "release") return provider + " reçoit " + money(mission.net_provider, mission.currency) + ".";
      return "Partage : " + share + " % pour " + provider + ", le reste remboursé à " + client + ".";
    };
    card.append(
      el(
        "div",
        { class: "choice" },
        el("button", { text: DECISIONS.refund, onclick: () => askPhone(summary("refund"), "dispute_decide", mission.mission_id, { decision: "refund" }) }),
        el("button", { text: DECISIONS.release, onclick: () => askPhone(summary("release"), "dispute_decide", mission.mission_id, { decision: "release" }) }),
        el(
          "div",
          { class: "split" },
          percent,
          el("span", { class: "muted", text: "% au prestataire" }),
          el("button", {
            class: "primary",
            text: DECISIONS.split,
            onclick: () => {
              const share = Number(percent.value);
              if (!Number.isInteger(share) || share < 0 || share > 100) {
                toast(message("invalid_percentage"), "red");
                return;
              }
              askPhone(summary("split", share), "dispute_decide", mission.mission_id, { decision: "split", provider_percentage: share });
            },
          })
        )
      )
    );
    return card;
  }

  function fact(label, value) {
    return el("div", { class: "fact" }, el("div", { class: "label", text: label }), el("div", { class: "value", text: value }));
  }

  // --- Montants différents ---------------------------------------------------------------

  async function renderMismatches(main) {
    main.replaceChildren(head("Montants différents", "Le client a payé un autre montant que celui demandé."));
    loading(main);
    let data;
    try {
      data = await api("GET", "/mismatches");
    } catch (error) {
      return failure(main, error);
    }
    main.lastChild.remove();
    if (!data.intents.length) {
      main.append(el("div", { class: "card empty", text: "Aucun paiement à régler." }));
      return;
    }
    const list = el("div", { class: "stack" });
    for (const intent of data.intents) {
      const client = intent.client_name || "Client";
      const received = money(intent.received_amount, intent.received_currency || intent.currency);
      list.append(
        el(
          "div",
          { class: "card" },
          el("div", { class: "spread" }, el("h3", { text: "Paiement " + intent.reference }), el("span", { class: "pill amber", text: "Montant différent" })),
          el(
            "div",
            { class: "facts" },
            fact("Client", client),
            fact("Mission", intent.mission_id ? String(intent.mission_id) : "-"),
            fact("Demandé", money(intent.amount, intent.currency)),
            fact("Reçu", received),
            fact("Depuis", intent.operator + " " + intent.phone)
          ),
          el(
            "div",
            { class: "choice" },
            el("button", {
              text: "Mettre sur le portefeuille du client",
              onclick: () => askPhone(received + " vont sur le portefeuille de " + client + ".", "mismatch_resolve", intent.id, { decision: "credit_wallet" }),
            }),
            intent.mission_id
              ? el("button", {
                  class: "primary",
                  text: "Payer la mission",
                  onclick: () => askPhone("La mission " + intent.mission_id + " est payée avec " + received + ".", "mismatch_resolve", intent.id, { decision: "pay_mission" }),
                })
              : null
          )
        )
      );
    }
    main.append(list);
  }

  // --- Diagnostics bloqués -----------------------------------------------------------------
  // Décision de Ben du 24/12/2026 : « Ce n'est pas lui » pendant un diagnostic
  // payant bloque l'argent ; l'équipe rembourse le client ou paie le prestataire.

  async function renderHeldDiagnostics(main) {
    main.replaceChildren(
      head("Diagnostics bloqués", "Le client a dit « Ce n'est pas lui ». Remboursez le client ou payez le prestataire.")
    );
    loading(main);
    let data;
    try {
      data = await api("GET", "/held-diagnostics");
    } catch (error) {
      return failure(main, error);
    }
    main.lastChild.remove();
    if (!data.diagnostics.length) {
      main.append(el("div", { class: "card empty", text: "Aucun diagnostic bloqué." }));
      return;
    }
    const list = el("div", { class: "stack" });
    for (const item of data.diagnostics) {
      const client = item.client_name || "Client";
      const provider = item.provider_name || "Prestataire";
      const amount = money(item.amount, item.currency);
      list.append(
        el(
          "div",
          { class: "card" },
          el("div", { class: "spread" }, el("h3", { text: "Mission " + item.mission_id }), el("span", { class: "pill amber", text: "Argent bloqué" })),
          el(
            "div",
            { class: "facts" },
            fact("Service", item.service || "-"),
            fact("Commune", item.commune || "-"),
            fact("Client", client),
            fact("Prestataire", provider),
            fact("Payé", amount),
            fact("Signalé le", when(item.reported_at))
          ),
          el(
            "div",
            { class: "choice" },
            el("button", {
              text: "Rembourser le client",
              onclick: () =>
                askPhone(amount + " retournent sur le portefeuille de " + client + ".", "diagnostic_held_decide", item.mission_id, { decision: "refund" }),
            }),
            el("button", {
              class: "primary",
              text: "Payer le prestataire",
              onclick: () =>
                askPhone(amount + " vont sur le portefeuille de " + provider + ".", "diagnostic_held_decide", item.mission_id, { decision: "release" }),
            })
          )
        )
      );
    }
    main.append(list);
  }

  // --- Taux du dollar ----------------------------------------------------------------------
  // Décision de Ben du 23/12/2026 : prix en francs d'un diagnostic = prix en
  // dollars du prestataire x ce taux, arrondi à la centaine de francs au-dessus.

  async function renderRate(main) {
    main.replaceChildren(
      head("Taux du dollar", "Sert au prix en francs des diagnostics payants. Un prix déjà proposé ne change pas.")
    );
    loading(main);
    let data;
    try {
      data = await api("GET", "/rate");
    } catch (error) {
      return failure(main, error);
    }
    main.lastChild.remove();
    const current = data.rate.current;
    const field = el("input", { type: "text", inputmode: "decimal", "aria-label": "Francs pour 1 dollar", placeholder: "2850" });
    const error = el("p", { class: "notice red", hidden: true });
    const go = el("button", { class: "primary", text: "Changer le taux" });
    go.addEventListener("click", () => {
      const raw = field.value.trim().replace(/\s/g, "").replace(",", ".");
      if (!/^\d+(\.\d{1,2})?$/.test(raw)) {
        error.textContent = message("rate_invalid");
        error.hidden = false;
        return;
      }
      const value = Number(raw);
      if (value < Number(data.rate.min) || value > Number(data.rate.max)) {
        error.textContent = message("rate_out_of_bounds");
        error.hidden = false;
        return;
      }
      error.hidden = true;
      const rate = value.toFixed(2);
      reasonDialog("1 $ = " + money(rate, "FC"), "Dites d'où vient ce taux, pour l'équipe.", "Continuer", (reason) =>
        askPhone("Nouveau taux : 1 $ = " + money(rate, "FC") + ".", "rate_set", "CDF", { rate, reason }), true);
    });
    main.append(
      el(
        "div",
        { class: "card" },
        current
          ? el(
              "div",
              { class: "facts" },
              fact("Taux en vigueur", "1 $ = " + money(current.rate, "FC")),
              fact("Réglé le", when(current.set_at)),
              fact("Raison", current.reason)
            )
          : el("p", { class: "notice red", text: "Aucun taux réglé : aucun diagnostic payant ne peut être proposé sur une demande en francs." }),
        el("p", { class: "small muted", text: "Francs pour 1 dollar, entre " + money(data.rate.min, "FC") + " et " + money(data.rate.max, "FC") + "." }),
        field,
        error,
        go
      )
    );
  }

  // --- Équipe, sans argent ------------------------------------------------------------
  // Ces décisions ne font bouger aucun argent : pas de confirmation au téléphone.
  // La personne concernée est prévenue sur son canal, comme depuis le bot.

  function confirmDialog(title, text, buttonText, danger, onOk) {
    const go = el("button", { class: danger ? "danger" : "primary", text: buttonText });
    go.addEventListener("click", () => {
      closeDialog();
      onOk();
    });
    dialog(
      el("h2", { text: title }),
      el("p", { class: "muted", text }),
      el("div", { class: "buttons" }, el("button", { text: "Annuler", onclick: closeDialog }), go)
    );
  }

  async function decide(path, body, doneText) {
    try {
      await api("POST", path, body);
      toast(doneText);
      reload();
    } catch (error) {
      if (error.status !== 401) toast(message(error.code), "red");
    }
  }

  function tabs(items, current, onPick) {
    return el(
      "div",
      { class: "tabs", role: "tablist" },
      items.map(([value, label]) =>
        el("button", {
          class: value === current ? "active" : "",
          role: "tab",
          "aria-selected": value === current ? "true" : "false",
          text: label,
          onclick: () => onPick(value),
        })
      )
    );
  }

  function fileView(ref, label) {
    if (!ref) return el("div", { class: "doc" }, el("div", { class: "small muted", text: label + " : pas envoyée." }));
    if (ref.telegram) {
      return el("div", { class: "doc" }, el("div", { class: "small muted", text: label + " : reçue par Telegram, visible dans le bot." }));
    }
    const src = API + "/files/" + encodeURIComponent(ref.id);
    return el(
      "a",
      { class: "doc", href: src, target: "_blank", rel: "noopener" },
      el("img", { src, alt: label, loading: "lazy" }),
      el("div", { class: "small muted", text: label })
    );
  }

  // --- Identités ------------------------------------------------------------------------
  // Réservé aux vérificateurs désignés. Chaque ouverture d'une pièce ou de la
  // vidéo est inscrite au journal du dossier : les fichiers ne se chargent
  // qu'à l'ouverture du dossier, jamais dans la liste.

  const IDENTITY_TABS = [
    ["submitted", "À vérifier"],
    ["approved", "Acceptées"],
    ["rejected", "Refusées"],
    ["revoked", "Retirées"],
    ["superseded", "Remplacées"],
    ["all", "Toutes"],
    ["photos", "Photos de profil"],
  ];
  const IDENTITY_STATUS = {
    submitted: ["À vérifier", "amber"],
    approved: ["Acceptée", "green"],
    rejected: ["Refusée", "red"],
    revoked: ["Retirée", "red"],
    superseded: ["Remplacée", ""],
  };
  const DOCUMENT_TYPES = { voter_card: "Carte d'électeur", driving_licence: "Permis de conduire", passport: "Passeport" };
  const IDENTITY_CHECKS = [
    ["name_matches", "Le nom de la pièce est celui du profil"],
    ["face_matches", "Le visage de la vidéo est celui de la pièce"],
    ["document_valid", "La pièce est lisible, authentique et pas expirée"],
    ["head_turns_done", "La tête tourne dans l'ordre demandé"],
  ];
  const IDENTITY_REASONS = [
    ["unreadable", "Pièce illisible ou floue"],
    ["document_expired", "Pièce expirée"],
    ["face_mismatch", "Le visage ne correspond pas"],
    ["video_incomplete", "Vidéo incomplète ou mouvements absents"],
    ["name_mismatch", "Le nom ne correspond pas au profil"],
    ["other", "Autre raison"],
  ];
  const TURNS = { left: "gauche", right: "droite" };
  const IDENTITY_EVENTS = {
    submitted: "Dossier envoyé",
    superseded: "Remplacé par un nouveau dossier",
    approved: "Identité acceptée",
    rejected: "Dossier refusé",
    revoked: "Identité retirée",
    hold_set: "Blocage légal posé",
    hold_cleared: "Blocage légal levé",
    purged: "Fichier effacé",
  };
  const PLATFORMS = { android: "Android", ios: "iPhone" };
  const USAGE_LABELS = { recto: "Recto", verso: "Verso", video: "Vidéo" };

  async function renderIdentities(main) {
    if (state.identityOpen) return renderIdentity(main, state.identityOpen);
    state.identityTab = state.identityTab || "submitted";
    main.replaceChildren(
      head("Identités", "Pièce et vidéo du visage. Une décision humaine, jamais automatique."),
      tabs(IDENTITY_TABS, state.identityTab, (value) => {
        state.identityTab = value;
        renderShell();
      })
    );
    if (state.identityTab === "photos") return renderPhotoQueue(main);
    loading(main);
    let data;
    try {
      data = await api("GET", "/identity-submissions?status=" + encodeURIComponent(state.identityTab));
    } catch (error) {
      return failure(main, error);
    }
    main.lastChild.remove();
    if (!data.submissions.length) {
      main.append(el("div", { class: "card empty", text: "Aucun dossier ici." }));
      return;
    }
    const list = el("div", { class: "stack" });
    for (const item of data.submissions) {
      const [label, tone] = IDENTITY_STATUS[item.status] || [item.status, ""];
      list.append(
        el(
          "div",
          { class: "card" },
          el(
            "div",
            { class: "spread" },
            el("h3", { text: item.reference + " · " + (item.person_name || "Sans nom") }),
            el("span", { class: "pill " + tone, text: label })
          ),
          el(
            "div",
            { class: "facts" },
            fact("Pièce", DOCUMENT_TYPES[item.document_type] || item.document_type),
            fact("Envoyé", when(item.submitted_at)),
            fact("Prestataire", item.is_provider ? "Oui" : "Non"),
            item.legal_hold ? fact("Blocage légal", item.legal_hold.reason) : null
          ),
          el(
            "div",
            { class: "choice" },
            el("button", {
              class: item.status === "submitted" ? "primary" : "",
              text: "Ouvrir le dossier",
              onclick: () => {
                state.identityOpen = item.id;
                renderShell();
              },
            }),
            el("span", { class: "small muted", text: "L'ouverture est inscrite au journal." })
          )
        )
      );
    }
    main.append(list);
  }

  // --- Photos de profil (comparées à la pièce) ------------------------------
  const PHOTO_REASONS = [
    ["face_mismatch", "Ce n'est pas la personne de la pièce"],
    ["not_a_face", "Le visage ne se voit pas"],
    ["unclear", "Photo floue, sombre ou trop petite"],
    ["other", "Autre raison"],
  ];

  async function renderPhotoQueue(main) {
    loading(main);
    let data;
    try {
      data = await api("GET", "/profile-photos");
    } catch (error) {
      return failure(main, error);
    }
    main.lastChild.remove();
    if (!data.photos.length) {
      main.append(el("div", { class: "card empty", text: "Aucune photo de profil à comparer." }));
      return;
    }
    main.append(el("div", { class: "stack" }, data.photos.map((photo) => photoCard(photo))));
  }

  // Une photo de prestataire, à comparer à la pièce du dossier accepté.
  function photoCard(photo) {
    const src = API + "/profile-photos/" + photo.id + "/file";
    const card = el(
      "div",
      { class: "card" },
      el("div", { class: "spread" }, el("h3", { text: photo.reference + " · " + (photo.person_name || "Sans nom") }),
        el("span", { class: "pill amber", text: "À comparer" })),
      el("div", { class: "facts" },
        fact("Envoyée", when(photo.sent_at)),
        fact("Dossier d'identité", photo.identity_reference || "Aucun")),
      el("div", { class: "docs" },
        el("a", { class: "doc wide", href: src, target: "_blank", rel: "noopener" }, el("img", { src, alt: "Photo de profil" }), el("div", { class: "small muted", text: "Photo de profil" })))
    );
    card.append(photoActions(photo));
    return card;
  }

  function photoActions(photo) {
    const path = "/profile-photos/" + photo.id + "/decision";
    const open = photo.identity_submission_id
      ? el("button", {
          text: "Ouvrir le dossier " + photo.identity_reference,
          onclick: () => {
            state.identityOpen = photo.identity_submission_id;
            renderShell();
          },
        })
      : null;
    if (!photo.identity_verified) {
      return el("div", { class: "choice" }, open, el("span", { class: "small muted", text: "Acceptez d'abord l'identité : la photo se compare à sa pièce." }));
    }
    return el(
      "div",
      { class: "choice" },
      el("button", {
        class: "primary",
        text: "C'est la personne de la pièce",
        onclick: () => photoDecide(path, { action: "approve" }, "Photo acceptée. Les clients la verront à l'arrivée."),
      }),
      el("button", {
        class: "danger",
        text: "Refuser la photo",
        onclick: () => photoReasonDialog(photo, (reason_code) => photoDecide(path, { action: "reject", reason_code }, "Photo refusée. La personne est prévenue.")),
      }),
      open
    );
  }

  async function photoDecide(path, body, doneText) {
    try {
      await api("POST", path, body);
      toast(doneText);
      await refreshSummary();
      renderShell();
    } catch (error) {
      if (error.status !== 401) toast(message(error.code), "red");
      if (error.code === "photo_not_pending") renderShell();
    }
  }

  function photoReasonDialog(photo, onDone) {
    const select = el(
      "select",
      { "aria-label": "Raison" },
      el("option", { value: "", text: "Choisir une raison…" }),
      PHOTO_REASONS.map(([code, text]) => el("option", { value: code, text }))
    );
    const go = el("button", { class: "danger", text: "Refuser" });
    const error = el("p", { class: "notice red", hidden: true, text: "Choisissez une raison." });
    go.addEventListener("click", () => {
      if (!select.value) {
        error.hidden = false;
        return;
      }
      closeDialog();
      onDone(select.value);
    });
    dialog(
      el("h2", { text: "Refuser la photo " + photo.reference + " ?" }),
      el("p", { class: "muted", text: "La personne voit la raison dans l'app et peut en choisir une autre." }),
      select,
      error,
      el("div", { class: "buttons" }, el("button", { text: "Annuler", onclick: closeDialog }), go)
    );
  }

  // Dans un dossier : la photo de profil de la personne, pour la comparer.
  function identityPhoto(item) {
    const photo = item.photo;
    const id = photo.pending_id || photo.photo_id;
    if (!id) return el("p", { class: "small muted", text: "Pas encore de photo de profil." });
    const src = API + "/profile-photos/" + id + "/file";
    const label = photo.pending_id ? "Photo de profil à comparer (" + photo.pending_reference + ")" : "Photo de profil acceptée";
    const box = el("div", {},
      el("div", { class: "docs" }, el("a", { class: "doc wide", href: src, target: "_blank", rel: "noopener" }, el("img", { src, alt: label }), el("div", { class: "small muted", text: label }))));
    if (photo.pending_id) {
      box.append(photoActions({
        id: photo.pending_id, reference: photo.pending_reference, identity_verified: item.status === "approved",
        identity_submission_id: null,
      }));
    }
    return box;
  }

  function identityFile(item, usage) {
    const ref = item.files[usage];
    const label = USAGE_LABELS[usage];
    if (!ref) return null;
    if (ref.deleted) return el("div", { class: "doc" }, el("div", { class: "small muted", text: label + " : effacé(e) à la fin de sa conservation." }));
    const src = API + "/identity-submissions/" + item.id + "/files/" + usage;
    if (usage === "video") {
      return el(
        "div",
        { class: "doc wide" },
        el("video", { src, controls: true, muted: true, playsinline: true, preload: "metadata", "aria-label": label }),
        el("div", { class: "small muted", text: label + " · " + item.video_seconds + " s · tête vers la " + item.head_turns.map((turn) => TURNS[turn] || turn).join(" puis vers la ") })
      );
    }
    return el(
      "a",
      { class: "doc wide", href: src, target: "_blank", rel: "noopener" },
      el("img", { src, alt: label }),
      el("div", { class: "small muted", text: label })
    );
  }

  async function renderIdentity(main, id) {
    const back = el("button", {
      text: "Retour à la liste",
      onclick: () => {
        state.identityOpen = null;
        renderShell();
      },
    });
    main.replaceChildren(head("Dossier d'identité", "Chaque ouverture d'une pièce ou de la vidéo est journalisée.", back));
    loading(main);
    let item;
    try {
      item = (await api("GET", "/identity-submissions/" + encodeURIComponent(id))).submission;
    } catch (error) {
      if (error.code === "identity_submission_not_found") state.identityOpen = null;
      return failure(main, error);
    }
    main.lastChild.remove();
    const [label, tone] = IDENTITY_STATUS[item.status] || [item.status, ""];
    const path = "/identity-submissions/" + item.id;
    const card = el(
      "div",
      { class: "card" },
      el("div", { class: "spread" }, el("h3", { text: item.reference + " · " + (item.person_name || "Sans nom") }), el("span", { class: "pill " + tone, text: label })),
      el(
        "div",
        { class: "facts" },
        fact("Pièce", DOCUMENT_TYPES[item.document_type] || item.document_type),
        fact("Envoyé", when(item.submitted_at)),
        fact("Téléphone", (PLATFORMS[item.platform] || item.platform) + " vérifié · app " + item.app_version),
        fact("Prestataire", item.is_provider ? "Oui" : "Non"),
        item.decided_at ? fact("Décidé", when(item.decided_at) + (item.decided_by ? " par " + item.decided_by : "")) : null
      ),
      item.reason_code
        ? el("p", { class: "notice", text: (IDENTITY_REASONS.find(([code]) => code === item.reason_code) || [null, item.reason_code])[1] + (item.reason_text ? " : " + item.reason_text : "") })
        : null,
      item.legal_hold
        ? el("p", { class: "notice red", text: "Blocage légal depuis le " + when(item.legal_hold.at) + " (" + (item.legal_hold.by || "équipe") + ") : " + item.legal_hold.reason + ". Rien n'est effacé tant qu'il dure." })
        : null,
      el("div", { class: "docs" }, ["recto", "verso", "video"].map((usage) => identityFile(item, usage))),
      item.is_provider ? el("h3", { class: "section", text: "Photo de profil, montrée aux clients à l'arrivée" }) : null,
      item.is_provider ? identityPhoto(item) : null
    );

    if (item.status === "submitted") {
      const boxes = IDENTITY_CHECKS.map(([name, text]) => {
        const box = el("input", { type: "checkbox", id: "idchk-" + item.id + "-" + name });
        return { name, box, row: el("label", { class: "check", for: box.id }, box, el("span", { text })) };
      });
      const approve = el("button", { class: "primary", text: "Accepter l'identité", disabled: true });
      const hint = el("span", { class: "small muted", text: "Cochez les 4 contrôles pour accepter." });
      const sync = () => {
        const all = boxes.every((entry) => entry.box.checked);
        approve.disabled = !all;
        hint.hidden = all;
      };
      for (const entry of boxes) entry.box.addEventListener("change", sync);
      approve.addEventListener("click", () => {
        const checks = {};
        for (const entry of boxes) checks[entry.name] = entry.box.checked;
        identityDecide(path + "/decision", { action: "approve", checks }, (item.person_name || "La personne") + " est vérifiée.");
      });
      card.append(
        el("h3", { class: "section", text: "À contrôler avant d'accepter" }),
        el("div", { class: "stack small-gap" }, boxes.map((entry) => entry.row)),
        el(
          "div",
          { class: "choice" },
          approve,
          el("button", {
            class: "danger",
            text: "Refuser",
            onclick: () =>
              identityReasonDialog("Refuser le dossier " + item.reference + " ?", "La personne voit la raison et le message dans l'app, et peut envoyer un nouveau dossier.", "Refuser", (reason) =>
                identityDecide(path + "/decision", { action: "reject", ...reason }, "Dossier refusé. La personne est prévenue.")),
          }),
          hint
        )
      );
    } else if (item.status === "approved") {
      card.append(
        el(
          "div",
          { class: "choice" },
          el("button", {
            class: "danger",
            text: "Retirer l'identité",
            onclick: () =>
              identityReasonDialog("Retirer l'identité de " + (item.person_name || "cette personne") + " ?", "Elle n'est plus vérifiée et, si elle est prestataire, son profil est suspendu. Elle est prévenue.", "Retirer", (reason) =>
                identityDecide(path + "/decision", { action: "revoke", ...reason }, "Identité retirée.")),
          })
        )
      );
    }

    const holdButton = item.legal_hold
      ? el("button", {
          text: "Lever le blocage légal",
          onclick: () =>
            reasonDialog("Lever le blocage légal ?", "Les durées d'effacement reprennent. Écrivez pourquoi (inscrit au journal).", "Lever", (reason) =>
              identityDecide(path + "/legal-hold", { hold: false, reason }, "Blocage légal levé."), true),
        })
      : el("button", {
          text: "Poser un blocage légal",
          onclick: () =>
            reasonDialog("Poser un blocage légal ?", "Seulement sur demande écrite d'une autorité ou pour une fraude en cours. Rien n'est effacé tant qu'il dure. Écrivez la référence.", "Poser", (reason) =>
              identityDecide(path + "/legal-hold", { hold: true, reason }, "Blocage légal posé."), true),
        });
    card.append(el("h3", { class: "section", text: "Conservation" }), el("div", { class: "choice" }, holdButton));

    const journal = el(
      "div",
      { class: "card" },
      el("h3", { text: "Journal du dossier" }),
      el(
        "ul",
        { class: "plain small" },
        item.events.map((event) =>
          el("li", { text: when(event.at) + " · " + (IDENTITY_EVENTS[event.action] || event.action) + (event.by ? " · " + event.by : "") + (event.detail ? " · " + event.detail : "") })
        )
      ),
      el("h3", { class: "section", text: "Ouvertures des fichiers" }),
      item.reads.length
        ? el("ul", { class: "plain small" }, item.reads.map((read) => el("li", { text: when(read.at) + " · " + (USAGE_LABELS[read.usage] || "Fichier") + " · " + (read.by || "-") })))
        : el("p", { class: "small muted", text: "Aucune ouverture avant celle-ci." })
    );
    main.append(el("div", { class: "stack" }, card, journal));
  }

  async function identityDecide(path, body, doneText) {
    try {
      await api("POST", path, body);
      toast(doneText);
      await refreshSummary();
      renderShell();
    } catch (error) {
      if (error.status !== 401) toast(message(error.code), "red");
      if (error.code === "identity_submission_not_pending") renderShell();
    }
  }

  function identityReasonDialog(title, hint, buttonText, onDone) {
    const select = el(
      "select",
      { "aria-label": "Raison" },
      el("option", { value: "", text: "Choisir une raison…" }),
      IDENTITY_REASONS.map(([code, text]) => el("option", { value: code, text }))
    );
    const field = el("textarea", { maxlength: "300", "aria-label": "Message à la personne", placeholder: "Message à la personne (facultatif)" });
    const go = el("button", { class: "danger", text: buttonText });
    const error = el("p", { class: "notice red", hidden: true, text: "Choisissez une raison." });
    go.addEventListener("click", () => {
      if (!select.value) {
        error.hidden = false;
        return;
      }
      closeDialog();
      onDone({ reason_code: select.value, reason_text: field.value.trim() || null });
    });
    dialog(
      el("h2", { text: title }),
      el("p", { class: "muted", text: hint }),
      select,
      field,
      error,
      el("div", { class: "buttons" }, el("button", { text: "Annuler", onclick: closeDialog }), go)
    );
  }

  // --- Entreprises ----------------------------------------------------------------------
  // Dossier d'une entreprise : RCCM, IDNAT, NIF et, si le représentant n'est
  // pas le gérant inscrit au RCCM, son pouvoir. Les documents ne se chargent
  // qu'à l'ouverture du dossier ; chaque ouverture est inscrite au journal.

  const ORGANIZATION_TABS = [
    ["submitted", "À vérifier"],
    ["approved", "Vérifiées"],
    ["correction_requested", "À corriger"],
    ["rejected", "Refusées"],
    ["all", "Tous"],
  ];
  const ORGANIZATION_STATUS = {
    submitted: ["À vérifier", "amber"],
    approved: ["Vérifiée", "green"],
    correction_requested: ["Correction demandée", "amber"],
    rejected: ["Refusée", "red"],
  };
  const LEGAL_FORMS = { sarl: "SARL", sarlu: "SARLU", sa: "SA", establishment: "Établissement", other: "Autre" };
  const ACTIVITIES = { provides: "Fournit des services", orders: "Commande des services", both: "Les deux" };
  const ORGANIZATION_DOCUMENTS = [
    ["rccm", "RCCM"],
    ["idnat", "IDNAT"],
    ["nif", "NIF"],
    ["mandate", "Pouvoir du représentant"],
  ];
  const ORGANIZATION_CHECKS = [
    ["documents_readable", "Les documents sont lisibles et authentiques"],
    ["name_matches", "Le nom et la forme sont ceux du RCCM"],
    ["numbers_match", "Les numéros RCCM, IDNAT et NIF sont ceux des documents"],
  ];
  const MANDATE_CHECK = ["mandate_valid", "Le pouvoir autorise cette personne à représenter l'entreprise"];
  const ORGANIZATION_REASONS = [
    ["unreadable_document", "Document illisible ou flou"],
    ["document_mismatch", "Le document ne correspond pas"],
    ["name_mismatch", "Le nom ne correspond pas au RCCM"],
    ["invalid_number", "Un numéro est faux"],
    ["missing_mandate", "Pouvoir manquant ou insuffisant"],
    ["suspected_fraud", "Fraude soupçonnée"],
    ["other", "Autre raison"],
  ];
  const ORGANIZATION_EVENTS = {
    created: "Entreprise créée",
    member_invited: "Personne invitée",
    document_uploaded: "Document envoyé",
    details_changed: "Informations corrigées",
    dossier_submitted: "Dossier envoyé",
    dossier_approved: "Entreprise vérifiée",
    dossier_correction_requested: "Correction demandée",
    dossier_rejected: "Dossier refusé",
  };

  async function renderOrganizations(main) {
    if (state.organizationOpen) return renderOrganization(main, state.organizationOpen);
    state.organizationTab = state.organizationTab || "submitted";
    main.replaceChildren(
      head("Entreprises", "RCCM, IDNAT, NIF et pouvoir. Une décision humaine, jamais automatique."),
      tabs(ORGANIZATION_TABS, state.organizationTab, (value) => {
        state.organizationTab = value;
        renderShell();
      })
    );
    loading(main);
    let data;
    try {
      data = await api("GET", "/organization-submissions?status=" + encodeURIComponent(state.organizationTab));
    } catch (error) {
      return failure(main, error);
    }
    main.lastChild.remove();
    if (!data.submissions.length) {
      main.append(el("div", { class: "card empty", text: "Aucun dossier ici." }));
      return;
    }
    const list = el("div", { class: "stack" });
    for (const item of data.submissions) {
      const [label, tone] = ORGANIZATION_STATUS[item.status] || [item.status, ""];
      list.append(
        el(
          "div",
          { class: "card" },
          el("div", { class: "spread" }, el("h3", { text: item.reference + " · " + item.organization.legal_name }), el("span", { class: "pill " + tone, text: label })),
          el(
            "div",
            { class: "facts" },
            fact("Forme", LEGAL_FORMS[item.organization.legal_form] || item.organization.legal_form),
            fact("Envoyé", when(item.submitted_at)),
            fact("Représentant", (item.submitted_by || "Sans nom") + (item.representative_is_manager ? " (gérant)" : " (avec pouvoir)"))
          ),
          el(
            "div",
            { class: "choice" },
            el("button", {
              class: item.status === "submitted" ? "primary" : "",
              text: "Ouvrir le dossier",
              onclick: () => {
                state.organizationOpen = item.id;
                renderShell();
              },
            }),
            el("span", { class: "small muted", text: "L'ouverture d'un document est inscrite au journal." })
          )
        )
      );
    }
    main.append(list);
  }

  function organizationDocument(item, kind, label) {
    const ref = item.documents[kind];
    if (!ref) return null;
    if (ref.deleted) return el("div", { class: "doc" }, el("div", { class: "small muted", text: label + " : effacé." }));
    const src = API + "/organization-submissions/" + item.id + "/files/" + kind;
    return el(
      "a",
      { class: "doc wide", href: src, target: "_blank", rel: "noopener" },
      el("img", { src, alt: label }),
      el("div", { class: "small muted", text: label })
    );
  }

  async function renderOrganization(main, id) {
    const back = el("button", {
      text: "Retour à la liste",
      onclick: () => {
        state.organizationOpen = null;
        renderShell();
      },
    });
    main.replaceChildren(head("Dossier d'entreprise", "Chaque ouverture d'un document est journalisée.", back));
    loading(main);
    let item;
    try {
      item = (await api("GET", "/organization-submissions/" + encodeURIComponent(id))).submission;
    } catch (error) {
      if (error.code === "organization_submission_not_found") state.organizationOpen = null;
      return failure(main, error);
    }
    main.lastChild.remove();
    const org = item.organization;
    const [label, tone] = ORGANIZATION_STATUS[item.status] || [item.status, ""];
    const path = "/organization-submissions/" + item.id + "/decision";
    const card = el(
      "div",
      { class: "card" },
      el("div", { class: "spread" }, el("h3", { text: item.reference + " · " + org.legal_name }), el("span", { class: "pill " + tone, text: label })),
      el(
        "div",
        { class: "facts" },
        fact("Forme", LEGAL_FORMS[org.legal_form] || org.legal_form),
        fact("Activité", ACTIVITIES[org.activity] || org.activity),
        fact("RCCM", org.rccm),
        fact("IDNAT", org.idnat),
        fact("NIF", org.nif),
        fact("Commune", org.commune),
        org.email ? fact("E-mail", org.email) : null,
        fact("Représentant", (item.submitted_by || "Sans nom") + (item.submitted_by_verified ? " · identité vérifiée" : " · identité NON vérifiée")),
        fact("Gérant inscrit au RCCM", item.representative_is_manager ? "Oui" : "Non, pouvoir joint"),
        fact("Envoyé", when(item.submitted_at)),
        item.decided_at ? fact("Décidé", when(item.decided_at) + (item.decided_by ? " par " + item.decided_by : "")) : null
      ),
      item.reason_code
        ? el("p", { class: "notice", text: (ORGANIZATION_REASONS.find(([code]) => code === item.reason_code) || [null, item.reason_code])[1] + (item.message ? " : " + item.message : "") })
        : null,
      el("div", { class: "docs" }, ORGANIZATION_DOCUMENTS.map(([kind, text]) => organizationDocument(item, kind, text)))
    );

    if (item.status === "submitted") {
      const checks = item.representative_is_manager ? ORGANIZATION_CHECKS : ORGANIZATION_CHECKS.concat([MANDATE_CHECK]);
      const boxes = checks.map(([name, text]) => {
        const box = el("input", { type: "checkbox", id: "orgchk-" + item.id + "-" + name });
        return { name, box, row: el("label", { class: "check", for: box.id }, box, el("span", { text })) };
      });
      const approve = el("button", { class: "primary", text: "Vérifier l'entreprise", disabled: true });
      const hint = el("span", { class: "small muted", text: "Cochez les " + checks.length + " contrôles pour vérifier. Le nom devient définitif." });
      const sync = () => {
        const all = boxes.every((entry) => entry.box.checked);
        approve.disabled = !all;
        hint.hidden = all;
      };
      for (const entry of boxes) entry.box.addEventListener("change", sync);
      approve.addEventListener("click", () => {
        const values = {};
        for (const entry of boxes) values[entry.name] = entry.box.checked;
        organizationDecide(path, { action: "approve", checks: values }, org.legal_name + " est vérifiée.");
      });
      card.append(
        el("h3", { class: "section", text: "À contrôler avant de vérifier" }),
        el("div", { class: "stack small-gap" }, boxes.map((entry) => entry.row)),
        el(
          "div",
          { class: "choice" },
          approve,
          el("button", {
            text: "Demander une correction",
            onclick: () =>
              organizationReasonDialog("Demander une correction du dossier " + item.reference + " ?", "Le représentant voit la raison et le message dans l'app, corrige et renvoie le dossier.", "Demander", "", (reason) =>
                organizationDecide(path, { action: "request_correction", ...reason }, "Correction demandée. Le représentant est prévenu.")),
          }),
          el("button", {
            class: "danger",
            text: "Refuser",
            onclick: () =>
              organizationReasonDialog("Refuser le dossier " + item.reference + " ?", "L'entreprise est refusée : son nom et ses numéros sont libérés. Le représentant voit la raison dans l'app.", "Refuser", "danger", (reason) =>
                organizationDecide(path, { action: "reject", ...reason }, "Dossier refusé. Le représentant est prévenu.")),
          }),
          hint
        )
      );
    }

    const journal = el(
      "div",
      { class: "card" },
      el("h3", { text: "Journal de l'entreprise" }),
      el("ul", { class: "plain small" }, item.events.map((event) => el("li", { text: when(event.at) + " · " + (ORGANIZATION_EVENTS[event.kind] || event.kind) + (event.by ? " · " + event.by : "") }))),
      el("h3", { class: "section", text: "Ouvertures des documents" }),
      item.reads.length
        ? el("ul", { class: "plain small" }, item.reads.map((read) => el("li", { text: when(read.at) + " · " + ((ORGANIZATION_DOCUMENTS.find(([kind]) => kind === read.kind) || [null, "Document"])[1]) + " · " + (read.by || "-") })))
        : el("p", { class: "small muted", text: "Aucune ouverture avant celle-ci." })
    );
    main.append(el("div", { class: "stack" }, card, journal));
  }

  async function organizationDecide(path, body, doneText) {
    try {
      await api("POST", path, body);
      toast(doneText);
      await refreshSummary();
      renderShell();
    } catch (error) {
      if (error.status !== 401) toast(message(error.code), "red");
      if (error.code === "organization_submission_not_pending") renderShell();
    }
  }

  function organizationReasonDialog(title, hint, buttonText, tone, onDone) {
    const select = el(
      "select",
      { "aria-label": "Raison" },
      el("option", { value: "", text: "Choisir une raison…" }),
      ORGANIZATION_REASONS.map(([code, text]) => el("option", { value: code, text }))
    );
    const field = el("textarea", { maxlength: "500", "aria-label": "Message au représentant", placeholder: "Message au représentant (facultatif)" });
    const go = el("button", { class: tone, text: buttonText });
    const error = el("p", { class: "notice red", hidden: true, text: "Choisissez une raison." });
    go.addEventListener("click", () => {
      if (!select.value) {
        error.hidden = false;
        return;
      }
      closeDialog();
      onDone({ reason_code: select.value, message: field.value.trim() || null });
    });
    dialog(
      el("h2", { text: title }),
      el("p", { class: "muted", text: hint }),
      select,
      field,
      error,
      el("div", { class: "buttons" }, el("button", { text: "Annuler", onclick: closeDialog }), go)
    );
  }

  const PROVIDER_TABS = [
    ["pending_verification", "À vérifier"],
    ["available", "Disponibles"],
    ["offline", "Hors ligne"],
    ["paused", "En pause"],
    ["rejected", "Refusés"],
    ["all", "Tous"],
  ];
  const PROVIDER_STATUS = {
    pending_verification: ["À vérifier", "amber"],
    available: ["Disponible", "green"],
    offline: ["Hors ligne", ""],
    paused: ["En pause", "amber"],
    rejected: ["Refusé", "red"],
  };
  // L'identité (pièce + vidéo) se contrôle dans la page « Identités ». Ici,
  // on contrôle le profil de métier ; le serveur exige l'identité acceptée.
  const CHECKS = [["profile_reviewed", "Les services, les communes et les réalisations sont cohérents"]];

  function identityLine(identity) {
    if (identity.verified) {
      return el("p", { class: "notice green", text: "Identité vérifiée" + (identity.decided_by ? " par " + identity.decided_by : "") + (identity.decided_at ? " le " + when(identity.decided_at) : "") + "." });
    }
    const pending = identity.status === "submitted";
    const text = pending
      ? "Identité en cours de vérification (dossier " + identity.reference + ")."
      : identity.status === "rejected"
        ? "Dossier d'identité refusé : la personne doit en envoyer un nouveau depuis l'app."
        : identity.status === "revoked"
          ? "Identité retirée : ce prestataire ne peut pas être activé."
          : "Identité pas encore envoyée : la personne doit la faire dans l'app NexisHub.";
    const open = pending && state.me && state.me.identity_reviewer
      ? el("button", {
          class: "link",
          text: "Ouvrir le dossier",
          onclick: () => {
            state.identityOpen = identity.submission_id;
            location.hash = "#identites";
          },
        })
      : null;
    return el("p", { class: "notice" }, text + " ", open);
  }

  function photoLine(photo) {
    if (photo.verified && !photo.pending_id) {
      return el("p", { class: "notice green", text: "Photo de profil acceptée" + (photo.decided_by ? " par " + photo.decided_by : "") + (photo.decided_at ? " le " + when(photo.decided_at) : "") + "." });
    }
    const text = photo.pending_id
      ? "Photo de profil à comparer à la pièce (" + photo.pending_reference + ")" + (photo.verified ? " ; les clients voient encore l'ancienne." : ".")
      : "Pas encore de photo de profil : la personne la choisit dans l'app NexisHub.";
    const open = photo.pending_id && state.me && state.me.identity_reviewer
      ? el("button", {
          class: "link",
          text: "Ouvrir les photos",
          onclick: () => {
            state.identityOpen = null;
            state.identityTab = "photos";
            location.hash = "#identites";
          },
        })
      : null;
    return el("p", { class: photo.verified ? "notice green" : "notice" }, text + " ", open);
  }

  async function renderProviders(main) {
    state.providerTab = state.providerTab || "pending_verification";
    main.replaceChildren(
      head("Prestataires à vérifier", "Vérifier n'envoie pas d'argent : pas de confirmation au téléphone."),
      tabs(PROVIDER_TABS, state.providerTab, (value) => {
        state.providerTab = value;
        renderShell();
      })
    );
    loading(main);
    let data;
    try {
      data = await api("GET", "/providers?status=" + encodeURIComponent(state.providerTab));
    } catch (error) {
      return failure(main, error);
    }
    main.lastChild.remove();
    if (!data.providers.length) {
      main.append(el("div", { class: "card empty", text: "Aucun prestataire ici." }));
      return;
    }
    const list = el("div", { class: "stack" });
    for (const provider of data.providers) list.append(providerCard(provider));
    main.append(list);
  }

  function providerCard(provider) {
    const [label, tone] = PROVIDER_STATUS[provider.status] || [provider.status, ""];
    const path = "/providers/" + provider.account_id + "/decision";
    const card = el(
      "div",
      { class: "card" },
      el(
        "div",
        { class: "spread" },
        el("h3", { text: provider.full_name }),
        el("div", { class: "row" },
          provider.suspended ? el("span", { class: "pill red", text: "Suspendu" }) : null,
          el("span", { class: "pill " + tone, text: label }))
      ),
      el(
        "div",
        { class: "facts" },
        fact("Téléphone", provider.phone || "-"),
        fact("Services", provider.services.join(", ") || "-"),
        fact("Communes", provider.communes.join(", ") || "-"),
        fact("Inscrit le", when(provider.created_at)),
        provider.verified ? fact("Missions", String(provider.total_missions)) : null
      ),
      provider.pending_services.length
        ? el("p", { class: "small muted", text: "Services en attente : " + provider.pending_services.join(", ") })
        : null,
      identityLine(provider.identity),
      photoLine(provider.photo)
    );
    if (provider.status === "pending_verification") {
      if (provider.files.portfolio.length) {
        card.append(
          el("div", {}, el("p", { class: "small muted", text: "Réalisations, montrées aux clients seulement après votre accord" }),
            el("div", { class: "docs" }, provider.files.portfolio.map((ref, index) => fileView(ref, "Réalisation " + (index + 1)))))
        );
      }
      const boxes = CHECKS.map(([name, text]) => {
        const box = el("input", { type: "checkbox", id: "chk-" + provider.account_id + "-" + name });
        return { name, box, row: el("label", { class: "check", for: box.id }, box, el("span", { text })) };
      });
      const verify = el("button", { class: "primary", text: "Vérifier et activer", disabled: true });
      const identityOk = provider.identity.verified && provider.photo.verified;
      const hint = el("span", {
        class: "small muted",
        text: identityOk ? "Cochez le contrôle pour activer." : "Activation possible une fois l'identité et la photo de profil vérifiées.",
      });
      const sync = () => {
        const all = identityOk && boxes.every((item) => item.box.checked);
        verify.disabled = !all;
        hint.hidden = all;
      };
      for (const item of boxes) item.box.addEventListener("change", sync);
      verify.addEventListener("click", () => {
        const checks = {};
        for (const item of boxes) checks[item.name] = item.box.checked;
        decide(path, { action: "verify", checks }, provider.full_name + " est vérifié et peut recevoir des missions.");
      });
      card.append(
        el("h3", { class: "section", text: "À contrôler avant d'activer" }),
        el("div", { class: "stack small-gap" }, boxes.map((item) => item.row)),
        el(
          "div",
          { class: "choice" },
          verify,
          el("button", {
            class: "danger",
            text: "Refuser",
            onclick: () =>
              confirmDialog("Refuser " + provider.full_name + " ?", "Il est prévenu et devra se réinscrire pour une nouvelle vérification.", "Refuser", true, () =>
                decide(path, { action: "reject" }, "Inscription refusée.")),
          }),
          hint
        )
      );
    } else if (provider.verified) {
      card.append(
        el(
          "div",
          { class: "choice" },
          provider.suspended
            ? el("button", { text: "Rétablir", onclick: () => decide(path, { action: "unsuspend" }, provider.full_name + " est rétabli.") })
            : el("button", {
                class: "danger",
                text: "Suspendre",
                onclick: () =>
                  confirmDialog("Suspendre " + provider.full_name + " ?", "Il ne reçoit plus de missions jusqu'à ce que vous le rétablissiez. Il est prévenu.", "Suspendre", true, () =>
                    decide(path, { action: "suspend" }, provider.full_name + " est suspendu.")),
              })
        )
      );
    }
    return card;
  }

  function reviewButtons(path, accepted, rejected, rejectTitle) {
    return el(
      "div",
      { class: "choice" },
      el("button", {
        class: "danger",
        text: "Refuser",
        onclick: () =>
          reasonDialog(rejectTitle, "La personne reçoit ce message avec la réponse. Il peut rester vide.", "Refuser", (note) =>
            decide(path, { accept: false, note }, rejected), false),
      }),
      el("button", { class: "primary", text: "Accepter", onclick: () => decide(path, { accept: true }, accepted) })
    );
  }

  async function renderAdditions(main) {
    main.replaceChildren(head("Ajouts de services", "Un prestataire vérifié propose un service de plus."));
    loading(main);
    let data;
    try {
      data = await api("GET", "/service-additions");
    } catch (error) {
      return failure(main, error);
    }
    main.lastChild.remove();
    if (!data.service_additions.length) {
      main.append(el("div", { class: "card empty", text: "Aucun ajout en attente." }));
      return;
    }
    const list = el("div", { class: "stack" });
    for (const item of data.service_additions) {
      list.append(
        el(
          "div",
          { class: "card" },
          el("div", { class: "spread" }, el("h3", { text: item.service + " pour " + (item.provider_name || "un prestataire") }), el("span", { class: "muted small", text: when(item.created_at) })),
          el("div", { class: "facts" }, fact("Services actuels", item.provider_services.join(", ") || "-")),
          item.description ? el("p", { text: item.description }) : null,
          item.previous_rejection_note ? el("p", { class: "notice", text: "Déjà refusé une fois : " + item.previous_rejection_note }) : null,
          item.photo_ids.length
            ? el("div", { class: "docs" }, item.photo_ids.map((id, index) => fileView({ id }, "Photo " + (index + 1))))
            : null,
          reviewButtons("/service-additions/" + item.id + "/decision", "Service ajouté au profil.", "Ajout refusé.", "Refuser l'ajout de " + item.service)
        )
      );
    }
    main.append(list);
  }

  async function renderRequests(main) {
    main.replaceChildren(head("Demandes", "Besoins de clients hors catalogue et services proposés par des prestataires."));
    loading(main);
    let needs;
    let proposals;
    try {
      [needs, proposals] = await Promise.all([api("GET", "/client-requests"), api("GET", "/service-requests")]);
    } catch (error) {
      return failure(main, error);
    }
    main.lastChild.remove();
    const needList = el("div", { class: "stack" });
    for (const item of needs.client_requests) {
      needList.append(
        el(
          "div",
          { class: "card" },
          el("div", { class: "spread" }, el("h3", { text: item.reference + " · " + (item.client_name || "Client") }), el("span", { class: "muted small", text: when(item.created_at) })),
          item.service || item.requested_specialty
            ? el("p", { class: "small muted", text: [item.service, item.requested_specialty].filter(Boolean).join(" · ") })
            : null,
          el("p", { text: item.description }),
          reviewButtons("/client-requests/" + item.id + "/decision", "Le client est prévenu : besoin accepté.", "Le client est prévenu.", "Refuser le besoin " + item.reference)
        )
      );
    }
    const proposalList = el("div", { class: "stack" });
    for (const item of proposals.service_requests) {
      proposalList.append(
        el(
          "div",
          { class: "card" },
          el("div", { class: "spread" }, el("h3", { text: item.service_name + " · " + (item.provider_name || "Prestataire") }), el("span", { class: "muted small", text: when(item.created_at) })),
          item.description ? el("p", { text: item.description }) : null,
          reviewButtons("/service-requests/" + item.id + "/decision", "Le prestataire est prévenu : service accepté.", "Le prestataire est prévenu.", "Refuser le service " + item.service_name)
        )
      );
    }
    main.append(
      el("h2", { class: "section", text: "Besoins des clients" }),
      needs.client_requests.length ? needList : el("div", { class: "card empty", text: "Aucun besoin en attente." }),
      el("h2", { class: "section", text: "Services proposés par des prestataires" }),
      proposals.service_requests.length ? proposalList : el("div", { class: "card empty", text: "Aucune proposition en attente." })
    );
  }

  const MISSION_TABS = [
    ["all", "Toutes"],
    ["pending", "En attente de devis"],
    ["quoted", "Devis reçus"],
    ["in_progress", "En cours"],
    ["awaiting_confirmation", "À confirmer"],
    ["completed", "Terminées"],
    ["disputed", "En litige"],
  ];
  const MISSION_STATUS = Object.fromEntries(MISSION_TABS.slice(1));

  async function renderMissions(main) {
    state.missionTab = state.missionTab || "all";
    main.replaceChildren(
      head("Missions", "Les 50 plus récentes."),
      tabs(MISSION_TABS, state.missionTab, (value) => {
        state.missionTab = value;
        renderShell();
      })
    );
    loading(main);
    let data;
    try {
      data = await api("GET", "/missions?status=" + encodeURIComponent(state.missionTab));
    } catch (error) {
      return failure(main, error);
    }
    main.lastChild.remove();
    if (!data.missions.length) {
      main.append(el("div", { class: "card empty", text: "Aucune mission ici." }));
      return;
    }
    const rows = data.missions.map((mission) =>
      el(
        "tr",
        {},
        el("td", { class: "mono" }, el("strong", { text: "NXH-" + String(mission.mission_id).padStart(4, "0") })),
        el("td", {}, mission.service_name || mission.service || "-", el("div", { class: "small muted", text: mission.commune || "" })),
        el("td", { text: mission.client_name || "-" }),
        el("td", { text: mission.provider_name || "-" }),
        el("td", {}, el("span", { class: "pill" + (mission.status === "disputed" ? " red" : ""), text: MISSION_STATUS[mission.status] || mission.status })),
        el("td", { class: "mono", text: mission.total_client ? money(mission.total_client, mission.currency) : "-" })
      )
    );
    main.append(
      el(
        "div",
        { class: "card" },
        el(
          "table",
          {},
          el("thead", {}, el("tr", {}, ["Mission", "Service", "Client", "Prestataire", "État", "Payé par le client"].map((text) => el("th", { text })))),
          el("tbody", {}, rows)
        )
      )
    );
  }

  async function renderClients(main) {
    main.replaceChildren(head("Clients", "Les 50 plus récents."));
    loading(main);
    let data;
    try {
      data = await api("GET", "/clients");
    } catch (error) {
      return failure(main, error);
    }
    main.lastChild.remove();
    if (!data.clients.length) {
      main.append(el("div", { class: "card empty", text: "Aucun client." }));
      return;
    }
    const rows = data.clients.map((item) =>
      el(
        "tr",
        {},
        el("td", {}, el("strong", { text: item.name || "-" }), el("div", { class: "small muted", text: when(item.created_at) })),
        el("td", { class: "mono", text: item.phone || "-" }),
        el("td", { text: item.commune || "-" }),
        el("td", { class: "mono", text: String(item.total_missions) }),
        el("td", { class: "mono", text: Object.entries(item.wallet).map(([currency, amount]) => money(amount, currency === "CDF" ? "FC" : currency)).join(" · ") })
      )
    );
    main.append(
      el(
        "div",
        { class: "card" },
        el(
          "table",
          {},
          el("thead", {}, el("tr", {}, ["Client", "Téléphone", "Commune", "Missions", "Portefeuille"].map((text) => el("th", { text })))),
          el("tbody", {}, rows)
        )
      )
    );
  }

  // --- Interrupteurs -------------------------------------------------------------------

  // Textes de chaque interrupteur (backend/app/interrupteurs.py).
  const SWITCH_TEXTS = {
    collections: {
      label: "Encaissements",
      hint: "Les paiements des clients par Mobile Money.",
      closed: "Encaissements coupés",
      cut: "Couper les encaissements",
      reopen: "Rouvrir les encaissements",
    },
    payouts: {
      label: "Versements",
      hint: "L'argent envoyé aux prestataires.",
      closed: "Versements coupés",
      cut: "Couper les versements",
      reopen: "Rouvrir les versements",
    },
    service: {
      label: "Service (maintenance)",
      hint:
        "Coupé, les bots et l'application répondent « en maintenance » à tous, sauf à l'équipe. " +
        "Les délais des clients (48 h, devis, litiges) sont prolongés de la durée de la maintenance.",
      closed: "NexisHub est en maintenance",
      cut: "Mettre NexisHub en maintenance",
      reopen: "Sortir NexisHub de la maintenance",
    },
  };

  function switchText(name) {
    return SWITCH_TEXTS[name] || { label: name, hint: "", closed: name + " coupé", cut: "Couper " + name, reopen: "Rouvrir " + name };
  }

  async function renderSwitches(main) {
    main.replaceChildren(head("Interrupteurs", "Couper arrête tout de suite. Rouvrir se confirme sur le téléphone."));
    loading(main);
    let data;
    try {
      data = await api("GET", "/switches");
    } catch (error) {
      return failure(main, error);
    }
    main.lastChild.remove();
    const grid = el("div", { class: "grid-2" });
    for (const item of data.switches) {
      const texts = switchText(item.name);
      const label = texts.label;
      const button = item.is_open
        ? el("button", {
            class: "danger",
            text: "Couper",
            onclick: () =>
              reasonDialog(texts.cut, "Dites pourquoi, pour l'équipe.", "Couper maintenant", async (reason) => {
                try {
                  await api("POST", "/switches/" + encodeURIComponent(item.name) + "/cut", { reason });
                  toast(texts.closed + ".");
                  reload();
                } catch (error) {
                  if (error.status !== 401) toast(message(error.code), "red");
                }
              }, true),
          })
        : el("button", {
            class: "primary",
            text: "Rouvrir",
            onclick: () =>
              reasonDialog(texts.reopen, "Dites pourquoi le problème est réglé.", "Continuer", (reason) =>
                askPhone(texts.reopen + ".", "switch_open", item.name, { reason }), true),
          });
      grid.append(
        el(
          "div",
          { class: "card" },
          el("div", { class: "spread" }, el("h3", { text: label }), el("span", { class: "pill " + (item.is_open ? "green" : "red"), text: item.is_open ? "Ouvert" : "Coupé" })),
          el("p", { class: "muted", text: texts.hint }),
          item.reason ? el("p", { class: "small" }, el("strong", { text: "Dernière raison : " }), item.reason) : null,
          item.changed_at ? el("p", { class: "small muted", text: "Changé le " + when(item.changed_at) }) : null,
          button
        )
      );
    }
    main.append(grid);
  }

  // --- Démarrage ----------------------------------------------------------------------

  document.addEventListener("keydown", (event) => {
    if (event.key === "Escape" && dialogNode && !confirmationTimer) closeDialog();
  });

  openShell();
})();
