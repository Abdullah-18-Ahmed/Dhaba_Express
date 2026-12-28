"use strict";

const byId = (id) => document.getElementById(id);
const formatNumber = new Intl.NumberFormat("en-PK");
const money = (price) => `Rs ${formatNumber.format(price)}`;
const titleCase = (text) => text.charAt(0).toUpperCase() + text.slice(1);
const descriptions = {
  karahi: "Chicken, tomato, ginger & green chilli",
  biryani: "Fragrant basmati rice & fried onions",
  naan: "Tandoor-baked flatbread",
  chai: "Hot milk tea with cardamom",
};
const views = ["menu", "orders", "kitchen", "report"];

const cart = new Map();
const pages = { customer: ["menu", "orders"], chef: ["kitchen"], owner: ["report"], staff: ["kitchen", "report"] };
let placing = false;
let menu = [];

const account = document.body.dataset;
const online = account.online === "1";
const finalStatuses = new Set(["delivered", "failed", "cancelled"]);
const streams = new Map();
const drawer = byId("drawer");
const mobile = matchMedia("(max-width: 900px)");
const profile = document.querySelector(".account");
let fetching = false;
let cooking = false;
let signingOut = false;

let toastTimer;

async function api(path, method = "GET", body) {
  let response;
  try {
    response = await fetch(path, {
      method,
      headers: body === undefined ? {} : { "Content-Type": "application/json" },
      body: body === undefined ? undefined : JSON.stringify(body),
    });
  } catch {
    throw new Error("Could not reach Dhaba Express. Please try again.");
  }
  if (response.status === 204) return null;
  const data = await response.json().catch(() => null);
  if (!response.ok) {
    const detail = data?.detail;
    const message = Array.isArray(detail) ? detail[0]?.msg : detail;
    throw Object.assign(new Error(message || "That action could not be completed."), { status: response.status });
  }
  return data;
}

function notice(id, text = "", error = false) {
  const node = byId(id);
  node.textContent = text;
  node.dataset.error = String(error);
  node.hidden = !text;
}

function toast(message) {
  clearTimeout(toastTimer);
  notice("global-status", message);
  toastTimer = setTimeout(() => notice("global-status"), 4500);
}

function textNode(tag, text, className) {
  const node = document.createElement(tag);
  node.textContent = text;
  if (className) node.className = className;
  return node;
}

function handleSessionExpiry(error) {
  if (signingOut) return;
  if (error.status === 401 || (!online && error.status === 403)) location.replace("/");
}

function icon(name) {
  const svg = document.createElementNS("http://www.w3.org/2000/svg", "svg");
  svg.setAttribute("class", "icon");
  svg.setAttribute("aria-hidden", "true");
  const use = document.createElementNS(svg.namespaceURI, "use");
  use.setAttribute("href", "#" + name);
  svg.append(use);
  return svg;
}

function openCart() {
  if (mobile.matches) {
    drawer.append(byId("cart"));
    drawer.showModal();
  } else {
    if (currentView() !== "menu") {
      history.pushState(null, "", "#menu");
      navigate();
    }
    byId("cart").scrollIntoView({block: "nearest"});
    byId("basket-heading").focus();
  }
}

function currentView() {
  const hash = location.hash.slice(1);
  const allowed = pages[account.role];
  return allowed.includes(hash) ? hash : allowed[0];
}

function navigate() {
  drawer.close();
  profile.open = false;
  const active = currentView();
  const allowed = pages[account.role];
  if (!allowed.includes(location.hash.slice(1))) {
    history.replaceState(null, "", "#" + active);
  }
  document.querySelector(".brand").hash = allowed[0];
  for (const name of views) byId(`${name}-view`).hidden = name !== active;
  for (const link of document.querySelectorAll("nav a")) {
    link.hidden = !allowed.includes(link.hash.slice(1));
    if (link.hash === `#${active}`) link.setAttribute("aria-current", "page");
    else link.removeAttribute("aria-current");
  }
  byId("cart-link").hidden = !cart.size || active !== "menu";
  if (active === "report") loadOverview();
  else refreshOrders();
}

