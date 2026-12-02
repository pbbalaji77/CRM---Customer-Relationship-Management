/**
 * CRM Pro - Serverless Static Edition (100% browser-based via localStorage).
 * Works directly on Vercel, GitHub Pages, or local file:// without a backend server.
 */
(function () {
  var DB_KEY = "crm_pro_static_db_v1";
  var SESSION_KEY = "crm_pro_static_user_id";

  var LEAD_STAGES = ["New", "Contacted", "Qualified", "Proposal", "Won", "Lost"];
  var ALLOWED_TRANSITIONS = {
    New: ["Contacted", "Qualified", "Lost"],
    Contacted: ["New", "Qualified", "Proposal", "Lost"],
    Qualified: ["Contacted", "Proposal", "Won", "Lost"],
    Proposal: ["Qualified", "Won", "Lost"],
    Won: ["Proposal"],
    Lost: ["New", "Contacted", "Qualified"],
  };

  var undoStack = [];
  var activeRoute = "dashboard";
  var selectedCustomerId = null;
  var activeCharts = [];
  var customerFilters = { q: "", city: "", sortBy: "name" };
  var dealSort = { algo: "merge", dir: "desc", status: "" };

  function escapeHtml(str) {
    return String(str == null ? "" : str)
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;")
      .replace(/'/g, "&#39;");
  }

  function showToast(message, type, title) {
    var container = document.getElementById("toast-container");
    if (!container) return;
    var toast = document.createElement("div");
    toast.className = "toast toast-" + (type || "info");
    var body = document.createElement("div");
    if (title) {
      var s = document.createElement("strong");
      s.style.display = "block";
      s.textContent = title;
      body.appendChild(s);
    }
    var msgSpan = document.createElement("span");
    msgSpan.textContent = message;
    body.appendChild(msgSpan);

    var close = document.createElement("button");
    close.type = "button";
    close.textContent = "×";
    close.style.cssText =
      "background:none;border:none;color:inherit;font-size:1.1rem;cursor:pointer;padding:0;";
    close.addEventListener("click", function () {
      toast.remove();
    });
    toast.appendChild(body);
    toast.appendChild(close);
    container.appendChild(toast);
    setTimeout(function () {
      if (toast.parentNode) toast.remove();
    }, 4500);
  }

  // --- DSA Helpers (Trie, Merge Sort, Quick Sort) ---
  function buildTrie(customers) {
    var root = { ch: {}, items: [] };
    customers.forEach(function (c) {
      if (c.is_deleted) return;
      var node = root;
      var key = (c.name || "").toLowerCase();
      for (var i = 0; i < key.length; i++) {
        var ch = key[i];
        if (!node.ch[ch]) node.ch[ch] = { ch: {}, items: [] };
        node = node.ch[ch];
      }
      node.items.push(c);
    });
    return root;
  }

  function searchTrie(root, prefix, limit) {
    var q = (prefix || "").trim().toLowerCase();
    if (!q) return [];
    var node = root;
    for (var i = 0; i < q.length; i++) {
      node = node.ch[q[i]];
      if (!node) return [];
    }
    var out = [];
    var stack = [node];
    while (stack.length && out.length < (limit || 8)) {
      var curr = stack.pop();
      curr.items.forEach(function (item) {
        if (out.length < (limit || 8)) out.push(item);
      });
      Object.keys(curr.ch)
        .sort()
        .reverse()
        .forEach(function (k) {
          stack.push(curr.ch[k]);
        });
    }
    return out;
  }

  function mergeSort(arr, keyFn, desc) {
    if (arr.length <= 1) return arr.slice();
    var mid = Math.floor(arr.length / 2);
    var left = mergeSort(arr.slice(0, mid), keyFn, desc);
    var right = mergeSort(arr.slice(mid), keyFn, desc);
    var res = [];
    var i = 0;
    var j = 0;
    while (i < left.length && j < right.length) {
      var a = keyFn(left[i]);
      var b = keyFn(right[j]);
      var takeLeft = desc ? a >= b : a <= b;
      if (takeLeft) res.push(left[i++]);
      else res.push(right[j++]);
    }
    return res.concat(left.slice(i)).concat(right.slice(j));
  }

  function quickSort(arr, keyFn, desc) {
    if (arr.length <= 1) return arr.slice();
    var pivot = keyFn(arr[Math.floor(arr.length / 2)]);
    var lt = [];
    var eq = [];
    var gt = [];
    arr.forEach(function (item) {
      var v = keyFn(item);
      if (v < pivot) lt.push(item);
      else if (v > pivot) gt.push(item);
      else eq.push(item);
    });
    var first = desc ? quickSort(gt, keyFn, desc) : quickSort(lt, keyFn, desc);
    var last = desc ? quickSort(lt, keyFn, desc) : quickSort(gt, keyFn, desc);
    return first.concat(eq, last);
  }

  // --- Initial Seed Data ---
  function createSeedDb() {
    var now = new Date();
    var ym = function (offset) {
      var d = new Date(now.getFullYear(), now.getMonth() - offset, 10);
      return d.toISOString();
    };
    return {
      nextId: 100,
      users: [
        { id: 1, name: "System Administrator", email: "admin@crm.local", password: "Admin@123456!", role: "admin", manager_id: null, is_active: true },
        { id: 2, name: "Maya Patel", email: "manager@crm.local", password: "Manager@123!", role: "manager", manager_id: null, is_active: true },
        { id: 3, name: "Alex Rivera", email: "alex@crm.local", password: "Exec@123!", role: "executive", manager_id: 2, is_active: true },
        { id: 4, name: "Jordan Chen", email: "jordan@crm.local", password: "Exec@123!", role: "executive", manager_id: 2, is_active: true },
      ],
      customers: [
        { id: 1, name: "Alice Johnson", email: "alice@acme.io", phone: "+1-555-0101", company: "Acme Cloud", city: "New York", owner_id: 3, is_deleted: false, created_at: ym(2) },
        { id: 2, name: "Marcus Vance", email: "marcus@northstar.co", phone: "+1-555-0102", company: "Northstar AI", city: "San Francisco", owner_id: 3, is_deleted: false, created_at: ym(1) },
        { id: 3, name: "Priya Nair", email: "priya@veridian.org", phone: "+1-555-0103", company: "Veridian Bio", city: "Austin", owner_id: 4, is_deleted: false, created_at: ym(1) },
        { id: 4, name: "Elena Rostova", email: "elena@kestrel.dev", phone: "+1-555-0104", company: "Kestrel Labs", city: "Chicago", owner_id: 2, is_deleted: false, created_at: ym(0) },
      ],
      leads: [
        { id: 1, title: "Acme Cloud Enterprise", customer_id: 1, assigned_to: 3, stage: "Proposal", estimated_value: 45000, source: "Referral" },
        { id: 2, title: "Northstar Seat Expansion", customer_id: 2, assigned_to: 3, stage: "Qualified", estimated_value: 28000, source: "Website" },
        { id: 3, title: "Veridian Annual License", customer_id: 3, assigned_to: 4, stage: "Contacted", estimated_value: 62000, source: "LinkedIn" },
        { id: 4, title: "Kestrel Team Rollout", customer_id: 4, assigned_to: 2, stage: "New", estimated_value: 18500, source: "Conference" },
      ],
      deals: [
        { id: 1, title: "Acme Core Renewal", customer_id: 1, owner_id: 3, value: 42000, currency: "USD", probability: 100, status: "Won", expected_close_date: "2026-11-20", closed_at: ym(2) },
        { id: 2, title: "Veridian Pilot", customer_id: 3, owner_id: 4, value: 58000, currency: "USD", probability: 100, status: "Won", expected_close_date: "2026-11-28", closed_at: ym(1) },
        { id: 3, title: "Kestrel Platform", customer_id: 4, owner_id: 2, value: 31000, currency: "USD", probability: 100, status: "Won", expected_close_date: "2026-12-01", closed_at: ym(0) },
        { id: 4, title: "Northstar Q1 Suite", customer_id: 2, owner_id: 3, value: 28000, currency: "USD", probability: 65, status: "Open", expected_close_date: "2026-12-22", closed_at: null },
      ],
      activities: [
        { id: 1, customer_id: 1, user_id: 3, activity_type: "call", subject: "Security review call", description: "Shared SOC2 documentation.", occurred_at: ym(0) },
        { id: 2, customer_id: 2, user_id: 3, activity_type: "meeting", subject: "Architecture demo", description: "Walked through API endpoints.", occurred_at: ym(0) },
      ],
      tasks: [
        { id: 1, title: "Send final MSA to Alice", customer_id: 1, assigned_to: 3, due_date: now.toISOString(), priority: "urgent", status: "pending" },
        { id: 2, title: "Follow up on Northstar pricing", customer_id: 2, assigned_to: 3, due_date: now.toISOString(), priority: "high", status: "pending" },
        { id: 3, title: "Prepare Veridian onboarding deck", customer_id: 3, assigned_to: 4, due_date: now.toISOString(), priority: "medium", status: "in_progress" },
      ],
      notifications: [
        { id: 1, user_id: 1, title: "Welcome to CRM Pro", message: "Running in zero-server browser mode (localStorage).", category: "info", is_read: false, created_at: now.toISOString() },
        { id: 2, user_id: 3, title: "Lead Assigned", message: "Northstar Seat Expansion is assigned to you.", category: "lead_assigned", is_read: false, created_at: now.toISOString() },
      ],
      audit_logs: [
        { id: 1, user_id: 1, action: "SEED", entity_type: "System", entity_id: 1, before_data: null, after_data: { mode: "static-browser" }, created_at: now.toISOString() },
      ],
    };
  }

  var memoryFallback = {};

  function storageGet(key) {
    try {
      return window.localStorage.getItem(key);
    } catch (_err) {
      return Object.prototype.hasOwnProperty.call(memoryFallback, key)
        ? memoryFallback[key]
        : null;
    }
  }

  function storageSet(key, val) {
    memoryFallback[key] = val;
    try {
      window.localStorage.setItem(key, val);
    } catch (_err) {}
  }

  function storageRemove(key) {
    delete memoryFallback[key];
    try {
      window.localStorage.removeItem(key);
    } catch (_err) {}
  }

  function loadDb() {
    var raw = storageGet(DB_KEY);
    if (raw) {
      try {
        return JSON.parse(raw);
      } catch (_err) {}
    }
    var seeded = createSeedDb();
    saveDb(seeded);
    return seeded;
  }

  function saveDb(db) {
    storageSet(DB_KEY, JSON.stringify(db));
  }

  function nextId(db) {
    db.nextId = (db.nextId || 100) + 1;
    return db.nextId;
  }

  function currentUser(db) {
    var uid = Number(storageGet(SESSION_KEY) || 0);
    return db.users.find(function (u) {
      return u.id === uid && u.is_active;
    }) || null;
  }

  function visibleOwnerIds(db, user) {
    if (user.role === "admin") return null;
    if (user.role === "manager") {
      var ids = [user.id];
      db.users.forEach(function (u) {
        if (u.manager_id === user.id) ids.push(u.id);
      });
      return ids;
    }
    return [user.id];
  }

  function canAccessOwner(db, user, ownerId) {
    var ids = visibleOwnerIds(db, user);
    return ids === null || ids.indexOf(ownerId) !== -1;
  }

  function userName(db, id) {
    var u = db.users.find(function (x) { return x.id === id; });
    return u ? u.name : "-";
  }

  function customerName(db, id) {
    var c = db.customers.find(function (x) { return x.id === id; });
    return c ? c.name : "-";
  }

  function addAudit(db, user, action, entityType, entityId, beforeData, afterData) {
    db.audit_logs.unshift({
      id: nextId(db),
      user_id: user.id,
      action: action,
      entity_type: entityType,
      entity_id: entityId,
      before_data: beforeData || null,
      after_data: afterData || null,
      created_at: new Date().toISOString(),
    });
  }

  function pushNotification(db, userId, title, message, category) {
    db.notifications.unshift({
      id: nextId(db),
      user_id: userId,
      title: title,
      message: message,
      category: category || "info",
      is_read: false,
      created_at: new Date().toISOString(),
    });
  }

  function updateBell(db, user) {
    var badge = document.getElementById("notification-bell-count");
    if (!badge) return;
    var unread = db.notifications.filter(function (n) {
      return n.user_id === user.id && !n.is_read;
    }).length;
    badge.textContent = unread > 99 ? "99+" : String(unread);
    badge.hidden = unread === 0;
  }

  // --- Route Rendering ---
  function renderApp() {
    var db = loadDb();
    var user = currentUser(db);
    var authView = document.getElementById("auth-view");
    var appView = document.getElementById("app-view");

    if (!user) {
      authView.hidden = false;
      authView.style.display = "flex";
      appView.hidden = true;
      appView.style.display = "none";
      return;
    }

    authView.hidden = true;
    authView.style.display = "none";
    appView.hidden = false;
    appView.style.display = "flex";
    document.getElementById("user-role-badge").textContent =
      user.role.charAt(0).toUpperCase() + user.role.slice(1);
    document.getElementById("sidebar-user-name").textContent = user.name;
    document.getElementById("sidebar-user-email").textContent = user.email;
    document.getElementById("nav-users").hidden = user.role !== "admin";
    document.getElementById("nav-audit").hidden = user.role !== "admin";

    document.querySelectorAll(".nav-link").forEach(function (btn) {
      btn.classList.toggle("active", btn.getAttribute("data-route") === activeRoute);
    });

    updateBell(db, user);

    var titles = {
      dashboard: "Sales Dashboard",
      customers: "Customers",
      customerDetail: "Customer Detail",
      leads: "Lead Pipeline (Kanban)",
      deals: "Deals & Revenue",
      activities: "Activity Timeline",
      tasks: "Tasks & Reminders",
      notifications: "Notifications",
      reports: "Reports & Exports",
      users: "User Administration",
      audit: "System Audit Log",
      profile: "Account Profile",
    };
    document.getElementById("page-title").textContent = titles[activeRoute] || "CRM Pro";

    activeCharts.forEach(function (c) { try { c.destroy(); } catch (_e) {} });
    activeCharts = [];

    var root = document.getElementById("main-content");
    if (activeRoute === "dashboard") renderDashboard(root, db, user);
    else if (activeRoute === "customers") renderCustomers(root, db, user);
    else if (activeRoute === "customerDetail") renderCustomerDetail(root, db, user);
    else if (activeRoute === "leads") renderLeads(root, db, user);
    else if (activeRoute === "deals") renderDeals(root, db, user);
    else if (activeRoute === "activities") renderActivities(root, db, user);
    else if (activeRoute === "tasks") renderTasks(root, db, user);
    else if (activeRoute === "notifications") renderNotifications(root, db, user);
    else if (activeRoute === "reports") renderReports(root, db, user);
    else if (activeRoute === "users") renderUsers(root, db, user);
    else if (activeRoute === "audit") renderAudit(root, db, user);
    else if (activeRoute === "profile") renderProfile(root, db, user);
  }

  function renderDashboard(root, db, user) {
    var customers = db.customers.filter(function (c) {
      return !c.is_deleted && canAccessOwner(db, user, c.owner_id);
    });
    var leads = db.leads.filter(function (l) {
      return canAccessOwner(db, user, l.assigned_to);
    });
    var wonDeals = db.deals.filter(function (d) {
      return d.status === "Won" && canAccessOwner(db, user, d.owner_id);
    });
    var totalRev = wonDeals.reduce(function (acc, d) { return acc + Number(d.value || 0); }, 0);
    var tasksDue = db.tasks.filter(function (t) {
      return t.status !== "completed" && canAccessOwner(db, user, t.assigned_to);
    });

    root.innerHTML =
      '<div class="grid-4" style="margin-bottom:1.25rem;">' +
        '<div class="kpi-card"><div class="kpi-label">Total Customers</div><div class="kpi-value">' + customers.length + "</div></div>" +
        '<div class="kpi-card"><div class="kpi-label">Pipeline Leads</div><div class="kpi-value">' + leads.length + "</div></div>" +
        '<div class="kpi-card"><div class="kpi-label">Won Revenue</div><div class="kpi-value">$' + totalRev.toLocaleString() + "</div></div>" +
        '<div class="kpi-card"><div class="kpi-label">Open Tasks</div><div class="kpi-value">' + tasksDue.length + "</div></div>" +
      "</div>" +
      '<div class="grid-2">' +
        '<section class="card"><div class="card-header"><h2 class="card-title">Leads by Stage</h2></div><canvas id="s-funnel"></canvas></section>' +
        '<section class="card"><div class="card-header"><h2 class="card-title">Monthly Won Revenue</h2></div><canvas id="s-revenue"></canvas></section>' +
      "</div>" +
      '<div class="grid-2">' +
        '<section class="card"><div class="card-header"><h2 class="card-title">Top Performers (Top-K)</h2></div><canvas id="s-performers"></canvas></section>' +
        '<section class="card"><div class="card-header"><h2 class="card-title">Active Tasks</h2></div>' +
          (tasksDue.length
            ? tasksDue.slice(0, 6).map(function (t) {
                return '<div style="padding:0.55rem 0;border-bottom:1px solid var(--border);display:flex;justify-content:space-between;">' +
                  "<strong>" + escapeHtml(t.title) + "</strong>" +
                  '<span class="badge badge-warning">' + escapeHtml(t.priority) + "</span></div>";
              }).join("")
            : '<p class="empty-state">No open tasks.</p>') +
        "</section>" +
      "</div>";

    if (!window.Chart) return;
    var styles = getComputedStyle(document.documentElement);
    var textCol = styles.getPropertyValue("--text-muted").trim() || "#64748b";
    var gridCol = styles.getPropertyValue("--border").trim() || "#e2e8f0";
    var scales = {
      x: { ticks: { color: textCol }, grid: { color: gridCol } },
      y: { ticks: { color: textCol }, grid: { color: gridCol } },
    };

    var stageCounts = LEAD_STAGES.map(function (s) {
      return leads.filter(function (l) { return l.stage === s; }).length;
    });
    activeCharts.push(new window.Chart(document.getElementById("s-funnel"), {
      type: "bar",
      data: {
        labels: LEAD_STAGES,
        datasets: [{ label: "Leads", data: stageCounts, backgroundColor: ["#3b82f6", "#6366f1", "#8b5cf6", "#f59e0b", "#16a34a", "#ef4444"], borderRadius: 6 }],
      },
      options: { indexAxis: "y", responsive: true, scales: scales, plugins: { legend: { display: false } } },
    }));

    var monthTotals = {};
    wonDeals.forEach(function (d) {
      var m = (d.closed_at || new Date().toISOString()).slice(0, 7);
      monthTotals[m] = (monthTotals[m] || 0) + Number(d.value || 0);
    });
    var months = Object.keys(monthTotals).sort();
    activeCharts.push(new window.Chart(document.getElementById("s-revenue"), {
      type: "line",
      data: {
        labels: months.length ? months : ["No data"],
        datasets: [{ label: "Won Revenue ($)", data: months.length ? months.map(function (m) { return monthTotals[m]; }) : [0], borderColor: "#3b82f6", backgroundColor: "rgba(59,130,246,0.14)", fill: true, tension: 0.3 }],
      },
      options: { responsive: true, scales: scales, plugins: { legend: { labels: { color: textCol } } } },
    }));

    var byOwner = {};
    wonDeals.forEach(function (d) {
      var n = userName(db, d.owner_id);
      byOwner[n] = (byOwner[n] || 0) + Number(d.value || 0);
    });
    var topReps = Object.keys(byOwner).sort(function (a, b) { return byOwner[b] - byOwner[a]; }).slice(0, 5);
    activeCharts.push(new window.Chart(document.getElementById("s-performers"), {
      type: "bar",
      data: {
        labels: topReps.length ? topReps : ["No won deals"],
        datasets: [{ label: "Revenue ($)", data: topReps.length ? topReps.map(function (r) { return byOwner[r]; }) : [0], backgroundColor: "#22c55e", borderRadius: 6 }],
      },
      options: { responsive: true, scales: scales, plugins: { legend: { labels: { color: textCol } } } },
    }));
  }

  function renderCustomers(root, db, user) {
    var active = db.customers.filter(function (c) {
      return !c.is_deleted && canAccessOwner(db, user, c.owner_id);
    });
    var filtered = active.filter(function (c) {
      var mq = !customerFilters.q ||
        (c.name + " " + c.email + " " + (c.company || "")).toLowerCase().indexOf(customerFilters.q.toLowerCase()) !== -1;
      var mc = !customerFilters.city || (c.city || "").toLowerCase().indexOf(customerFilters.city.toLowerCase()) !== -1;
      return mq && mc;
    });
    filtered = mergeSort(filtered, function (c) { return (c[customerFilters.sortBy] || "").toLowerCase(); }, false);

    root.innerHTML =
      '<section class="card">' +
        '<div class="card-header"><h2 class="card-title">Add Customer</h2>' +
          '<div style="display:flex;gap:0.4rem;">' +
            '<button type="button" id="undo-cust-btn" class="btn btn-secondary btn-sm">Undo Last Delete</button>' +
            '<button type="button" id="export-cust-btn" class="btn btn-secondary btn-sm">Export CSV</button>' +
          "</div>" +
        "</div>" +
        '<form id="add-customer-form" style="display:grid;grid-template-columns:repeat(auto-fit,minmax(150px,1fr));gap:0.6rem;align-items:end;">' +
          '<div><label class="form-label">Name *</label><input class="form-control" name="name" required /></div>' +
          '<div><label class="form-label">Email *</label><input class="form-control" name="email" type="email" required /></div>' +
          '<div><label class="form-label">Phone</label><input class="form-control" name="phone" /></div>' +
          '<div><label class="form-label">Company</label><input class="form-control" name="company" /></div>' +
          '<div><label class="form-label">City</label><input class="form-control" name="city" /></div>' +
          '<button type="submit" class="btn btn-primary">+ Add</button>' +
        "</form>" +
      "</section>" +
      '<section class="card">' +
        '<div class="card-header"><h2 class="card-title">Customer Directory (' + filtered.length + ")</h2>" +
          '<div style="display:flex;gap:0.5rem;flex-wrap:wrap;">' +
            '<div class="autocomplete-wrap">' +
              '<input id="cust-q" class="form-control" placeholder="Search (Trie autocomplete)..." value="' + escapeHtml(customerFilters.q) + '" autocomplete="off" />' +
              '<ul id="cust-auto" class="autocomplete-list" hidden></ul>' +
            "</div>" +
            '<input id="cust-city" class="form-control" style="width:140px;" placeholder="Filter city" value="' + escapeHtml(customerFilters.city) + '" />' +
            '<select id="cust-sort" class="form-select" style="width:130px;">' +
              '<option value="name"' + (customerFilters.sortBy === "name" ? " selected" : "") + ">Sort: Name</option>" +
              '<option value="company"' + (customerFilters.sortBy === "company" ? " selected" : "") + ">Sort: Company</option>" +
              '<option value="city"' + (customerFilters.sortBy === "city" ? " selected" : "") + ">Sort: City</option>" +
            "</select>" +
          "</div>" +
        "</div>" +
        '<div class="table-wrap"><table class="table"><thead><tr><th>Name</th><th>Email</th><th>Phone</th><th>Company</th><th>City</th><th>Owner</th><th>Actions</th></tr></thead><tbody>' +
          (filtered.length
            ? filtered.map(function (c) {
                return "<tr>" +
                  '<td><button type="button" class="btn btn-secondary btn-sm view-cust-btn" data-id="' + c.id + '">' + escapeHtml(c.name) + "</button></td>" +
                  "<td>" + escapeHtml(c.email) + "</td>" +
                  "<td>" + escapeHtml(c.phone || "-") + "</td>" +
                  "<td>" + escapeHtml(c.company || "-") + "</td>" +
                  "<td>" + escapeHtml(c.city || "-") + "</td>" +
                  "<td>" + escapeHtml(userName(db, c.owner_id)) + "</td>" +
                  '<td><button type="button" class="btn btn-danger btn-sm del-cust-btn" data-id="' + c.id + '">Delete</button></td>' +
                "</tr>";
              }).join("")
            : '<tr><td colspan="7" class="empty-state">No customers match.</td></tr>') +
        "</tbody></table></div>" +
      "</section>";

    var trie = buildTrie(active);
    var qInput = document.getElementById("cust-q");
    var autoList = document.getElementById("cust-auto");

    qInput.addEventListener("input", function () {
      var val = qInput.value;
      customerFilters.q = val;
      var matches = searchTrie(trie, val, 6);
      autoList.innerHTML = "";
      if (!matches.length) {
        autoList.hidden = true;
      } else {
        matches.forEach(function (m) {
          var li = document.createElement("li");
          li.className = "autocomplete-item";
          li.textContent = m.company ? m.name + " (" + m.company + ")" : m.name;
          li.addEventListener("click", function () {
            customerFilters.q = m.name;
            renderApp();
          });
          autoList.appendChild(li);
        });
        autoList.hidden = false;
      }
    });
    qInput.addEventListener("keydown", function (e) {
      if (e.key === "Enter") { e.preventDefault(); renderApp(); }
    });
    document.getElementById("cust-city").addEventListener("change", function (e) {
      customerFilters.city = e.target.value;
      renderApp();
    });
    document.getElementById("cust-sort").addEventListener("change", function (e) {
      customerFilters.sortBy = e.target.value;
      renderApp();
    });

    document.getElementById("add-customer-form").addEventListener("submit", function (e) {
      e.preventDefault();
      var fd = new FormData(e.target);
      var email = String(fd.get("email") || "").trim().toLowerCase();
      var phone = String(fd.get("phone") || "").trim();
      var normPhone = phone.replace(/\D/g, "");
      var emailSet = new Set(db.customers.filter(function (c) { return !c.is_deleted; }).map(function (c) { return c.email.toLowerCase(); }));
      var phoneSet = new Set(db.customers.filter(function (c) { return !c.is_deleted && c.phone; }).map(function (c) { return c.phone.replace(/\D/g, ""); }));
      if (emailSet.has(email)) { showToast("Duplicate customer email detected.", "error", "409 Conflict"); return; }
      if (normPhone && phoneSet.has(normPhone)) { showToast("Duplicate customer phone detected.", "error", "409 Conflict"); return; }

      var rec = {
        id: nextId(db),
        name: String(fd.get("name") || "").trim(),
        email: email,
        phone: phone,
        company: String(fd.get("company") || "").trim(),
        city: String(fd.get("city") || "").trim(),
        owner_id: user.id,
        is_deleted: false,
        created_at: new Date().toISOString(),
      };
      db.customers.unshift(rec);
      addAudit(db, user, "CREATE", "Customer", rec.id, null, rec);
      saveDb(db);
      showToast("Customer added.", "success", "Saved");
      renderApp();
    });

    root.querySelectorAll(".del-cust-btn").forEach(function (btn) {
      btn.addEventListener("click", function () {
        var cid = Number(btn.getAttribute("data-id"));
        var c = db.customers.find(function (x) { return x.id === cid; });
        if (!c) return;
        c.is_deleted = true;
        undoStack.push({ type: "customer_delete", id: cid });
        addAudit(db, user, "DELETE", "Customer", cid, { is_deleted: false }, { is_deleted: true });
        saveDb(db);
        showToast("Soft-deleted " + c.name, "info", "Deleted");
        renderApp();
      });
    });

    root.querySelectorAll(".view-cust-btn").forEach(function (btn) {
      btn.addEventListener("click", function () {
        selectedCustomerId = Number(btn.getAttribute("data-id"));
        activeRoute = "customerDetail";
        renderApp();
      });
    });

    document.getElementById("undo-cust-btn").addEventListener("click", function () { executeUndo(db, user); });
    document.getElementById("export-cust-btn").addEventListener("click", function () { downloadCsv(db, user, "customers"); });
  }

  function renderCustomerDetail(root, db, user) {
    var c = db.customers.find(function (x) { return x.id === selectedCustomerId && !x.is_deleted; });
    if (!c) { activeRoute = "customers"; renderApp(); return; }
    var acts = db.activities.filter(function (a) { return a.customer_id === c.id; });
    root.innerHTML =
      '<div style="margin-bottom:1rem;"><button type="button" id="back-cust-btn" class="btn btn-secondary btn-sm">&larr; Back to Customers</button></div>' +
      '<div class="grid-2">' +
        '<section class="card"><div class="card-header"><h2 class="card-title">' + escapeHtml(c.name) + "</h2></div>" +
          "<p><strong>Email:</strong> " + escapeHtml(c.email) + "</p>" +
          "<p><strong>Phone:</strong> " + escapeHtml(c.phone || "-") + "</p>" +
          "<p><strong>Company:</strong> " + escapeHtml(c.company || "-") + "</p>" +
          "<p><strong>City:</strong> " + escapeHtml(c.city || "-") + "</p>" +
          "<p><strong>Owner:</strong> " + escapeHtml(userName(db, c.owner_id)) + "</p>" +
        "</section>" +
        '<section class="card"><div class="card-header"><h2 class="card-title">Log Activity</h2></div>' +
          '<form id="cust-act-form">' +
            '<div class="form-group"><label class="form-label">Type</label><select class="form-select" name="activity_type"><option value="call">Call</option><option value="meeting">Meeting</option><option value="email">Email</option><option value="note">Note</option></select></div>' +
            '<div class="form-group"><label class="form-label">Subject *</label><input class="form-control" name="subject" required /></div>' +
            '<div class="form-group"><label class="form-label">Notes</label><textarea class="form-control" name="description" rows="2"></textarea></div>' +
            '<button type="submit" class="btn btn-primary">Add Activity</button>' +
          "</form>" +
        "</section>" +
      "</div>" +
      '<section class="card"><div class="card-header"><h2 class="card-title">Activity Timeline</h2></div>' +
        (acts.length ? acts.map(function (a) {
          return '<div style="border-left:3px solid var(--primary);padding-left:0.8rem;margin-bottom:0.8rem;">' +
            '<span class="badge badge-info">' + escapeHtml(a.activity_type.toUpperCase()) + "</span> " +
            "<strong>" + escapeHtml(a.subject) + "</strong>" +
            '<div style="color:var(--text-muted);font-size:0.85rem;">' + escapeHtml(a.description || "") + "</div></div>";
        }).join("") : '<p class="empty-state">No activities yet.</p>') +
      "</section>";

    document.getElementById("back-cust-btn").addEventListener("click", function () {
      activeRoute = "customers";
      renderApp();
    });
    document.getElementById("cust-act-form").addEventListener("submit", function (e) {
      e.preventDefault();
      var fd = new FormData(e.target);
      db.activities.unshift({
        id: nextId(db),
        customer_id: c.id,
        user_id: user.id,
        activity_type: String(fd.get("activity_type")),
        subject: String(fd.get("subject")),
        description: String(fd.get("description") || ""),
        occurred_at: new Date().toISOString(),
      });
      saveDb(db);
      showToast("Activity logged.", "success");
      renderApp();
    });
  }

  function renderLeads(root, db, user) {
    var visibleCusts = db.customers.filter(function (c) { return !c.is_deleted && canAccessOwner(db, user, c.owner_id); });
    var leads = db.leads.filter(function (l) { return canAccessOwner(db, user, l.assigned_to); });

    root.innerHTML =
      '<section class="card">' +
        '<div class="card-header"><h2 class="card-title">Add Lead</h2>' +
          '<button type="button" id="undo-lead-btn" class="btn btn-secondary btn-sm">Undo Last Stage Change</button>' +
        "</div>" +
        '<form id="add-lead-form" style="display:grid;grid-template-columns:repeat(auto-fit,minmax(150px,1fr));gap:0.6rem;align-items:end;">' +
          '<div><label class="form-label">Title *</label><input class="form-control" name="title" required /></div>' +
          '<div><label class="form-label">Customer *</label><select class="form-select" name="customer_id" required>' +
            visibleCusts.map(function (c) { return '<option value="' + c.id + '">' + escapeHtml(c.name) + "</option>"; }).join("") +
          "</select></div>" +
          '<div><label class="form-label">Est. Value ($)</label><input class="form-control" name="estimated_value" type="number" min="0" value="10000" /></div>' +
          '<div><label class="form-label">Source</label><input class="form-control" name="source" placeholder="Website..." /></div>' +
          '<button type="submit" class="btn btn-primary">+ Add Lead</button>' +
        "</form>" +
      "</section>" +
      '<div id="kanban-board" class="kanban-board">' +
        LEAD_STAGES.map(function (stage) {
          var cards = leads.filter(function (l) { return l.stage === stage; });
          return '<div class="kanban-col" data-stage="' + stage + '">' +
            '<div style="display:flex;justify-content:space-between;margin-bottom:0.65rem;"><strong>' + stage + '</strong><span class="badge badge-primary">' + cards.length + "</span></div>" +
            cards.map(function (l) {
              return '<article class="kanban-card" draggable="true" data-lead-id="' + l.id + '">' +
                '<div style="font-weight:600;">' + escapeHtml(l.title) + "</div>" +
                '<div style="font-size:0.84rem;color:var(--text-muted);">' + escapeHtml(customerName(db, l.customer_id)) + "</div>" +
                '<div style="display:flex;justify-content:space-between;margin-top:0.45rem;font-size:0.8rem;">' +
                  "<span>$" + Number(l.estimated_value || 0).toLocaleString() + "</span>" +
                  "<span>" + escapeHtml(userName(db, l.assigned_to)) + "</span>" +
                "</div></article>";
            }).join("") +
          "</div>";
        }).join("") +
      "</div>";

    document.getElementById("add-lead-form").addEventListener("submit", function (e) {
      e.preventDefault();
      var fd = new FormData(e.target);
      var lead = {
        id: nextId(db),
        title: String(fd.get("title")),
        customer_id: Number(fd.get("customer_id")),
        assigned_to: user.id,
        stage: "New",
        estimated_value: Number(fd.get("estimated_value") || 0),
        source: String(fd.get("source") || ""),
      };
      db.leads.unshift(lead);
      pushNotification(db, user.id, "Lead Assigned", "Lead '" + lead.title + "' was assigned to you.", "lead_assigned");
      addAudit(db, user, "CREATE", "Lead", lead.id, null, lead);
      saveDb(db);
      showToast("Lead added.", "success");
      renderApp();
    });

    var draggedId = null;
    root.querySelectorAll(".kanban-card").forEach(function (card) {
      card.addEventListener("dragstart", function () { draggedId = Number(card.getAttribute("data-lead-id")); });
    });
    root.querySelectorAll(".kanban-col").forEach(function (col) {
      col.addEventListener("dragover", function (e) { e.preventDefault(); col.classList.add("drag-over"); });
      col.addEventListener("dragleave", function () { col.classList.remove("drag-over"); });
      col.addEventListener("drop", function (e) {
        e.preventDefault();
        col.classList.remove("drag-over");
        var target = col.getAttribute("data-stage");
        var lead = db.leads.find(function (x) { return x.id === draggedId; });
        if (!lead || lead.stage === target) return;
        var allowed = ALLOWED_TRANSITIONS[lead.stage] || [];
        if (allowed.indexOf(target) === -1) {
          showToast("Invalid transition: " + lead.stage + " -> " + target + ". Allowed: " + allowed.join(", "), "error", "State Machine");
          return;
        }
        var prev = lead.stage;
        lead.stage = target;
        undoStack.push({ type: "lead_stage", id: lead.id, prevStage: prev });
        addAudit(db, user, "STAGE_CHANGE", "Lead", lead.id, { stage: prev }, { stage: target });
        saveDb(db);
        showToast("Moved to " + target, "success", "Pipeline Updated");
        renderApp();
      });
    });

    document.getElementById("undo-lead-btn").addEventListener("click", function () { executeUndo(db, user); });
  }

  function renderDeals(root, db, user) {
    var visibleCusts = db.customers.filter(function (c) { return !c.is_deleted && canAccessOwner(db, user, c.owner_id); });
    var deals = db.deals.filter(function (d) {
      return canAccessOwner(db, user, d.owner_id) && (!dealSort.status || d.status === dealSort.status);
    });
    var sortFn = dealSort.algo === "quick" ? quickSort : mergeSort;
    deals = sortFn(deals, function (d) { return Number(d.value || 0); }, dealSort.dir === "desc");

    root.innerHTML =
      '<section class="card"><div class="card-header"><h2 class="card-title">Create Deal</h2></div>' +
        '<form id="add-deal-form" style="display:grid;grid-template-columns:repeat(auto-fit,minmax(140px,1fr));gap:0.6rem;align-items:end;">' +
          '<div><label class="form-label">Title *</label><input class="form-control" name="title" required /></div>' +
          '<div><label class="form-label">Customer *</label><select class="form-select" name="customer_id" required>' +
            visibleCusts.map(function (c) { return '<option value="' + c.id + '">' + escapeHtml(c.name) + "</option>"; }).join("") +
          "</select></div>" +
          '<div><label class="form-label">Value ($) *</label><input class="form-control" name="value" type="number" min="0" required /></div>' +
          '<div><label class="form-label">Probability (%)</label><input class="form-control" name="probability" type="number" min="0" max="100" value="50" /></div>' +
          '<button type="submit" class="btn btn-primary">+ Add Deal</button>' +
        "</form>" +
      "</section>" +
      '<section class="card"><div class="card-header"><h2 class="card-title">Deals (' + deals.length + ')</h2>' +
        '<div style="display:flex;gap:0.4rem;">' +
          '<select id="deal-algo" class="form-select" style="width:140px;"><option value="merge"' + (dealSort.algo === "merge" ? " selected" : "") + '>Merge Sort</option><option value="quick"' + (dealSort.algo === "quick" ? " selected" : "") + ">Quick Sort</option></select>" +
          '<select id="deal-dir" class="form-select" style="width:130px;"><option value="desc"' + (dealSort.dir === "desc" ? " selected" : "") + '>Value High-Low</option><option value="asc"' + (dealSort.dir === "asc" ? " selected" : "") + ">Value Low-High</option></select>' +
        "</div></div>" +
        '<div class="table-wrap"><table class="table"><thead><tr><th>Title</th><th>Customer</th><th>Value</th><th>Prob.</th><th>Status</th><th>Owner</th><th>Actions</th></tr></thead><tbody>' +
          deals.map(function (d) {
            var cls = d.status === "Won" ? "badge-success" : (d.status === "Lost" ? "badge-danger" : "badge-primary");
            return "<tr><td><strong>" + escapeHtml(d.title) + "</strong></td>" +
              "<td>" + escapeHtml(customerName(db, d.customer_id)) + "</td>" +
              "<td>$" + Number(d.value || 0).toLocaleString() + "</td>" +
              "<td>" + d.probability + "%</td>" +
              '<td><span class="badge ' + cls + '">' + escapeHtml(d.status) + "</span></td>" +
              "<td>" + escapeHtml(userName(db, d.owner_id)) + "</td>" +
              '<td style="display:flex;gap:0.35rem;">' +
                '<button type="button" class="btn btn-secondary btn-sm deal-status-btn" data-id="' + d.id + '" data-status="Won">Won</button>' +
                '<button type="button" class="btn btn-secondary btn-sm deal-status-btn" data-id="' + d.id + '" data-status="Lost">Lost</button>' +
              "</td></tr>";
          }).join("") +
        "</tbody></table></div></section>";

    document.getElementById("deal-algo").addEventListener("change", function (e) { dealSort.algo = e.target.value; renderApp(); });
    document.getElementById("deal-dir").addEventListener("change", function (e) { dealSort.dir = e.target.value; renderApp(); });
    document.getElementById("add-deal-form").addEventListener("submit", function (e) {
      e.preventDefault();
      var fd = new FormData(e.target);
      var deal = {
        id: nextId(db),
        title: String(fd.get("title")),
        customer_id: Number(fd.get("customer_id")),
        owner_id: user.id,
        value: Number(fd.get("value") || 0),
        currency: "USD",
        probability: Number(fd.get("probability") || 50),
        status: "Open",
        closed_at: null,
      };
      db.deals.unshift(deal);
      addAudit(db, user, "CREATE", "Deal", deal.id, null, deal);
      saveDb(db);
      showToast("Deal created.", "success");
      renderApp();
    });
    root.querySelectorAll(".deal-status-btn").forEach(function (btn) {
      btn.addEventListener("click", function () {
        var did = Number(btn.getAttribute("data-id"));
        var st = btn.getAttribute("data-status");
        var deal = db.deals.find(function (x) { return x.id === did; });
        if (!deal) return;
        var prev = deal.status;
        deal.status = st;
        deal.closed_at = new Date().toISOString();
        if (st === "Won") {
          deal.probability = 100;
          pushNotification(db, user.id, "Deal Won!", "Deal '" + deal.title + "' ($" + deal.value + ") is Won!", "deal_won");
          showToast("Deal '" + deal.title + "' marked Won!", "success", "Deal Won");
        }
        addAudit(db, user, "UPDATE", "Deal", deal.id, { status: prev }, { status: st });
        saveDb(db);
        renderApp();
      });
    });
  }

  function renderActivities(root, db, user) {
    var visibleCusts = db.customers.filter(function (c) { return !c.is_deleted && canAccessOwner(db, user, c.owner_id); });
    root.innerHTML =
      '<div class="grid-2" style="grid-template-columns:1fr 2fr;">' +
        '<section class="card"><div class="card-header"><h2 class="card-title">Log Activity</h2></div>' +
          '<form id="global-act-form">' +
            '<div class="form-group"><label class="form-label">Customer</label><select class="form-select" name="customer_id">' +
              visibleCusts.map(function (c) { return '<option value="' + c.id + '">' + escapeHtml(c.name) + "</option>"; }).join("") +
            "</select></div>" +
            '<div class="form-group"><label class="form-label">Type</label><select class="form-select" name="activity_type"><option value="call">Call</option><option value="meeting">Meeting</option><option value="email">Email</option><option value="note">Note</option></select></div>' +
            '<div class="form-group"><label class="form-label">Subject *</label><input class="form-control" name="subject" required /></div>' +
            '<div class="form-group"><label class="form-label">Description</label><textarea class="form-control" name="description" rows="3"></textarea></div>' +
            '<button type="submit" class="btn btn-primary" style="width:100%;">Log Activity</button>' +
          "</form></section>" +
        '<section class="card"><div class="card-header"><h2 class="card-title">Timeline</h2></div>' +
          db.activities.map(function (a) {
            return '<div style="border-left:3px solid var(--primary);padding-left:0.8rem;margin-bottom:0.9rem;">' +
              '<span class="badge badge-info">' + escapeHtml(a.activity_type.toUpperCase()) + "</span> " +
              "<strong>" + escapeHtml(a.subject) + "</strong> &mdash; " + escapeHtml(customerName(db, a.customer_id)) +
              '<div style="color:var(--text-muted);font-size:0.85rem;">' + escapeHtml(a.description || "") + "</div></div>";
          }).join("") +
        "</section></div>";

    document.getElementById("global-act-form").addEventListener("submit", function (e) {
      e.preventDefault();
      var fd = new FormData(e.target);
      db.activities.unshift({
        id: nextId(db),
        customer_id: Number(fd.get("customer_id")),
        user_id: user.id,
        activity_type: String(fd.get("activity_type")),
        subject: String(fd.get("subject")),
        description: String(fd.get("description") || ""),
        occurred_at: new Date().toISOString(),
      });
      saveDb(db);
      showToast("Activity logged.", "success");
      renderApp();
    });
  }

  function renderTasks(root, db, user) {
    var tasks = db.tasks.filter(function (t) { return canAccessOwner(db, user, t.assigned_to); });
    root.innerHTML =
      '<section class="card"><div class="card-header"><h2 class="card-title">Create Task</h2></div>' +
        '<form id="add-task-form" style="display:grid;grid-template-columns:repeat(auto-fit,minmax(160px,1fr));gap:0.6rem;align-items:end;">' +
          '<div><label class="form-label">Title *</label><input class="form-control" name="title" required /></div>' +
          '<div><label class="form-label">Priority</label><select class="form-select" name="priority"><option value="low">Low</option><option value="medium" selected>Medium</option><option value="high">High</option><option value="urgent">Urgent</option></select></div>' +
          '<button type="submit" class="btn btn-primary">+ Add Task</button>' +
        "</form></section>" +
      '<section class="card"><div class="card-header"><h2 class="card-title">Task Queue (' + tasks.length + ")</h2></div>" +
        '<div class="table-wrap"><table class="table"><thead><tr><th>Title</th><th>Assignee</th><th>Priority</th><th>Status</th><th>Action</th></tr></thead><tbody>' +
          tasks.map(function (t) {
            return "<tr><td><strong>" + escapeHtml(t.title) + "</strong></td>" +
              "<td>" + escapeHtml(userName(db, t.assigned_to)) + "</td>" +
              '<td><span class="badge badge-warning">' + escapeHtml(t.priority) + "</span></td>" +
              '<td><span class="badge badge-primary">' + escapeHtml(t.status) + "</span></td>" +
              "<td>" + (t.status !== "completed" ? '<button type="button" class="btn btn-secondary btn-sm done-task-btn" data-id="' + t.id + '">Mark Done</button>' : "Done") + "</td></tr>";
          }).join("") +
        "</tbody></table></div></section>";

    document.getElementById("add-task-form").addEventListener("submit", function (e) {
      e.preventDefault();
      var fd = new FormData(e.target);
      db.tasks.unshift({
        id: nextId(db),
        title: String(fd.get("title")),
        assigned_to: user.id,
        due_date: new Date().toISOString(),
        priority: String(fd.get("priority")),
        status: "pending",
      });
      saveDb(db);
      showToast("Task added.", "success");
      renderApp();
    });
    root.querySelectorAll(".done-task-btn").forEach(function (btn) {
      btn.addEventListener("click", function () {
        var tid = Number(btn.getAttribute("data-id"));
        var t = db.tasks.find(function (x) { return x.id === tid; });
        if (t) t.status = "completed";
        saveDb(db);
        renderApp();
      });
    });
  }

  function renderNotifications(root, db, user) {
    var list = db.notifications.filter(function (n) { return n.user_id === user.id; });
    root.innerHTML =
      '<section class="card"><div class="card-header"><h2 class="card-title">Notifications</h2>' +
        '<button type="button" id="read-all-btn" class="btn btn-primary btn-sm">Mark All Read</button></div>' +
        (list.length ? list.map(function (n) {
          return '<div class="notification-row ' + (n.is_read ? "" : "notification-unread") + '">' +
            '<div><span class="badge badge-primary">' + escapeHtml(n.category) + "</span> <strong>" + escapeHtml(n.title) + "</strong>" +
            '<p style="margin:0.25rem 0 0;">' + escapeHtml(n.message) + "</p></div>" +
            (!n.is_read ? '<button type="button" class="btn btn-primary btn-sm read-one-btn" data-id="' + n.id + '">Mark Read</button>' : "") +
          "</div>";
        }).join("") : '<p class="empty-state">No notifications.</p>') +
      "</section>";

    document.getElementById("read-all-btn").addEventListener("click", function () {
      db.notifications.forEach(function (n) { if (n.user_id === user.id) n.is_read = true; });
      saveDb(db);
      renderApp();
    });
    root.querySelectorAll(".read-one-btn").forEach(function (btn) {
      btn.addEventListener("click", function () {
        var nid = Number(btn.getAttribute("data-id"));
        var n = db.notifications.find(function (x) { return x.id === nid; });
        if (n) n.is_read = true;
        saveDb(db);
        renderApp();
      });
    });
  }

  function downloadCsv(db, user, entity) {
    var rows = [];
    if (entity === "customers") {
      rows.push(["ID", "Name", "Email", "Phone", "Company", "City"]);
      db.customers.filter(function (c) { return !c.is_deleted && canAccessOwner(db, user, c.owner_id); }).forEach(function (c) {
        rows.push([c.id, c.name, c.email, c.phone || "", c.company || "", c.city || ""]);
      });
    } else if (entity === "deals") {
      rows.push(["ID", "Title", "Value", "Status", "Probability"]);
      db.deals.filter(function (d) { return canAccessOwner(db, user, d.owner_id); }).forEach(function (d) {
        rows.push([d.id, d.title, d.value, d.status, d.probability]);
      });
    } else {
      rows.push(["ID", "Customer", "Type", "Subject"]);
      db.activities.forEach(function (a) {
        rows.push([a.id, customerName(db, a.customer_id), a.activity_type, a.subject]);
      });
    }
    var csv = rows.map(function (r) {
      return r.map(function (cell) { return '"' + String(cell).replace(/"/g, '""') + '"'; }).join(",");
    }).join("\n");
    var blob = new Blob([csv], { type: "text/csv;charset=utf-8;" });
    var link = document.createElement("a");
    link.href = URL.createObjectURL(blob);
    link.download = entity + "_report.csv";
    link.click();
  }

  function renderReports(root, db, user) {
    root.innerHTML =
      '<div class="grid-3">' +
        '<section class="card"><h2 class="card-title">Customers CSV</h2><p style="color:var(--text-muted);">Export active customers visible to your role.</p><button type="button" class="btn btn-primary btn-sm dl-rep" data-ent="customers">Download CSV</button></section>' +
        '<section class="card"><h2 class="card-title">Deals CSV</h2><p style="color:var(--text-muted);">Export deal values, probabilities, and statuses.</p><button type="button" class="btn btn-primary btn-sm dl-rep" data-ent="deals">Download CSV</button></section>' +
        '<section class="card"><h2 class="card-title">Activities CSV</h2><p style="color:var(--text-muted);">Export calls, meetings, emails, and notes.</p><button type="button" class="btn btn-primary btn-sm dl-rep" data-ent="activities">Download CSV</button></section>' +
      "</div>";
    root.querySelectorAll(".dl-rep").forEach(function (btn) {
      btn.addEventListener("click", function () {
        downloadCsv(db, user, btn.getAttribute("data-ent"));
      });
    });
  }

  function renderUsers(root, db, user) {
    if (user.role !== "admin") { activeRoute = "dashboard"; renderApp(); return; }
    root.innerHTML =
      '<section class="card"><div class="card-header"><h2 class="card-title">Team Users (' + db.users.length + ")</h2></div>" +
        '<div class="table-wrap"><table class="table"><thead><tr><th>Name</th><th>Email</th><th>Role</th><th>Status</th></tr></thead><tbody>' +
          db.users.map(function (u) {
            return "<tr><td><strong>" + escapeHtml(u.name) + "</strong></td><td>" + escapeHtml(u.email) + '</td><td><span class="badge badge-primary">' + escapeHtml(u.role) + '</span></td><td><span class="badge badge-success">Active</span></td></tr>';
          }).join("") +
        "</tbody></table></div></section>";
  }

  function renderAudit(root, db, user) {
    if (user.role !== "admin") { activeRoute = "dashboard"; renderApp(); return; }
    root.innerHTML =
      '<section class="card"><div class="card-header"><h2 class="card-title">Audit Log (' + db.audit_logs.length + ")</h2></div>" +
        '<div class="table-wrap"><table class="table"><thead><tr><th>Time</th><th>Actor</th><th>Action</th><th>Entity</th><th>Before</th><th>After</th></tr></thead><tbody>' +
          db.audit_logs.slice(0, 40).map(function (e) {
            return "<tr><td>" + escapeHtml((e.created_at || "").slice(0, 19).replace("T", " ")) + "</td>" +
              "<td>" + escapeHtml(userName(db, e.user_id)) + "</td>" +
              '<td><span class="badge badge-primary">' + escapeHtml(e.action) + "</span></td>" +
              "<td>" + escapeHtml(e.entity_type) + " #" + e.entity_id + "</td>" +
              "<td><code>" + escapeHtml(JSON.stringify(e.before_data)) + "</code></td>" +
              "<td><code>" + escapeHtml(JSON.stringify(e.after_data)) + "</code></td></tr>";
          }).join("") +
        "</tbody></table></div></section>";
  }

  function renderProfile(root, db, user) {
    root.innerHTML =
      '<section class="card" style="max-width:480px;"><div class="card-header"><h2 class="card-title">My Profile</h2><span class="badge badge-primary">' + escapeHtml(user.role) + "</span></div>" +
        '<form id="profile-form"><div class="form-group"><label class="form-label">Full Name</label><input class="form-control" name="name" value="' + escapeHtml(user.name) + '" required /></div>' +
        '<div class="form-group"><label class="form-label">Email</label><input class="form-control" value="' + escapeHtml(user.email) + '" disabled /></div>' +
        '<button type="submit" class="btn btn-primary">Save Profile</button></form></section>';
    document.getElementById("profile-form").addEventListener("submit", function (e) {
      e.preventDefault();
      var fd = new FormData(e.target);
      user.name = String(fd.get("name"));
      saveDb(db);
      showToast("Profile updated.", "success");
      renderApp();
    });
  }

  function executeUndo(db, user) {
    var action = undoStack.pop();
    if (!action) { showToast("Nothing to undo.", "warning"); return; }
    if (action.type === "customer_delete") {
      var c = db.customers.find(function (x) { return x.id === action.id; });
      if (c) c.is_deleted = false;
      addAudit(db, user, "RESTORE", "Customer", action.id, { is_deleted: true }, { is_deleted: false });
      saveDb(db);
      showToast("Restored customer.", "success", "Undo");
      renderApp();
    } else if (action.type === "lead_stage") {
      var l = db.leads.find(function (x) { return x.id === action.id; });
      if (l) l.stage = action.prevStage;
      saveDb(db);
      showToast("Reverted lead to " + action.prevStage, "success", "Undo");
      renderApp();
    }
  }

  // --- Bootstrap Event Listeners ---
  document.addEventListener("DOMContentLoaded", function () {
    document.getElementById("login-form").addEventListener("submit", function (e) {
      e.preventDefault();
      var db = loadDb();
      var email = document.getElementById("login-email").value.trim().toLowerCase();
      var pass = document.getElementById("login-password").value;
      var found = db.users.find(function (u) { return u.email === email && u.password === pass; });
      if (!found) { showToast("Invalid credentials.", "error", "Login Failed"); return; }
      storageSet(SESSION_KEY, String(found.id));
      activeRoute = "dashboard";
      renderApp();
    });

    document.querySelectorAll("[data-quick-login]").forEach(function (btn) {
      btn.addEventListener("click", function () {
        var db = loadDb();
        var email = btn.getAttribute("data-quick-login");
        var found = db.users.find(function (u) { return u.email === email; });
        if (found) {
          storageSet(SESSION_KEY, String(found.id));
          activeRoute = "dashboard";
          renderApp();
        }
      });
    });

    document.querySelectorAll("[data-route]").forEach(function (btn) {
      btn.addEventListener("click", function () {
        activeRoute = btn.getAttribute("data-route");
        document.getElementById("sidebar").classList.remove("open");
        renderApp();
      });
    });

    document.getElementById("bell-nav-btn").addEventListener("click", function () {
      activeRoute = "notifications";
      renderApp();
    });

    document.getElementById("logout-btn").addEventListener("click", function () {
      storageRemove(SESSION_KEY);
      renderApp();
    });

    document.getElementById("reset-demo-btn").addEventListener("click", function () {
      var seeded = createSeedDb();
      saveDb(seeded);
      showToast("Demo data reset.", "info");
      renderApp();
    });

    document.getElementById("sidebar-toggle").addEventListener("click", function () {
      document.getElementById("sidebar").classList.toggle("open");
    });

    window.addEventListener("crm:themechange", function () {
      if (activeRoute === "dashboard") renderApp();
    });

    renderApp();
  });
})();
