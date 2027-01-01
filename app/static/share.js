// Turns a calculated bill into (a) a "sheet" description, (b) plain text, (c) a picture.
// Layout follows the handwritten sheet: month, name, readings, working, total, then the rate working.
const MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];

// `only` = one person's name, otherwise everyone. `pay` = PhonePe number (optional, shown at the bottom).
function makeSheet(r, only, pay) {
  const hasWater = Number(r.water_amount) > 0;
  const [year, month] = r.bill_month.split("-");
  const blocks = r.users.filter((u) => !only || u.name === only).map((u) => {
    const lines = [
      `${u.curr_reading} - ${u.prev_reading} =`,
      `= ${u.units} x ${r.rate}`,
      `= ${u.energy_amount} + ${u.shared_amount}`,
    ];
    if (hasWater) {
      lines.push(`= ${Number(u.energy_amount) + Number(u.shared_amount)} + ${u.water_amount} (water bill)`);
    }
    return { name: u.name, lines, total: u.total_amount };
  });
  const footer = [
    `${r.total_amount} ÷ ${r.main_units} = ${r.rate}`,
    `${r.total_amount} - ${r.sum_energy} = ${r.leftover}`,
    `${r.leftover} ÷ ${r.users.length} = ${r.shared_each}`,
  ];
  if (hasWater) footer.push(`${r.water_amount} ÷ ${r.water_split} = ${r.water_each}`);
  return { title: `${MONTHS[parseInt(month, 10) - 1]} ${year}`, blocks, footer, pay: (pay || "").trim() };
}

function sheetToText(s) {
  const out = [s.title, ""];
  s.blocks.forEach((b) => out.push(b.name, ...b.lines, `= ${b.total}`, ""));
  out.push(...s.footer);
  if (s.pay) out.push("", `Pay via PhonePe: ${s.pay}`);
  return out.join("\n");
}

const NAVY = "#0f2a4a", BLUE = "#1d4ed8", TEAL = "#0f9d8a", INK = "#1e293b", GREY = "#64748b", PHONEPE = "#5f259f";
const FONT = '-apple-system, "Segoe UI", Roboto, Helvetica, sans-serif';

function pill(g, x, y, w, h, fill) {
  g.fillStyle = fill;
  g.beginPath();
  if (g.roundRect) g.roundRect(x, y, w, h, 8); else g.rect(x, y, w, h);
  g.fill();
}

// Draws the sheet on ruled "notebook paper" and returns a PNG Blob.
function renderSheetImage(s) {
  const W = 720, PAD = 40, LINE = 34, HEAD = 100, SCALE = 2, TEXT_X = 76;
  const rows = s.blocks.reduce((n, b) => n + b.lines.length + 3, 0) + 1 + s.footer.length + (s.pay ? 2 : 0);
  const H = HEAD + rows * LINE + PAD;

  const c = document.createElement("canvas");
  c.width = W * SCALE;
  c.height = H * SCALE;
  const g = c.getContext("2d");
  g.scale(SCALE, SCALE);

  g.fillStyle = "#fffdf6";                       // paper
  g.fillRect(0, 0, W, H);
  g.strokeStyle = "#dbe6f3";                     // ruled lines
  g.lineWidth = 1;
  for (let y = HEAD + LINE; y < H; y += LINE) { g.beginPath(); g.moveTo(0, y); g.lineTo(W, y); g.stroke(); }
  g.strokeStyle = "#f4b4b4";                     // margin line
  g.beginPath(); g.moveTo(56, HEAD); g.lineTo(56, H); g.stroke();

  const grad = g.createLinearGradient(0, 0, W, HEAD);   // header band
  grad.addColorStop(0, NAVY);
  grad.addColorStop(1, BLUE);
  g.fillStyle = grad;
  g.fillRect(0, 0, W, HEAD);
  g.fillStyle = "#fff";
  g.font = `bold 26px ${FONT}`;
  g.fillText("⚡ Electricity Bill", PAD, 46);
  g.fillStyle = "#bfdbfe";
  g.font = `600 22px ${FONT}`;
  g.fillText(s.title, PAD, 80);                  // always month + year

  let row = 0;
  const baseline = () => HEAD + (row + 1) * LINE - 9;
  const put = (t, font, color) => { g.font = font; g.fillStyle = color; g.fillText(t, TEXT_X, baseline()); };

  s.blocks.forEach((b) => {
    put(b.name, `bold 22px ${FONT}`, NAVY); row++;
    b.lines.forEach((l) => { put(l, `20px ${FONT}`, INK); row++; });
    const t = `= ₹${b.total}`;
    g.font = `bold 22px ${FONT}`;
    pill(g, TEXT_X - 10, baseline() - 23, g.measureText(t).width + 24, 31, "#d9f3ee");
    put(t, `bold 22px ${FONT}`, TEAL); row += 2;
  });

  row++;
  s.footer.forEach((l) => { put(l, `17px ${FONT}`, GREY); row++; });

  if (s.pay) {
    row++;
    const t = `Pay via PhonePe: ${s.pay}`;
    g.font = `bold 20px ${FONT}`;
    pill(g, TEXT_X - 10, baseline() - 22, g.measureText(t).width + 24, 31, PHONEPE);
    put(t, `bold 20px ${FONT}`, "#fff");
  }
  return new Promise((resolve) => c.toBlob(resolve, "image/png"));
}