function renderMenu() {
  const rank = {karahi: 0, biryani: 1, naan: 2, chai: 3};
  const list = byId("dish-list");
  list.replaceChildren();
  const search = online ? byId("menu-search").value.toLowerCase().trim() : "";
  const maximum = online ? byId("menu-price").valueAsNumber : NaN;
  const spicy = online && byId("menu-spicy").checked;
  const visible = menu.filter(dish => dish.name.includes(search) &&
    (!Number.isFinite(maximum) || dish.price <= maximum) && (!spicy || dish.spicy));
  visible.sort((a, b) => (rank[a.name] ?? 4) - (rank[b.name] ?? 4));
  for (const dish of visible) {
    const label = titleCase(dish.name);
    const row = document.createElement("li");
    row.className = "dish-row";
    row.dataset.dish = dish.name;
    const copy = document.createElement("div");
    copy.append(textNode("strong", dish.label || label, "dish-name"));
    if (descriptions[dish.name]) copy.append(textNode("p", descriptions[dish.name], "dish-detail"));
    const photo = new Image();
    photo.className = "photo";
    photo.alt = label;
    photo.onerror = () => {
      photo.onerror = null;
      photo.classList.add("fallback");
      photo.src = "/assets/karahi.svg";
    };
    photo.src = Object.hasOwn(rank, dish.name) ? "/assets/" + dish.name + ".webp" : "/assets/karahi.svg";
    const button = textNode("button", "", "button add");
    button.append(icon("plus"), "Add");
    button.setAttribute("aria-label", "Add " + label);
    button.type = "button";
    button.addEventListener("click", () => changeQuantity(dish, 1));
    const footer = textNode("div", "", "dish-footer");
    footer.append(textNode("strong", money(dish.price)), button);
    row.append(photo, copy, footer);
    list.append(row);
  }
  notice("menu-status", visible.length ? "" : "No dishes match your filters.");
  renderCart();
}

async function loadMenu() {
  notice("menu-status", "Loading menu…");
  byId("retry-menu").hidden = true;
  try {
    menu = (await api("/menu")).map(dish => online
      ? {...dish, label: dish.name, name: dish.name.toLowerCase()} : dish);
    renderMenu();
  } catch (error) {
    notice("menu-status", error.message, true);
    byId("retry-menu").hidden = false;
  }
}

function changeQuantity(dish, step) {
  if (placing) return;
  const next = (cart.get(dish) || 0) + step;
  if (next > 20) return toast("Maximum 20 per dish.");
  if (next > 0) cart.set(dish, next);
  else cart.delete(dish);
  notice("order-status");
  byId("track").hidden = true;
  renderCart();

}

function renderCart() {
  const list = byId("cart-lines");
  const focusLabel = list.contains(document.activeElement) ? document.activeElement.ariaLabel : null;
  list.replaceChildren();
  let total = 0;
  for (const [dish, count] of cart) {
    const label = titleCase(dish.name);
    const row = textNode("div", "", "basket-line");
    const controls = textNode("div", "", "quantity-row");
    for (const step of [-1, 1]) {
      const button = document.createElement("button");
      button.append(icon(step === 1 ? "plus" : "minus"));
      button.type = "button";
      button.setAttribute("aria-label", (step === 1 ? "Increase " : "Decrease ") + label);
      button.disabled = placing || (step === 1 && count === 20);
      button.onclick = () => changeQuantity(dish, step);
      controls.append(button);
      if (step === -1) controls.append(textNode("span", count));
    }
    row.append(textNode("strong", label), controls, textNode("span", money(count * dish.price)));
    list.append(row);
    total += count * dish.price;
  }
  if (focusLabel) {
    const next = Array.from(list.querySelectorAll("button")).find(button => button.ariaLabel === focusLabel && !button.disabled);
    (next || byId("basket-heading")).focus();
  }
  byId("cart-count").textContent = Array.from(cart.values()).reduce((sum, count) => sum + count, 0);
  byId("empty-basket").hidden = cart.size > 0 || !byId("track").hidden;
  byId("order-form").hidden = !cart.size;
  byId("order-total").textContent = money(total);
  byId("cart-link").hidden = !cart.size || currentView() !== "menu";
  byId("cart-link").textContent = "View order · " + money(total);
  byId("place-order").disabled = placing;
  for (const button of document.querySelectorAll(".dish-row button")) button.disabled = placing;
}

