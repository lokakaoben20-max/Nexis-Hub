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
    interrupteurs: { title: "Interrupteurs", render: renderSwitches },
  };
  const NAV = [
    { title: null, items: ["accueil"] },
    { title: "Argent", items: ["retraits", "litiges", "montants"] },
    { title: "Sécurité", items: ["interrupteurs"] },
  ];

  function currentPage() {
    const name = location.hash.replace(/^#/, "");
    return PAGES[name] ? name : "accueil";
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
      state.summary = await api("GET", "/summary");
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
        group.items.map((name) => {
          const info = PAGES[name];
          const count = info.badge && state.summary ? state.summary.waiting[info.badge] : 0;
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

  function updateBadges() {
    if (!state.summary) return;
    for (const link of document.querySelectorAll(".nav-item")) {
      const name = link.getAttribute("href").slice(1);
      const info = PAGES[name];
      if (!info || !info.badge) continue;
      const count = state.summary.waiting[info.badge];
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
    const waiting = state.summary ? state.summary.waiting : { payouts: 0, disputes: 0, mismatches: 0 };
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
            closed.map((item) => SWITCH_LABELS[item.name]).join(" et ") + " coupés. ",
            el("a", { href: "#interrupteurs", text: "Voir les interrupteurs" })
          )
        : null,
      el(
        "div",
        { class: "grid-3" },
        stat("retraits", "Retraits à valider", "Argent demandé par les prestataires"),
        stat("litiges", "Litiges ouverts", "Missions contestées à trancher"),
        stat("montants", "Montants différents", "Paiements reçus d'un autre montant")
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

  // --- Interrupteurs -------------------------------------------------------------------

  const SWITCH_LABELS = { collections: "Encaissements", payouts: "Versements" };
  const SWITCH_HINTS = {
    collections: "Les paiements des clients par Mobile Money.",
    payouts: "L'argent envoyé aux prestataires.",
  };

  async function renderSwitches(main) {
    main.replaceChildren(head("Interrupteurs", "Couper un flux arrête l'argent tout de suite. Le rouvrir se confirme sur le téléphone."));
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
      const label = SWITCH_LABELS[item.name] || item.name;
      const button = item.is_open
        ? el("button", {
            class: "danger",
            text: "Couper",
            onclick: () =>
              reasonDialog("Couper les " + label.toLowerCase(), "Dites pourquoi, pour l'équipe.", "Couper maintenant", async (reason) => {
                try {
                  await api("POST", "/switches/" + encodeURIComponent(item.name) + "/cut", { reason });
                  toast(label + " coupés.");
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
              reasonDialog("Rouvrir les " + label.toLowerCase(), "Dites pourquoi le problème est réglé.", "Continuer", (reason) =>
                askPhone("Rouvrir les " + label.toLowerCase() + ".", "switch_open", item.name, { reason }), true),
          });
      grid.append(
        el(
          "div",
          { class: "card" },
          el("div", { class: "spread" }, el("h3", { text: label }), el("span", { class: "pill " + (item.is_open ? "green" : "red"), text: item.is_open ? "Ouvert" : "Coupé" })),
          el("p", { class: "muted", text: SWITCH_HINTS[item.name] || "" }),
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
