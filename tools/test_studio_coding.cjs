/* Tests the studio's fan data coding in a real browser, with made-up files.
   Run: node tools/test_studio_coding.cjs   (needs the "playwright" package and its Chromium) */
const { chromium } = require("playwright");
const http = require("http"), fs = require("fs"), path = require("path"), os = require("os"), crypto = require("crypto"), assert = require("assert");

const root = path.join(__dirname, ".."), tmp = fs.mkdtempSync(path.join(os.tmpdir(), "studio-"));
const file = (name, text) => { const p = path.join(tmp, name); fs.writeFileSync(p, text); return p; };
const csv = (rows, sep = ",") => [Object.keys(rows[0]).join(sep), ...rows.map((r) => Object.values(r).map((v) => (/[",;\n]/.test(v) ? `"${String(v).replace(/"/g, '""')}"` : v)).join(sep))].join("\r\n");

// 40 fans of a Portuguese club, written differently by each system.
const FIRST = ["João", "Maria", "Inês", "Rui", "Ana", "Tiago", "Sofia", "Pedro"], LAST = ["Silva", "Santos", "Ferreira", "Costa", "Gouveia"];
const fans = Array.from({ length: 40 }, (_, i) => ({ i, first: FIRST[i % 8], last: LAST[i % 5], email: `fan${i}@example.com`, tel: `9120000${String(i).padStart(2, "0")}`, no: String(100200 + i) }));
const ticketing = file("ticketing.csv", Buffer.from(csv(fans.map((f) => ({ "Customer No": f.no, "First Name": f.first, "Last Name": f.last, Email: f.email, "Telemóvel": f.tel, "Date of birth": f.i === 7 ? "01.02.2015" : "02.11.1985", Morada: `Rua da Carreira ${f.i}`,
  Postcode: `9000-${100 + f.i}`, "Email opt in": f.i % 4 ? "yes" : "no", "Registered on": "01.07.2024", "Membership type": "Sócio", "Amount due": "1.240,50", Remark: "" })), ";"), "latin1"));
const shopify = file("shopify_orders.csv", csv(fans.flatMap((f) => [0, 1].map((k) => ({ Name: `#${1001 + f.i * 2 + k}`, Email: f.email.toUpperCase(), "Paid at": `${f.i < 10 ? 2025 : 2026}-1${k}-05 12:36:00 +0000`, "Accepts Marketing": "yes", Total: "70.00", "Lineitem name": "Home Shirt",
  "Billing Name": `${f.first} ${f.last}`, "Billing Address1": `Rua da Carreira ${f.i}`, "Billing City": "Funchal", "Billing Zip": `'9000-${100 + f.i}`, "Billing Phone": `+351 ${f.tel}`, Notes: f.i === 3 ? "gift for Rui Costa" : "",
  Engraving: f.i % 9 === 0 && k ? `${f.first} ${f.last}` : "", "Customer ID": f.no, Id: 5000000001001 + f.i * 2 + k })))));
const mailchimp = file("mailchimp.csv", csv(fans.map((f) => ({ "Email Address": " " + f.email, "First Name": f.first, "Last Name": f.last, MEMBER_RATING: 3, OPTIN_IP: "10.20.30.40", LATITUDE: 32.6, LEID: 9000 + f.i, NOTES: "" }))));

(async () => {
  const server = http.createServer((q, s) => { const p = path.join(root, q.url === "/studio/" ? "studio/index.html" : q.url.split("?")[0]); fs.readFile(p, (e, b) => { s.writeHead(e ? 404 : 200, { "content-type": p.endsWith(".js") ? "text/javascript" : "text/html" }); s.end(b); }); }).listen(0);
  const browser = await chromium.launch(); const errors = [];
  const open = async () => { const page = await (await browser.newContext({ acceptDownloads: true })).newPage(); page.setDefaultTimeout(8000); page.on("pageerror", (e) => errors.push(e.message)); await page.goto(`http://localhost:${server.address().port}/studio/`); return page; };
  const load = async (page, files) => { await page.setInputFiles("#file-input", files); await page.waitForFunction((n) => sourceTables().length >= n, files.length); };
  const save = async (page, sel) => { const [d] = await Promise.all([page.waitForEvent("download"), page.click(sel)]); const p = path.join(tmp, crypto.randomBytes(3).toString("hex") + "-" + d.suggestedFilename()); await d.saveAs(p); return p; };
  const code = async (page) => { await page.click("#z-run"); await page.waitForFunction(() => UI.coded); };
  const rowsOf = (page, name) => page.evaluate((n) => Store.tables[n].rows, name);
  const check = (name, ok) => { assert(ok, name); console.log("ok  " + name); };
  try {
    // ---- at the club
    const club = await open(); await load(club, [ticketing, shopify, mailchimp]); await club.evaluate(() => { location.hash = "#protect"; });
    await club.fill("#k-cc", "351"); await club.click("#k-new"); await club.waitForSelector("#k-save"); await code(club);
    check("coded files cannot be downloaded before the key is saved", await club.isDisabled("#z-get"));
    const keyFile = await save(club, "#k-save"); const key = JSON.parse(fs.readFileSync(keyFile));
    check("a fan's own name in an unexpected column is caught", (await club.textContent("#view")).includes("contains the fan's own name"));
    check("a warning blocks the download until it is dealt with", await club.isDisabled("#z-get"));
    await club.click('[data-fix="0:drop"]'); await club.waitForFunction(() => UI.coded && !UI.coded.warnings.length);

    const [tk, sh, mc] = [await rowsOf(club, "ticketing_coded"), await rowsOf(club, "shopify_orders_coded"), await rowsOf(club, "mailchimp_coded")];
    check("the same fan has the same email code in all three files", fans.every((f) => tk[f.i].Email === sh[f.i * 2].Email && tk[f.i].Email === mc[f.i]["Email Address"]) && new Set(tk.map((r) => r.Email)).size === 40);
    check("phones link across local and +351 formats", fans.every((f) => tk[f.i]["Telemóvel"] === sh[f.i * 2]["Billing Phone"]));
    check("customer numbers are coded and link", fans.every((f) => /^id_/.test(tk[f.i]["Customer No"]) && tk[f.i]["Customer No"] === sh[f.i * 2]["Customer ID"]));
    const hmac = (t) => crypto.createHmac("sha256", Buffer.from(key.key, "hex")).update(t).digest("hex");
    check("codes match Node's own HMAC-SHA256", tk[5].Email === `em_${key.key_id}_${hmac("em|fan5@example.com").slice(0, 24)}`);
    check("codes are not plain SHA-256", !tk[5].Email.includes(crypto.createHash("sha256").update("fan5@example.com").digest("hex").slice(0, 24)));
    check("amounts with a decimal comma and accents survive", tk[0]["Amount due"] === 1240.5 && tk[0]["Membership type"] === "Sócio");
    check("consent, age and postcode area are kept", tk[1]["Email opt in"] === "yes" && tk[1].age_years > 30 && String(tk[1].Postcode) === "900");

    const zip = await save(club, "#z-get"); const zipText = fs.readFileSync(zip).toString("latin1");
    check("the key is not in the zip", !zipText.includes(key.key));
    await club.click("#btn-save"); await club.waitForFunction(() => /Saved/.test($("#toast").textContent));
    check("the key is not kept in browser storage", !(await club.evaluate(async () => JSON.stringify([await idbGet("state"), { ...localStorage }]))).includes(key.key));

    // ---- at Torcidata: coded files only, no key
    const us = await open(); await us.setInputFiles("#file-input", zip); await us.waitForFunction(() => sourceTables().length === 3);
    const out = await us.evaluate(() => JSON.stringify(Object.values(Store.tables).map((t) => t.rows)));
    check("no names, emails, phones, addresses or raw numbers in the files we receive", !/@|Silva|Santos|Ferreira|Costa|Gouveia|9120000|Rua da|1002\d\d|10\.20\.30|50000000010/.test(out));
    const stats = (p) => p.evaluate(() => { refreshAll(); runAllAgents(); return { orders: std("orders").length, revenue: sum(std("orders").map((o) => o.amount)), contacts: std("contacts").length, emails: new Set(std("contacts").map((c) => c.email)).size, kpis: Results.customers.kpis, segments: Object.values(Store.segments).sort() }; });
    const coded = await stats(us), raw = await stats(club);
    assert.deepStrictEqual(coded, raw); check("the customer value agent gives the same answer on coded and original files", coded.orders === 80 && coded.revenue === 5600);
    await us.evaluate(() => { location.hash = "#playbooks"; }); await us.waitForSelector('[data-dl^="codes:"]');
    check("coded fans are never offered as Mailchimp or Meta files", (await us.locator('[data-dl^="play:"]').count()) === 0);
    const list = await save(us, '[data-dl^="codes:"]'); check("the code list holds codes only", !/@/.test(fs.readFileSync(list, "utf8")) && /em_/.test(fs.readFileSync(list, "utf8")));

    // ---- back at the club, in a fresh tab
    const again = await open(); await load(again, [ticketing, shopify, mailchimp]); await again.evaluate(() => { location.hash = "#protect"; });
    await again.setInputFiles("#key-input", keyFile); await again.waitForSelector("#k-drop"); await again.setInputFiles("#codes-input", list); await again.waitForFunction(() => UI.back);
    const back = await again.evaluate(() => ({ missing: UI.back.missing, total: UI.back.total, fans: UI.back.fans.map((f) => f.email) }));
    check("the club gets every fan back from the code list", back.total > 0 && back.missing === 0 && back.fans.every((e) => /^fan\d+@example\.com$/.test(e)));
    const sent = fs.readFileSync(await save(again, "#b-get"), "utf8"); check("fans under 18 or without consent are left out", !/fan(7|0|4)@/.test(sent) && /@example\.com/.test(sent));
    await code(again); check("the same key gives the same codes next time", (await rowsOf(again, "ticketing_coded"))[5].Email === tk[5].Email);

    await again.click("#k-drop"); await again.click("#k-new"); await again.waitForSelector("#k-save"); await code(again);
    check("a different key gives different codes", (await rowsOf(again, "ticketing_coded"))[5].Email.slice(-24) !== tk[5].Email.slice(-24));
    await again.setInputFiles("#codes-input", list); await again.waitForFunction(() => UI.back); check("a list made with another key is refused", /was made with key/.test(await again.evaluate(() => UI.back.error || "")));

    // ---- ad platform files keep the standard hash
    const meta = await again.evaluate(() => FORMATS.meta.cols({ email: "a@example.com", phone: "+351912000001" }));
    const std256 = (t) => crypto.createHash("sha256").update(t).digest("hex");
    check("Meta files still use standard SHA-256", meta.email === std256("a@example.com") && meta.phone === std256("351912000001"));
    check("no page errors", !errors.length || assert.fail(errors.join("; ")));
  } finally { await browser.close(); server.close(); fs.rmSync(tmp, { recursive: true, force: true }); }
})().catch((e) => { console.error("FAILED  " + (e.stack || e)); process.exit(1); });