async function accountAction() {
  signingOut = true;
  const button = byId("account-button");
  button.disabled = true;
  try {
    await api("/logout", "POST");
    location.replace("/");
  } catch (error) {
    signingOut = false;
    toast(error.message);
  } finally {
    button.disabled = false;
  }
}

async function submitOrder(event) {
  event.preventDefault();
  if (!cart.size || placing) return;
  const address = online ? byId("delivery-address").value.trim() : "";
  if (online && address.length < 10) {
    notice("order-status", "Enter a delivery address of at least 10 characters.", true);
    byId("delivery-address").focus();
    return;
  }
  placing = true;
  renderCart();
  notice("order-status", "Placing your order…");
  const items = Array.from(cart, ([dish, quantity]) => online
    ? {dish_id: dish.id, quantity} : {dish: dish.name, quantity});
  try {
    const order = await api("/orders", "POST", online
      ? {items, address, note: byId("delivery-note").value.trim() || null} : {items});
    cart.clear();
    byId("track").hidden = false;
    if (currentView() === "orders") refreshOrders();
    notice("order-status", "Order #" + order.id + " placed · " + describe(order) + " · " + money(order.total));
  } catch (error) {
    notice("order-status", error.message, true);
    handleSessionExpiry(error);
  } finally {
    placing = false;
    renderCart();
  }
}

function describe(order) {
  return order.items.map(item => item.quantity + " × " + titleCase(item.dish_name || item.dish)).join(", ");
}

function ticket(order) {
  const item = textNode("li", "", "panel ticket");
  item.dataset.orderId = order.id;
  const head = textNode("div", "", "heading");
  const state = textNode("span", titleCase(order.status), "status");
  state.dataset.status = order.status;
  head.append(textNode("h3", "Order #" + order.id), state);
  item.append(head);
  for (const line of order.items) {
    const dish = textNode("p", "", "ticket-line");
    dish.append(textNode("strong", line.quantity + " × "), titleCase(line.dish_name || line.dish));
    item.append(dish);
  }
  if (order.total !== undefined) {
    item.append(textNode("strong", money(order.total), "ticket-price"));
    if (order.status === "failed") {
      item.append(textNode("p", "Payment failed. Place a new order to try again.", "error"));
    } else if (order.status !== "cancelled") {
      const steps = online ? ["placed", "paying", "paid", "cooking", "delivered"] : ["placed", "paid", "cooked", "delivered"];
      const progress = textNode("ol", "", "progress");
      for (const step of steps) {
        const marker = textNode("li", titleCase(step));
        if (step === order.status) marker.setAttribute("aria-current", "step");
        if (steps.indexOf(step) <= steps.indexOf(order.status)) marker.className = "done";
        progress.append(marker);
      }
      item.append(progress);
    }
    if (online && order.delivery_minutes !== null && order.delivery_minutes !== undefined) {
      item.append(textNode("p", `Estimated delivery: ${order.delivery_minutes} minutes`));
    }
    if (online && order.status === "placed" && account.role === "customer") {
      const cancel = textNode("button", "Cancel order", "button cancel-order");
      cancel.type = "button";
      cancel.onclick = async () => {
        cancel.disabled = true;
        try {
          await api(`/orders/${order.id}/cancel`, "POST");
          toast("Order cancelled.");
        } catch (error) {
          toast(error.message);
          handleSessionExpiry(error);
        } finally {
          await refreshOrders();
          cancel.disabled = false;
        }
      };
      item.append(cancel);
    }
  }
  return item;
}

