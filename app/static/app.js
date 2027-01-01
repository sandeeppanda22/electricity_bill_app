// Electricity Bill Splitter — screen logic. All maths is done by the server (/api/calculate).
function blankUser(name = "") {
  return { name, prev_reading: null, curr_reading: null };
}

function thisMonth() {
  const d = new Date();
  return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}`;
}

function nextMonth(ym) {
  const [y, m] = ym.split("-").map(Number);
  return m === 12 ? `${y + 1}-01` : `${y}-${String(m + 1).padStart(2, "0")}`;
}

async function api(method, url, body) {
  const res = await fetch(url, {
    method,
    headers: { "Content-Type": "application/json" },
    body: body ? JSON.stringify(body) : undefined,
  });
  const data = await res.json().catch(() => null);
  if (!res.ok) {
    const d = data?.detail;
    const msg = Array.isArray(d) ? d.map((e) => e.msg.replace(/^Value error, /, "")).join("; ") : d;
    throw new Error(msg || `Request failed (${res.status})`);
  }
  return data;
}

function billApp() {
  return {
    form: {
      bill_month: thisMonth(),
      total_amount: null,
      main_units: null,
      water_amount: null,
      water_split: null,
      rate_decimals: 1,
      users: [blankUser(), blankUser(), blankUser()],
    },
    result: null,
    files: {},            // ready-made pictures, one per person plus "all"
    imagesReady: false,   // share buttons stay disabled until the pictures are ready
    canShareFiles: false,
    prepRun: 0,
    tab: "bill",
    phonepeNo: localStorage.getItem("phonepe_no") || localStorage.getItem("consumer_no") || "",
    history: [],
    error: "",
    message: "",

    // On every page load: fill names and previous readings from the last saved month.
    async init() {
      await this.loadHistory();
      await this.newMonthFromLast(true);
    },

    units(u) {
      const n = Number(u.curr_reading) - Number(u.prev_reading);
      return u.curr_reading != null && u.prev_reading != null && !isNaN(n) ? n : "";
    },

    // History tab helpers
    async showHistory() {
      this.tab = "history";
      await this.loadHistory();  // always fresh from the database
    },

    // "2026-10" -> "Oct 2026"
    monthName(ym) {
      const [y, m] = ym.split("-");
      return `${MONTHS[parseInt(m, 10) - 1]} ${y}`;
    },

    // Every person who appears in any saved month, in first-seen order (oldest month first).
    historyNames() {
      const names = [];
      [...this.history].reverse().forEach((h) => h.users.forEach((u) => {
        if (!names.includes(u.name)) names.push(u.name);
      }));
      return names;
    },

    userTotal(h, name) {
      const u = h.users.find((x) => x.name === name);
      return u ? "₹" + u.total_amount : "–";
    },

    // "2026-10" -> "10-2026"
    monthLabel(ym) {
      if (!ym) return "";
      const [y, m] = ym.split("-");
      return `${m}-${y}`;
    },

    setCount(n) {
      n = Math.max(1, Math.min(50, parseInt(n) || 1));
      while (this.form.users.length < n) this.form.users.push(blankUser());
      this.form.users.length = n;
    },

    payload() {
      const f = this.form;
      return {
        bill_month: f.bill_month,
        total_amount: f.total_amount,
        main_units: f.main_units,
        rate_decimals: f.rate_decimals,
        water_amount: f.water_amount || 0,
        water_split: f.water_split || 0,
        users: f.users.map((u) => ({ ...u, name: (u.name || "").trim() })),
      };
    },

    async run(fn) {
      this.error = "";
      this.message = "";
      try {
        await fn();
      } catch (e) {
        this.error = e.message;
      }
    },

    // Every calculation is saved to the database. Saving the same month again replaces it.
    // The result is shown first, so a database problem never hides the numbers.
    calculate() {
      return this.run(async () => {
        this.result = await api("POST", "/api/calculate", this.payload());
        this.prepareImages();  // no await: the pictures finish in the background
        try {
          await api("POST", "/api/bills", this.payload());
          this.message = `Calculated and saved ${this.monthLabel(this.form.bill_month)}.`;
          await this.loadHistory();
        } catch (e) {
          this.error = `Calculated, but NOT saved: ${e.message}`;
        }
      });
    },

    savePhonepeNo() {
      localStorage.setItem("phonepe_no", this.phonepeNo.trim());
      this.prepareImages();  // the number is printed on the picture, so make it again
    },

    async loadHistory() {
      try {
        this.history = await api("GET", "/api/history");
      } catch (e) {
        this.history = [];
      }
    },

    fillFrom(bill) {
      this.form.bill_month = bill.month;
      this.form.total_amount = Number(bill.total_amount);
      this.form.main_units = Number(bill.main_units);
      this.form.water_amount = Number(bill.water_amount) || null;
      this.form.water_split = bill.water_split || null;
      this.form.users = bill.users.map((u) => ({
        name: u.name,
        prev_reading: Number(u.prev_reading),
        curr_reading: Number(u.curr_reading),
      }));
    },

    open(id) {
      return this.run(async () => {
        this.fillFrom(await api("GET", `/api/bills/${id}`));
        this.result = await api("POST", "/api/calculate", this.payload());  // show only, already saved
        this.prepareImages();
        this.tab = "bill";
      });
    },

    // Same names; last month's current reading becomes this month's previous reading.
    newMonthFromLast(silent = false) {
      return this.run(async () => {
        const last = await api("GET", "/api/bills/latest");
        if (!last) {
          if (silent) return;  // first ever use: nothing saved yet, keep the blank form
          throw new Error("No saved month yet.");
        }
        this.form.bill_month = nextMonth(last.month);
        this.form.total_amount = null;
        this.form.main_units = null;
        this.form.water_amount = Number(last.water_amount) || null;
        this.form.water_split = last.water_split || null;
        this.form.users = last.users.map((u) => ({
          name: u.name, prev_reading: Number(u.curr_reading), curr_reading: null,
        }));
        this.result = null;
      });
    },

    remove(id) {
      if (!confirm("Delete this saved month?")) return;
      return this.run(async () => {
        await api("DELETE", `/api/bills/${id}`);
        await this.loadHistory();
      });
    },

    // Sharing a picture: browsers only allow the share menu / a new tab / copying DURING the click,
    // and opening a tab uses up that permission. So the pictures are made ahead of time after each
    // calculation, the buttons stay disabled until they are ready, and the click does nothing slow.
    //  - phone (or any browser that can share files): the share sheet opens; pick WhatsApp
    //  - computer: the picture is copied and WhatsApp Web opens; paste into the chat
    //  - if copying is blocked: the picture is downloaded so you can attach it
    async prepareImages() {
      const run = ++this.prepRun;  // if a newer calculation starts, drop this older run
      this.imagesReady = false;
      this.files = {};
      if (!this.result) return;
      const r = this.result;
      const files = {};
      for (const k of [null, ...r.users.map((u) => u.name)]) {
        const blob = await renderSheetImage(makeSheet(r, k, this.phonepeNo));
        files[k || "all"] = new File([blob], `bill-${r.bill_month}${k ? "-" + k : ""}.png`, { type: "image/png" });
      }
      if (run !== this.prepRun) return;
      this.files = files;
      this.canShareFiles = !!(navigator.canShare && navigator.canShare({ files: [files.all] }));
      this.imagesReady = true;
    },

    // `only` = one person's name, otherwise the whole sheet. Must stay free of slow work before the first action.
    async shareImage(only) {
      if (!this.imagesReady) return;
      this.error = "";
      this.message = "";
      const file = this.files[only || "all"];

      if (this.canShareFiles) {
        try {
          await navigator.share({ files: [file], title: "Electricity bill" });
        } catch (e) {
          if (e.name !== "AbortError") this.error = e.message;  // AbortError = you closed the share sheet
        }
        return;
      }

      const win = window.open("", "_blank");   // open the tab now, inside the click
      const openWhatsApp = () => {
        if (win && !win.closed) win.location.href = "https://web.whatsapp.com/";
        else window.open("https://web.whatsapp.com/", "_blank");
      };
      try {
        await navigator.clipboard.write([new ClipboardItem({ "image/png": file })]);
        openWhatsApp();
        this.message = "Picture copied and WhatsApp Web opened. Pick the chat, click the message box, then press Cmd+V and Send.";
      } catch (e) {
        this.download(file, file.name);
        openWhatsApp();
        this.message = "Picture downloaded and WhatsApp Web opened. Pick the chat and attach the downloaded file.";
      }
    },

    // Always copy and open WhatsApp Web, skipping the Mac share menu (which has no WhatsApp on a Mac without the app).
    async copyAndOpenWhatsApp(only) {
      if (!this.imagesReady) return;
      this.error = "";
      this.message = "";
      const file = this.files[only || "all"];
      const win = window.open("", "_blank");   // open the tab now, inside the click
      const openWhatsApp = () => {
        if (win && !win.closed) win.location.href = "https://web.whatsapp.com/";
        else window.open("https://web.whatsapp.com/", "_blank");
      };
      try {
        await navigator.clipboard.write([new ClipboardItem({ "image/png": file })]);
        openWhatsApp();
        this.message = "Picture copied and WhatsApp Web opened. Pick the chat, click the message box, then press Cmd+V and Send.";
      } catch (e) {
        this.download(file, file.name);
        openWhatsApp();
        this.message = "Picture downloaded and WhatsApp Web opened. Pick the chat and attach the downloaded file.";
      }
    },

    async downloadImage(only) {
      if (!this.imagesReady) return;
      this.download(this.files[only || "all"], this.files[only || "all"].name);
    },

    download(blob, name) {
      const a = document.createElement("a");
      a.href = URL.createObjectURL(blob);
      a.download = name;
      a.click();
      URL.revokeObjectURL(a.href);
    },

    copyText() {
      navigator.clipboard.writeText(sheetToText(makeSheet(this.result, null, this.phonepeNo)));
      this.message = "Text copied.";
    },
  };
}