function renderBoard(orders) {
  const columns = [
    ["queue-list", "waiting-count", ["placed"], "No waiting orders"],
    ["cooking-list", "cooking-count", ["paying", "paid", "cooking", "cooked"], "Nothing on the stoves"],
    ["kitchen-list", "completed-count", ["failed", "delivered", "cancelled"], "No completed orders"],
  ];
  for (const [list, count, statuses, empty] of columns) {
    const group = orders.filter(order => statuses.includes(order.status));
    byId(count).textContent = group.length;
    byId(list).replaceChildren(...(group.length ? group.map(ticket) : [textNode("li", empty, "empty")]));
  }
}

let lastSnapshot = "";

function watchOrders(orders) {
  const active = new Set(orders.filter(order => !finalStatuses.has(order.status)).map(order => order.id));
  for (const [id, stream] of streams) {
    if (!active.has(id)) {
      stream.close();
      streams.delete(id);
    }
  }
  for (const order of orders) {
    if (!active.has(order.id) || streams.has(order.id)) continue;
    const stream = new EventSource(`/orders/${order.id}/events`);
    streams.set(order.id, stream);
    stream.addEventListener("status", event => {
      const update = JSON.parse(event.data);
      if (currentView() === "orders") {
        const card = byId("history-list").querySelector(`[data-order-id="${order.id}"]`);
        card?.replaceWith(ticket(Object.assign(order, update)));
      }
      if (finalStatuses.has(update.status)) {
        stream.close();
        streams.delete(order.id);
      }
    });
    stream.onerror = () => {
      stream.close();
      streams.delete(order.id);
    };
  }
}

async function refreshOrders() {
  const view = currentView();
  if (signingOut || fetching || !["orders", "kitchen"].includes(view)) return;
  fetching = true;
  const chef = view === "kitchen";
  const status = chef ? "queue-status" : "history-status";
  const button = byId(chef ? "refresh-queue" : "refresh-orders");
  button.disabled = true;
  if (!lastSnapshot) notice(status, "Loading orders…");
  try {
    const orders = await api(chef ? (online ? "/kitchen" : "/kitchen?include_completed=true") :
      (online ? "/orders?limit=50" : "/orders/me"));
    const snapshot = JSON.stringify(orders);
    if (snapshot !== lastSnapshot) {
      if (chef) renderBoard(orders);
      else byId("history-list").replaceChildren(...(online ? orders : orders.reverse()).map(ticket));
      lastSnapshot = snapshot;
    }
    if (online && !chef) watchOrders(orders);
    notice(status, !chef && !orders.length ? "You have no orders yet." : "");
  } catch (error) {
    notice(status, error.message, true);
    handleSessionExpiry(error);
  } finally {
    button.disabled = false;
    fetching = false;
  }
}

async function runBatch(operation) {
  if (cooking) return;
  cooking = true;
  clearTimeout(pollTimer);
  pollTimer = setTimeout(poll, 400);
  const buttons = [byId("cook-button"), byId("recover-button")];
  for (const button of buttons) button.disabled = true;
  notice("kitchen-status", "Processing orders…");
  try {
    const result = await api("/kitchen/" + operation, "POST");
    if (online) {
      notice("kitchen-status", result.waiting ? `${result.waiting} order(s) queued for cooking.` : "No waiting orders.");
      return;
    }
    const empty = operation === "recover" ? "No interrupted orders." : "No waiting orders.";
    const outcome = result.orders.length ? result.orders.length + " processed." : empty;
    notice("kitchen-status", outcome + " Delivery estimate: " + result.delivery_minutes + " minutes.");
  } catch (error) {
    notice("kitchen-status", error.message, true);
    handleSessionExpiry(error);
  } finally {
    cooking = false;
    for (const button of buttons) button.disabled = false;
    refreshOrders();
  }
}

function chart(id, entries, maximum, empty) {
  const list = byId(id);
  list.replaceChildren();
  if (!entries.length) list.append(textNode("li", empty, "empty"));
  for (const [label, count] of entries) {
    const bar = textNode("li", "", "bar");
    const meter = document.createElement("progress");
    meter.max = maximum;
    meter.value = count;
    meter.setAttribute("aria-label", titleCase(label));
    bar.dataset.status = label;
    bar.append(textNode("span", titleCase(label)), meter, textNode("strong", formatNumber.format(count)));
    list.append(bar);
  }
}

function showReport({report, units}) {
  byId("report-revenue").textContent = money(report.revenue);
  byId("report-orders").textContent = formatNumber.format(report.orders);
  byId("report-delivered").textContent = formatNumber.format(report.by_status.delivered || 0);
  byId("report-failed").textContent = formatNumber.format(report.by_status.failed || 0);
  byId("report-seller").textContent = report.best_seller ? "Best seller: " + titleCase(report.best_seller) : "";
  const sales = Object.entries(units).sort((a, b) => b[1] - a[1]);
  chart("units", sales, sales[0]?.[1], "No dishes delivered yet.");
  chart("report-statuses", Object.entries(report.by_status), report.orders, "No orders yet.");
  byId("report-result").hidden = false;
}

function download(report) {
  const link = document.createElement("a");
  link.download = "report.json";
  link.href = URL.createObjectURL(new Blob([JSON.stringify(report, null, 2)], {type: "application/json"}));
  link.click();
  setTimeout(() => URL.revokeObjectURL(link.href), 1000);
}

async function loadOverview(action = "view") {
  const controls = [byId("report-button"), byId("export-button")];
  for (const button of controls) button.disabled = true;
  notice("report-status", "Loading sales…");
  try {
    const result = await api("/reports/overview", action === "view" || online ? "GET" : "POST");
    showReport(result);
    if (action === "export") download(result.report);
    const hosted = online || account.hosted === "1";
    const message = action === "view" ? "" : "Report saved as report.json.";
    notice("report-status", hosted && action !== "view"
      ? (action === "export" ? "JSON report downloaded." : "Report generated.")
      : message);
  } catch (error) {
    notice("report-status", error.message, true);
    handleSessionExpiry(error);
  } finally {
    for (const button of controls) button.disabled = false;
  }
}

window.addEventListener("hashchange", navigate);
window.addEventListener("pageshow", event => {
  if (event.persisted) location.reload();
});
document.addEventListener("click", event => {
  if (!profile.contains(event.target)) profile.open = false;
});
document.addEventListener("keydown", event => {
  if (event.key === "Escape" && profile.open) {
    profile.open = false;
    profile.querySelector("summary").focus();
  }
});
byId("account-button").onclick = accountAction;
byId("retry-menu").onclick = loadMenu;
if (online) {
  for (const id of ["menu-search", "menu-price", "menu-spicy"]) byId(id).oninput = renderMenu;
}
byId("order-form").onsubmit = submitOrder;
byId("cart-button").onclick = openCart;
byId("cart-link").onclick = openCart;
byId("close-cart").onclick = () => drawer.close();
byId("track").onclick = () => {
  drawer.close();
  if (currentView() === "orders") refreshOrders();
};
drawer.onclick = event => {
  if (event.target === drawer) drawer.close();
};
drawer.onclose = () => byId("cart-slot").append(byId("cart"));
mobile.addEventListener("change", () => drawer.close());
byId("refresh-orders").onclick = refreshOrders;
byId("refresh-queue").onclick = refreshOrders;
byId("cook-button").onclick = () => runBatch("cook");
byId("recover-button").onclick = () => runBatch("recover");
byId("report-button").onclick = () => loadOverview("save");
byId("export-button").onclick = () => loadOverview("export");

const banner = document.querySelector(".banner img");
banner.onerror = () => banner.hidden = true;
if (banner.complete && !banner.naturalWidth) banner.hidden = true;
navigate();
document.querySelector(".site-header").hidden = false;
if (account.role === "customer") loadMenu();
let pollTimer;
function poll() {
  if (!document.hidden) refreshOrders();
  pollTimer = setTimeout(poll, cooking ? 600 : 2500);
}
if (account.role !== "owner") {
  pollTimer = setTimeout(poll, 800);
  document.addEventListener("visibilitychange", () => {
    if (!document.hidden) refreshOrders();
  });
}
