"use strict";

const IMG = "https://image.tmdb.org/t/p/";
const PAGE = 60;
const $ = (s) => document.querySelector(s);
const $$ = (s) => [...document.querySelectorAll(s)];

// ---------- storage (safe)
const store = {
  get(k, d) { try { const v = localStorage.getItem("mge." + k); return v == null ? d : JSON.parse(v); } catch { return d; } },
  set(k, v) { try { localStorage.setItem("mge." + k, JSON.stringify(v)); } catch {} },
};

// ---------- interface language
let UI = store.get("uiLang", "he") === "en" ? "en" : "he";

const T = {
  he: {
    langBtn: "EN", langBtnTitle: "Switch to English", homeTitle: "חזרה לעמוד הראשי, בלי חיפושים ומסננים",
    toHockney: "☀ Hockney", toHockneyTitle: "מעבר לצבעים בהשראת דייוויד הוקני", toDark: "☾ כהה", toDarkTitle: "מעבר לתצוגה הכהה",
    comingChip: "🗓 בקרוב במובי", comingCount: (n) => `${n} סרטים שעולים בקרוב למובי`,
    comingFrom: (d) => `עולה למובי ב־${d}`, comingShort: (d) => `מ־${d}`, comingFromWord: "מ־",
    comingNote: "כל הסרטים שהוכרזו כעולים בקרוב למובי, לפי תאריך. אפשר לחפש בתוכם בשורת החיפוש.",
    noAddsYet: (d) => `עוד לא נוספו סרטים חדשים: המעקב אחרי הקטלוגים התחיל ב־${d}. מהעדכון היומי הבא, כל סרט שעולה למובי יופיע כאן.`,
    noRemovalsYet: (d) => `עוד לא ירדו סרטים: המעקב התחיל ב־${d}. סרט שיירד מקטלוג יופיע כאן החל מהעדכון הבא.`,
    watchlistEmpty: "רשימת הצפייה ריקה. כדי להוסיף סרט, פותחים אותו ולוחצים \"הוספה לרשימת הצפייה\".",
    comingEmpty: "כרגע אין סרטים שהוכרזו כעולים בקרוב.", alreadyOn: (n) => `כבר זמין ב־${n} מדינות`,
    smartBtn: "✨ חיפוש חכם", smartPh: "תארו במילים חופשיות את הסרט שאתם מחפשים…",
    smartLoading: (p) => `טוען את מודל החיפוש החכם${p != null ? ` · ${p}%` : "…"} (פעם אחת, כ־120MB)`,
    smartThinking: "מחפש לפי משמעות…", smartReady: "חיפוש חכם פעיל: התוצאות ממוינות לפי קרבה במשמעות למה שכתבתם.",
    smartFail: "החיפוש החכם לא הצליח להיטען. בדקו את החיבור ונסו שוב.",
    smartNoData: "החיפוש החכם עוד לא זמין: הנתונים שלו ייווצרו בהרצה היומית הבאה.",
    smartResults: (n) => `${n} הסרטים הקרובים ביותר במשמעות`,
    searchPh: "חיפוש לפי שם, במאי או שחקן", filters: "מסננים",
    notInMine: (c) => `לא זמין ב${c}`, addedWeek: "נוסף השבוע", addedMonth: "נוסף החודש", leftRecently: "ירד לאחרונה",
    unwatchedChip: "לא נצפו", watchlist: "רשימת הצפייה", myCountry: "המדינה שלי", availability: "זמינות",
    availableIn: "זמין לצפייה ב־", anyCountry: "כל מדינה", addedToCatalogue: "נוסף לקטלוג", anyTime: "בכל זמן",
    lastWeek: "בשבוע האחרון", lastMonth: "בחודש האחרון", removed60: "ירד מהקטלוג ב־60 הימים האחרונים",
    theFilm: "הסרט", prodCountry: "מדינת הפקה", all: "הכול", historic: "כולל ישויות היסטוריות (ברה״מ, יוגוסלביה…)",
    origLang: "שפת מקור", genre: "ז׳אנר", director: "במאי", directorPh: "שם הבמאי", actor: "שחקן או שחקנית", actorPh: "שם",
    yearFrom: "משנת", yearTo: "עד שנת", rtMin: "אורך מינ׳ (דק׳)", rtMax: "אורך מקס׳", imdbMin: "IMDb מינימום", tmdbMin: "TMDB מינימום",
    ours: "שלנו", onlyUnwatched: "רק סרטים שלא נצפו", onlyWatchlist: "רק מרשימת הצפייה",
    lbImport: "ייבוא היסטוריית צפייה מ־Letterboxd (watched.csv)", reset: "ניקוי כל המסננים", sort: "מיון",
    sortAdded: "נוספו לאחרונה", sortImdb: "דירוג IMDb", sortTmdb: "דירוג TMDB", sortRt: "Rotten Tomatoes", rtMinPct: "Rotten Tomatoes מינימום (%)",
    sortLenAsc: "אורך (קצר לארוך)", sortLenDesc: "אורך (ארוך לקצר)", sortYearDesc: "שנה (חדש לישן)",
    sortYearAsc: "שנה (ישן לחדש)", sortCountries: "מספר מדינות זמינות", sortTitle: "שם",
    empty: "לא נמצאו סרטים שמתאימים לחיפוש.", close: "סגירה",
    films: (n) => `${n} סרטים`, showN: (n) => `הצגת ${n} סרטים`,
    meta: (n, r, d) => `${n} סרטים ב־${r} מדינות · עודכן ${d}`, loading: "טוען קטלוג…",
    noData: "לא נמצא קובץ נתונים. ההרצה היומית הראשונה עוד לא הסתיימה.",
    noRun: "עוד אין נתונים: הריצו את ה־workflow בלשונית Actions ב־GitHub.",
    isNew: "חדש", gone: (d) => `ירד ${d}`, seen: "נצפה", countries: (n) => (n === 1 ? "מדינה אחת" : `${n} מדינות`), min: "דק׳",
    synLoading: "טוען תקציר…", noSyn: "אין תקציר.", dirBy: "בימוי", cast: "שחקנים", prodCountries: "מדינות הפקה",
    languages: "שפות", genreL: "ז׳אנר", availInN: (n) => `זמין לצפייה ב־${n} מדינות`, notNow: "לא זמין כרגע באף מדינה",
    leftTitle: "ירד לאחרונה מהקטלוג", newTag: " · חדש", addedOn: (d) => `נוסף ב־${d}`, leftOn: (d) => `ירד ב־${d}`,
    saidTitle: (n) => `מה ${n} אמר`, onLb: "לביקורת בלטרבוקס", spoilerWarn: "הביקורת עלולה לחשוף פרטים מהעלילה", showSpoiler: "להציג בכל זאת",
    ratedOnly: "דירג בלי לכתוב ביקורת", watchedOnly: "צפה בסרט, בלי ביקורת כתובה", onLbTitle: (n) => `${n} בלטרבוקס`, liked: "אהב", rewatch: "צפייה חוזרת",
    moreBy: (n) => `עוד של ${n} במובי`, notIn: (c) => `לא זמין ב${c}`, moreCountries: (n) => `+ עוד ${n} מדינות`, moreWith: "עוד עם השחקנים במובי", inMine: (c) => `זמין ב${c}`,
    searchMubi: "לחיפוש במובי", arrivedOn: (d) => `עלה למובי ב־${d}`, trailer: "טריילר", playTrailer: "הפעלת הטריילר", markWatched: "סימון כנצפה", watchedOn: "✓ נצפה", addWl: "הוספה לרשימת הצפייה",
    inWl: "✓ ברשימת הצפייה", shareWa: "שיתוף בווטסאפ", copyLink: "העתקת קישור", copied: "✓ הקישור הועתק",
    shareAvail: (n) => `זמין במובי ב־${n} מדינות`, lbBad: "הקובץ לא נראה כמו ייצוא של Letterboxd.",
    lbDone: (n, m) => `${n} סרטים בקובץ · ${m} סומנו כנצפו בקטלוג.`, noDialogue: "ללא דיאלוג",
    credits: `נתוני זמינות: <a href="https://www.justwatch.com/" target="_blank" rel="noopener">JustWatch</a> (דרך TMDB).
      מידע על הסרטים וכרזות: <a href="https://www.themoviedb.org/" target="_blank" rel="noopener">TMDB</a>.
      This product uses the TMDB API but is not endorsed or certified by TMDB.
      דירוגי IMDb: <a href="https://developer.imdb.com/non-commercial-datasets/" target="_blank" rel="noopener">IMDb Non-Commercial Datasets</a>, לשימוש אישי.
      רשימת "בקרוב במובי": <a href="https://mubimap.com/coming-soon-to-mubi/" target="_blank" rel="noopener">MubiMap</a>.
      אתר אישי, לא קשור ל־MUBI.`,
  },
  en: {
    langBtn: "עב", langBtnTitle: "מעבר לעברית", homeTitle: "Back to the start, with no search or filters",
    toHockney: "☀ Hockney", toHockneyTitle: "Switch to colours inspired by David Hockney", toDark: "☾ Dark", toDarkTitle: "Switch to the dark look",
    comingChip: "🗓 Coming soon", comingCount: (n) => `${n} films coming soon to MUBI`,
    comingFrom: (d) => `On MUBI from ${d}`, comingShort: (d) => `From ${d}`, comingFromWord: "From",
    comingNote: "Every film announced as coming soon to MUBI, by date. Use the search bar to search within them.",
    noAddsYet: (d) => `No new films yet: tracking the catalogues started on ${d}. From the next daily update, every film that arrives on MUBI will show up here.`,
    noRemovalsYet: (d) => `Nothing has left yet: tracking started on ${d}. Films that leave a catalogue will show up here from the next update.`,
    watchlistEmpty: "Your watchlist is empty. To add a film, open it and press \"Add to watchlist\".",
    comingEmpty: "No films have been announced as coming soon right now.", alreadyOn: (n) => `Already on MUBI in ${n} ${n === 1 ? "country" : "countries"}`,
    smartBtn: "✨ Smart search", smartPh: "Describe the film you're looking for, in your own words…",
    smartLoading: (p) => `Loading the smart search model${p != null ? ` · ${p}%` : "…"} (once, about 120MB)`,
    smartThinking: "Searching by meaning…", smartReady: "Smart search is on: results are ranked by how close they are in meaning to what you wrote.",
    smartFail: "Smart search couldn't load. Check your connection and try again.",
    smartNoData: "Smart search isn't available yet: its data will be built in the next daily run.",
    smartResults: (n) => `${n} closest films by meaning`,
    searchPh: "Search by title, director or actor", filters: "Filters",
    notInMine: (c) => `Not available in ${c}`, addedWeek: "Added this week", addedMonth: "Added this month", leftRecently: "Recently left",
    unwatchedChip: "Not watched", watchlist: "Watchlist", myCountry: "My country", availability: "Availability",
    availableIn: "Available to watch in", anyCountry: "Any country", addedToCatalogue: "Added to catalogue", anyTime: "Any time",
    lastWeek: "In the last week", lastMonth: "In the last month", removed60: "Left the catalogue in the last 60 days",
    theFilm: "The film", prodCountry: "Production country", all: "All", historic: "Include historical states (USSR, Yugoslavia…)",
    origLang: "Original language", genre: "Genre", director: "Director", directorPh: "Director's name", actor: "Actor", actorPh: "Name",
    yearFrom: "From year", yearTo: "To year", rtMin: "Min length (min)", rtMax: "Max length", imdbMin: "Min IMDb", tmdbMin: "Min TMDB",
    ours: "Ours", onlyUnwatched: "Only films we haven't watched", onlyWatchlist: "Only our watchlist",
    lbImport: "Import watch history from Letterboxd (watched.csv)", reset: "Clear all filters", sort: "Sort",
    sortAdded: "Recently added", sortImdb: "IMDb rating", sortTmdb: "TMDB rating", sortRt: "Rotten Tomatoes", rtMinPct: "Min Rotten Tomatoes (%)",
    sortLenAsc: "Length (shortest first)", sortLenDesc: "Length (longest first)", sortYearDesc: "Year (newest first)",
    sortYearAsc: "Year (oldest first)", sortCountries: "Number of countries", sortTitle: "Title",
    empty: "No films match your search.", close: "Close",
    films: (n) => `${n} films`, showN: (n) => `Show ${n} films`,
    meta: (n, r, d) => `${n} films in ${r} countries · updated ${d}`, loading: "Loading catalogue…",
    noData: "No data file yet. The first daily run hasn't finished.",
    noRun: "No data yet: run the workflow from the Actions tab on GitHub.",
    isNew: "New", gone: (d) => `Left ${d}`, seen: "Watched", countries: (n) => (n === 1 ? "1 country" : `${n} countries`), min: "min",
    synLoading: "Loading synopsis…", noSyn: "No synopsis.", dirBy: "Director", cast: "Cast", prodCountries: "Produced in",
    languages: "Languages", genreL: "Genre", availInN: (n) => `Available in ${n} ${n === 1 ? "country" : "countries"}`,
    notNow: "Not currently available anywhere", leftTitle: "Recently left the catalogue", newTag: " · new",
    addedOn: (d) => `Added ${d}`, leftOn: (d) => `Left ${d}`,
    saidTitle: (n) => `What ${n} said`, onLb: "Read on Letterboxd", spoilerWarn: "This review may contain spoilers", showSpoiler: "Show anyway",
    ratedOnly: "Rated without a review", watchedOnly: "Watched it, no written review", onLbTitle: (n) => `${n} on Letterboxd`, liked: "Liked", rewatch: "Rewatch",
    moreBy: (n) => `More by ${n} on MUBI`, notIn: (c) => `Not in ${c}`, moreCountries: (n) => `+ ${n} more`, moreWith: "More with the cast on MUBI", inMine: (c) => `In ${c}`,
    searchMubi: "Search on MUBI", arrivedOn: (d) => `Arrived on MUBI on ${d}`, trailer: "Trailer", playTrailer: "Play the trailer", markWatched: "Mark as watched", watchedOn: "✓ Watched", addWl: "Add to watchlist",
    inWl: "✓ On watchlist", shareWa: "Share on WhatsApp", copyLink: "Copy link", copied: "✓ Link copied",
    shareAvail: (n) => `On MUBI in ${n} ${n === 1 ? "country" : "countries"}`, lbBad: "This doesn't look like a Letterboxd export.",
    lbDone: (n, m) => `${n} films in file · ${m} marked as watched in the catalogue.`, noDialogue: "No dialogue",
    credits: `Availability data: <a href="https://www.justwatch.com/" target="_blank" rel="noopener">JustWatch</a> (via TMDB).
      Film information and posters: <a href="https://www.themoviedb.org/" target="_blank" rel="noopener">TMDB</a>.
      This product uses the TMDB API but is not endorsed or certified by TMDB.
      IMDb ratings: <a href="https://developer.imdb.com/non-commercial-datasets/" target="_blank" rel="noopener">IMDb Non-Commercial Datasets</a>, personal use.
      "Coming soon" list: <a href="https://mubimap.com/coming-soon-to-mubi/" target="_blank" rel="noopener">MubiMap</a>.
      A personal site, not affiliated with MUBI.`,
  },
};
const t = (k, ...a) => { const v = T[UI][k]; return typeof v === "function" ? v(...a) : v; };
const LOCALE = () => (UI === "he" ? "he-IL" : "en-GB");
const num = (n) => n.toLocaleString(LOCALE());

// ---------- names
let regionNames, langNames;
function makeNameFormatters() {
  regionNames = new Intl.DisplayNames([UI], { type: "region" });
  langNames = new Intl.DisplayNames([UI], { type: "language" });
}
makeNameFormatters();
const HISTORIC = {
  he: { SU: "ברית המועצות", DD: "מזרח גרמניה", XG: "מזרח גרמניה", YU: "יוגוסלביה", CS: "צ׳כוסלובקיה", XC: "צ׳כוסלובקיה",
    BU: "בורמה", ZR: "זאיר", AN: "האנטילים ההולנדיים", XK: "קוסובו" },
  en: { SU: "Soviet Union", DD: "East Germany", XG: "East Germany", YU: "Yugoslavia", CS: "Czechoslovakia", XC: "Czechoslovakia",
    BU: "Burma", ZR: "Zaire", AN: "Netherlands Antilles", XK: "Kosovo" },
};
// predecessors to include when filtering by a modern production country
const PREDECESSORS = { RU: ["SU"], UA: ["SU"], GE: ["SU"], AM: ["SU"], AZ: ["SU"], BY: ["SU"], KZ: ["SU"], LT: ["SU"], LV: ["SU"],
  EE: ["SU"], UZ: ["SU"], KG: ["SU"], TJ: ["SU"], TM: ["SU"], MD: ["SU"], DE: ["DD", "XG"], RS: ["YU"], HR: ["YU"], SI: ["YU"],
  BA: ["YU"], MK: ["YU"], ME: ["YU"], CZ: ["CS", "XC"], SK: ["CS", "XC"], MM: ["BU"], CD: ["ZR"] };
const GENRES_HE = { Action: "אקשן", Adventure: "הרפתקאות", Animation: "אנימציה", Comedy: "קומדיה", Crime: "פשע",
  Documentary: "תיעודי", Drama: "דרמה", Family: "משפחה", Fantasy: "פנטזיה", History: "היסטוריה", Horror: "אימה",
  Music: "מוזיקה", Mystery: "מסתורין", Romance: "רומנטיקה", "Science Fiction": "מדע בדיוני", "TV Movie": "סרט טלוויזיה",
  Thriller: "מותחן", War: "מלחמה", Western: "מערבון" };
const country = (c) => { if (HISTORIC[UI][c]) return HISTORIC[UI][c]; try { return regionNames.of(c); } catch { return c; } };
const language = (l) => { if (l === "xx") return t("noDialogue"); try { const n = langNames.of(l); return n === l ? l : n; } catch { return l; } };
const genre = (g) => (UI === "he" ? GENRES_HE[g] || g : g);
const titleOf = (f) => (UI === "he" ? f.ht || f.t : f.t);

const watched = new Set(store.get("watched", []));
const watchlist = new Set(store.get("watchlist", []));

// ---------- state
const DEFAULTS = { q: "", availIn: "", notInMine: false, added: "", removed: false, prodCountry: "", historic: true, lang: "",
  genre: "", director: "", actor: "", yearFrom: "", yearTo: "", rtMin: "", rtMax: "", imdbMin: "", tmdbMin: "", rtMinPct: "",
  unwatched: false, watchlistOnly: false, sort: "added", smart: false, coming: false };
let S = { ...DEFAULTS };
let mine = store.get("myCountry", "DK");
let DATA = null, FILMS = [], REGIONS = [], results = [], shown = 0, overviews = null, openFilm = null;
let vectors = null, embedder = null, smartState = "off", smartPct = null, qVec = null, qVecFor = "", embedSeq = 0, smartLoad = null;

const daysAgo = (n) => { const d = new Date(DATA.data_date + "T12:00:00"); d.setDate(d.getDate() - n); return d.toISOString().slice(0, 10); };
const norm = (s) => (s || "").toLowerCase().normalize("NFD").replace(/[̀-ͯ]/g, "");

// a film is "new" in a country only after that country's first collected day
function newestAdd(f, cc) {
  const base = DATA.region_baseline || {};
  let best = "";
  for (const [c, d] of Object.entries(f.av)) {
    if (cc && c !== cc) continue;
    if (d > (base[c] || "") && d > best) best = d;
  }
  // arrival date known from MubiMap's "New arrivals" (covers the weeks before our own tracking began)
  if (f.na && f.na > best && (!cc || f.av[cc])) best = f.na;
  return best;
}
function lastRemoval(f, cc) {
  let best = "";
  for (const [c, d] of Object.entries(f.rm)) { if (cc && c !== cc) continue; if (d > best) best = d; }
  return best;
}

// ---------- static text
function applyStatic() {
  document.documentElement.lang = UI;
  document.documentElement.dir = UI === "he" ? "rtl" : "ltr";
  $$("[data-i18n]").forEach((el) => {
    const k = el.dataset.i18n;
    el.textContent = k === "notInMine" ? t(k, country(mine)) : t(k);
  });
  $$("[data-i18n-ph]").forEach((el) => (el.placeholder = t(el.dataset.i18nPh)));
  $("#q").placeholder = t(S.smart ? "smartPh" : "searchPh");
  renderSmartStatus();
  $$("[data-i18n-title]").forEach((el) => (el.title = t(el.dataset.i18nTitle)));
  $$("[data-i18n-aria]").forEach((el) => el.setAttribute("aria-label", t(el.dataset.i18nAria)));
  $("#filters").setAttribute("aria-label", t("filters"));
  const hockney = document.documentElement.getAttribute("data-theme") === "hockney";
  $("#themeToggle").textContent = t(hockney ? "toDark" : "toHockney");
  $("#themeToggle").title = t(hockney ? "toDarkTitle" : "toHockneyTitle");
  $("#langToggle").textContent = t("langBtn");
  $("#langToggle").title = t("langBtnTitle");
  $("#credits").innerHTML = t("credits");
  if (DATA && FILMS.length) {
    const live = FILMS.filter((f) => f._n > 0).length;
    $("#meta").textContent = t("meta", num(live), REGIONS.length, fmtDate(DATA.data_date));
  }
}

function setLang(l) {
  UI = l;
  store.set("uiLang", l);
  makeNameFormatters();
  applyStatic();
  if (!FILMS.length) return;
  buildOptions();
  syncControls();
  run(false);
  if (openFilm && $("#detail").open) renderDetail(openFilm);
}

// ---------- boot
// home-screen app: offline copy of the site and catalogue
if ("serviceWorker" in navigator && location.protocol === "https:") navigator.serviceWorker.register("sw.js").catch(() => {});
if (document.documentElement.getAttribute("data-theme") === "hockney") document.querySelector('meta[name="theme-color"]')?.setAttribute("content", "#82bde7");
// a browser may keep an old copy of the page for a few minutes: if a newer version is live, load it (once)
(async () => {
  const mine = document.querySelector('meta[name="build"]')?.content;
  if (!mine || mine === "dev") return;
  try {
    const live = (await (await fetch(`version.txt?t=${Date.now()}`, { cache: "no-store" })).text()).trim();
    if (live && live !== mine && sessionStorage.getItem("mge.reloadedFor") !== live) {
      sessionStorage.setItem("mge.reloadedFor", live);
      location.reload();
    }
  } catch {}
})();
applyStatic();
$("#meta").textContent = t("loading");
$("#langToggle").addEventListener("click", () => setLang(UI === "he" ? "en" : "he"));
$("#homeLink").addEventListener("click", (ev) => {
  if (ev.metaKey || ev.ctrlKey || ev.shiftKey || ev.button !== 0) return;  // let "open in new tab" work
  ev.preventDefault();
  location.href = location.pathname;  // same page, no #search state: a fresh load
});
$("#themeToggle").addEventListener("click", () => {
  const root = document.documentElement, next = root.getAttribute("data-theme") === "hockney" ? "dark" : "hockney";
  if (next === "hockney") root.setAttribute("data-theme", "hockney"); else root.removeAttribute("data-theme");
  store.set("theme", next);
  document.querySelector('meta[name="theme-color"]')?.setAttribute("content", next === "hockney" ? "#82bde7" : "#0f0f11");
  applyStatic();
});
init();

async function init() {
  try {
    const r = await fetch("data/catalog.json", { cache: "no-cache" });
    DATA = await r.json();
  } catch (e) {
    $("#meta").textContent = t("noData");
    return;
  }
  if (!DATA.films.length) { $("#meta").textContent = t("noRun"); return; }
  FILMS = DATA.films.map((f) => ({ ...f, _s: norm([f.t, f.ot, f.ht, ...(f.d || []), ...(f.c || [])].join(" | ")),
    _d: norm((f.d || []).join(" | ")), _c: norm((f.c || []).join(" | ")), _n: Object.keys(f.av).length }));
  REGIONS = DATA.regions.slice();
  if (!REGIONS.includes(mine)) mine = REGIONS.includes("DK") ? "DK" : REGIONS[0];
  $("#directors").innerHTML = countBy((f) => f.d).slice(0, 3000).map(([d]) => `<option value="${esc(d)}">`).join("");
  buildOptions();
  applyStatic();
  const linkedFilm = +new URLSearchParams(location.hash.slice(1)).get("film");
  readHash();
  bind();
  syncControls();
  applyStatic();
  if (S.smart) ensureSmart();
  run();
  openFromHash(linkedFilm);
}

function countBy(fn) {
  const m = new Map();
  for (const f of FILMS) for (const v of fn(f) || []) if (v) m.set(v, (m.get(v) || 0) + 1);
  return [...m.entries()].sort((a, b) => b[1] - a[1]);
}
// (re)build the dynamic dropdowns in the current language, keeping the selected values
function buildOptions() {
  const coll = (a, b) => a[1].localeCompare(b[1], UI);
  const regions = REGIONS.map((c) => [c, country(c)]).sort(coll);
  const fill = (sel, items) => {
    const el = $(sel), v = el.value;
    [...el.options].forEach((o) => { if (o.value !== "" || sel === "#myCountry") o.remove(); });
    el.insertAdjacentHTML("beforeend", items.map(([val, txt]) => `<option value="${esc(val)}">${esc(txt)}</option>`).join(""));
    el.value = v;
  };
  fill("#myCountry", regions);
  fill("#availIn", regions);
  fill("#prodCountry", countBy((f) => f.pc).map(([c, n]) => [c, `${country(c)} (${n})`]).sort(coll));
  fill("#lang", countBy((f) => [f.ol]).map(([c, n]) => [c, `${language(c)} (${n})`]).sort(coll));
  fill("#genre", countBy((f) => f.g).map(([c, n]) => [c, `${genre(c)} (${n})`]).sort(coll));
}

// ---------- events
function bind() {
  for (const k of Object.keys(DEFAULTS)) {
    const el = document.getElementById(k);
    if (!el) continue;
    const ev = el.type === "checkbox" || el.tagName === "SELECT" ? "change" : "input";
    el.addEventListener(ev, debounce(() => { S[k] = el.type === "checkbox" ? el.checked : el.value.trim(); run(); }, el.type === "text" || el.type === "search" ? 180 : 0));
  }
  $("#myCountry").addEventListener("change", (e) => { mine = e.target.value; store.set("myCountry", mine); applyStatic(); syncControls(); run(); });
  $$("[data-quick]").forEach((b) => b.addEventListener("click", () => {
    const q = b.dataset.quick;
    if (q === "added7" || q === "added30") { const v = q === "added7" ? "7" : "30"; S.added = S.added === v ? "" : v; if (S.added) S.sort = "added"; }
    else S[q] = !S[q];
    syncControls(); run();
    if (q === "coming" && S.coming) window.scrollTo({ top: 0, behavior: "smooth" });
  }));
  $("#reset").addEventListener("click", () => { S = { ...DEFAULTS }; syncControls(); applyStatic(); run(); });
  $("#smartToggle").addEventListener("click", () => {
    S.smart = !S.smart;
    syncControls(); applyStatic();
    if (S.smart) { ensureSmart(); $("#q").focus(); }
    run();
  });
  $("#toggleFilters").addEventListener("click", () => {
    const open = $("#filters").classList.toggle("open");
    $("#toggleFilters").setAttribute("aria-expanded", open);
  });
  $("#closeFilters").addEventListener("click", () => { $("#filters").classList.remove("open"); $("#toggleFilters").setAttribute("aria-expanded", false); });
  document.addEventListener("click", (e) => {
    const panel = $("#filters");
    if (panel.classList.contains("open") && !panel.contains(e.target) && e.target.id !== "toggleFilters") panel.classList.remove("open");
  });
  $("#grid").addEventListener("click", (e) => { const c = e.target.closest(".card, .cs-row"); if (c) openDetail(+c.dataset.id); });

  $("#detail").addEventListener("click", (e) => { if (e.target.matches("[data-close]") || e.target === $("#detail")) $("#detail").close(); });
  $("#lbImport").addEventListener("change", importLetterboxd);
  $$(".navbtn").forEach((b) => b.addEventListener("click", () => navStep(sideStep(b.dataset.side))));
  document.addEventListener("keydown", (e) => {
    if (!$("#detail").open || e.altKey || e.ctrlKey || e.metaKey) return;
    if (e.target.closest && e.target.closest("input, textarea, select, iframe")) return;
    if (e.key === "ArrowRight") { e.preventDefault(); navStep(sideStep("right")); }
    if (e.key === "ArrowLeft") { e.preventDefault(); navStep(sideStep("left")); }
  });
  let touch = null;
  $("#detail").addEventListener("touchstart", (e) => { const p = e.touches[0]; touch = { x: p.clientX, y: p.clientY }; }, { passive: true });
  $("#detail").addEventListener("touchend", (e) => {
    if (!touch) return;
    const p = e.changedTouches[0], dx = p.clientX - touch.x, dy = p.clientY - touch.y;
    touch = null;
    if (Math.abs(dx) < 60 || Math.abs(dx) < 1.5 * Math.abs(dy)) return;
    // finger moves left = the page moves left = the film on the right comes in
    navStep(sideStep(dx < 0 ? "right" : "left"));
  }, { passive: true });
  $("#detail").addEventListener("close", () => { const fr = $("#detailBody .trailer-frame"); if (fr) fr.remove(); });
  new IntersectionObserver((en) => { if (en[0].isIntersecting) renderMore(); }, { rootMargin: "800px" }).observe($("#sentinel"));
  window.addEventListener("hashchange", () => {
    if (new URLSearchParams(location.hash.slice(1)).has("film")) { openFromHash(); return; }
    readHash(); syncControls(); applyStatic(); if (S.smart) ensureSmart(); run(false);
  });
}

function syncControls() {
  for (const [k, v] of Object.entries(S)) {
    const el = document.getElementById(k);
    if (!el) continue;
    if (el.type === "checkbox") el.checked = !!v; else el.value = v;
  }
  $("#myCountry").value = mine;
  $("#smartToggle").classList.toggle("on", !!S.smart);
  $("#smartToggle").setAttribute("aria-pressed", !!S.smart);
  const quickOn = { coming: S.coming, notInMine: S.notInMine, added7: S.added === "7", added30: S.added === "30", removed: S.removed,
    unwatched: S.unwatched, watchlistOnly: S.watchlistOnly };
  $$("[data-quick]").forEach((b) => b.classList.toggle("on", !!quickOn[b.dataset.quick]));
}

// ---------- filtering
function run(writeHash = true) {
  document.body.classList.toggle("coming-mode", !!S.coming);
  $("#grid").classList.toggle("cs-mode", !!S.coming);
  if (S.coming) { renderComing(); if (writeHash) writeHashState(); return; }
  const smartQuery = S.smart && S.q.trim().length > 1 ? S.q.trim() : "";
  if (smartQuery && !(qVec && qVecFor === smartQuery)) { requestEmbed(smartQuery); if (writeHash) writeHashState(); return; }
  const q = smartQuery ? "" : norm(S.q), dq = norm(S.director), aq = norm(S.actor);
  const cc = S.availIn;
  const prod = S.prodCountry ? new Set([S.prodCountry, ...(S.historic ? PREDECESSORS[S.prodCountry] || [] : [])]) : null;
  const yf = +S.yearFrom || 0, yt = +S.yearTo || 9999, rmin = +S.rtMin || 0, rmax = +S.rtMax || 9999;
  const imin = +S.imdbMin || 0, tmin = +S.tmdbMin || 0, rtmin = +S.rtMinPct || 0;
  const since = S.added ? daysAgo(+S.added) : "";
  const removedSince = daysAgo(60);

  results = FILMS.filter((f) => {
    if (S.coming) { if (!f.cs) return false; }
    else if (S.removed) { const r = lastRemoval(f, cc); if (!r || r < removedSince) return false; }
    else {
      if (!f._n && !(since && f.na)) return false;
      if (cc && !f.av[cc]) return false;
    }
    if (!S.coming && S.notInMine && f.av[mine]) return false;
    if (!S.coming && since) { const a = newestAdd(f, cc); if (!a || a < since) return false; }
    if (q && !f._s.includes(q)) return false;
    if (dq && !f._d.includes(dq)) return false;
    if (aq && !f._c.includes(aq)) return false;
    if (prod && !(f.pc || []).some((c) => prod.has(c))) return false;
    if (S.lang && f.ol !== S.lang) return false;
    if (S.genre && !(f.g || []).includes(S.genre)) return false;
    if ((yf > 0 || yt < 9999) && (!f.y || f.y < yf || f.y > yt)) return false;
    if ((rmin > 0 || rmax < 9999) && (!f.rt || f.rt < rmin || f.rt > rmax)) return false;
    if (imin && !(f.ir >= imin)) return false;
    if (tmin && !(f.tr >= tmin)) return false;
    if (rtmin && !(f.tm >= rtmin)) return false;
    if (S.unwatched && watched.has(f.id)) return false;
    if (S.watchlistOnly && !watchlist.has(f.id)) return false;
    return true;
  });

  if (smartQuery) {
    const scored = [];
    for (const f of results) if (f.vi != null) scored.push([similarity(f.vi), f]);
    scored.sort((a, b) => b[0] - a[0]);
    results = scored.slice(0, SMART_LIMIT).map(([sc, f]) => ((f._score = sc), f));
    $("#count").textContent = t("smartResults", num(results.length));
    $("#closeFilters").textContent = t("showN", num(results.length));
    $("#empty").hidden = results.length > 0;
    $("#empty").textContent = t("empty");
    $("#grid").innerHTML = ""; shown = 0; renderMore();
    if (writeHash) writeHashState();
    return;
  }
  const by = {
    added: (f) => (S.removed ? lastRemoval(f, cc) : newestAdd(f, cc)) || "0",
    imdb: (f) => f.ir ?? -1, tmdb: (f) => f.tr ?? -1, rt: (f) => f.tm ?? -1, yearDesc: (f) => f.y ?? -1, yearAsc: (f) => -(f.y ?? 9999),
    countries: (f) => f._n,
    lenAsc: (f) => -(f.rt || 99999), lenDesc: (f) => f.rt || -1,
  };
  if (S.coming) results.sort((a, b) => (a.cs < b.cs ? -1 : a.cs > b.cs ? 1 : titleOf(a).localeCompare(titleOf(b), UI)));
  else if (S.sort === "title") results.sort((a, b) => titleOf(a).localeCompare(titleOf(b), UI));
  else { const key = by[S.sort] || by.added; results.sort((a, b) => { const x = key(a), y = key(b); return x < y ? 1 : x > y ? -1 : (b.ir ?? 0) - (a.ir ?? 0); }); }

  $("#count").textContent = S.coming ? t("comingCount", num(results.length)) : t("films", num(results.length));
  $("#empty").textContent = emptyMessage();
  $("#closeFilters").textContent = t("showN", num(results.length));
  $("#empty").hidden = results.length > 0;
  $("#grid").innerHTML = "";
  shown = 0;
  renderMore();
  if (writeHash) writeHashState();
}

// Coming soon: its own view, every announced film by date (MubiMap style), independent of search/filters
function renderComing() {
  const q = norm(S.q);
  results = FILMS.filter((f) => f.cs && (!q || f._s.includes(q))).sort((a, b) => (a.cs < b.cs ? -1 : a.cs > b.cs ? 1 : titleOf(a).localeCompare(titleOf(b), UI)));
  shown = results.length;
  $("#count").textContent = t("comingCount", num(results.length));
  $("#closeFilters").textContent = t("showN", num(results.length));
  $("#empty").hidden = results.length > 0;
  $("#empty").textContent = results.length ? "" : S.q.trim() ? t("empty") : t("comingEmpty");
  $("#grid").innerHTML = `<p class="cs-note">${esc(t("comingNote"))}</p>` + results.map((f) => {
    const rating = f.ir ? `<span class="score">★ ${f.ir.toFixed(1)}</span>` : f.tr ? `<span class="score">★ ${f.tr.toFixed(1)}</span>` : "";
    const orig = UI === "he" && f.ht ? f.t : f.ot && f.ot !== f.t ? f.ot : "";
    return `<button class="cs-row" data-id="${f.id}">
      ${f.p ? `<img loading="lazy" src="${IMG}w154${f.p}" alt="">` : `<span class="cs-ph"></span>`}
      <span class="cs-body">
        <span class="cs-title" dir="auto">${esc(titleOf(f))}</span>
        ${orig ? `<span class="cs-orig" dir="auto">${esc(orig)}</span>` : ""}
        <span class="cs-meta">${[f.y, f.rt ? `${f.rt} ${t("min")}` : null, (f.d || []).join(", ")].filter(Boolean).map(esc).join(" · ")}${rating ? " · " + rating : ""}</span>
        ${f._n ? `<span class="cs-already">${esc(t("alreadyOn", f._n))}</span>` : ""}
      </span>
      <span class="cs-when">${esc(t("comingFromWord"))}<strong>${esc(fmtDayMonth(f.cs))}</strong></span>
    </button>`;
  }).join("");
}

// why a view is empty: tracking only just started, an empty watchlist, or simply no match
function emptyMessage() {
  const started = fmtDate(Object.values(DATA.region_baseline || {}).sort()[0] || DATA.data_date);
  const base = DATA.region_baseline || {};
  if (S.added && !FILMS.some((f) => f.na || Object.entries(f.av).some(([c, d]) => d > (base[c] || "")))) return t("noAddsYet", started);
  if (S.removed && !FILMS.some((f) => Object.keys(f.rm).length)) return t("noRemovalsYet", started);
  if (S.watchlistOnly && !watchlist.size) return t("watchlistEmpty");
  return t("empty");
}

function renderMore() {
  if (!DATA || S.coming || shown >= results.length) return;
  const cc = S.availIn;
  const recent = daysAgo(30);
  const html = results.slice(shown, shown + PAGE).map((f) => {
    const add = newestAdd(f, cc), rm = S.removed ? lastRemoval(f, cc) : "";
    const flag = S.coming && f.cs ? `<span class="badge soon">${esc(fmtShort2(f.cs))}</span>` : rm ? `<span class="badge gone">${esc(t("gone", fmtShort(rm)))}</span>` : add && add >= recent ? `<span class="badge new">${t("isNew")}</span>` : `<span></span>`;
    const info = watched.has(f.id) ? `<span class="badge seen">${t("seen")}</span>` : f._n ? `<span class="badge">${esc(t("countries", f._n))}</span>` : "";
    return `<button class="card" data-id="${f.id}">
      <div class="poster">${f.p ? `<img loading="lazy" src="${IMG}w342${f.p}" alt="">` : `<div class="ph">${esc(f.ot || f.t)}</div>`}
        <div class="badges">${info}${flag}</div></div>
      <h3 dir="auto">${esc(titleOf(f))}</h3>
      <div class="sub">${[f.y, f.rt ? `${f.rt} ${t("min")}` : null, (f.d || [])[0]].filter(Boolean).map(esc).join(" · ")}</div>
      ${f.cs ? `<div class="cs-date">${esc(t("comingShort", fmtDayMonth(f.cs)))}</div>` : ""}
      <div class="rate">${f.ir ? `<span>IMDb <b class="score">${f.ir.toFixed(1)}</b></span>` : ""}${f.tr ? `<span>TMDB <b class="score">${f.tr.toFixed(1)}</b></span>` : ""}${f.tm != null ? `<span title="Rotten Tomatoes">🍅 <b class="score">${f.tm}%</b></span>` : ""}</div>
    </button>`;
  }).join("");
  $("#grid").insertAdjacentHTML("beforeend", html);
  shown += PAGE;
}

// ---------- detail
// moving between films inside the window: arrows / keyboard on desktop, swipe on phones.
// The order is the list on screen (search + filters + sort, or the Coming Soon list).
let navIndex = -1;
const isRtl = () => document.documentElement.dir === "rtl";
function navStep(dir) {
  const n = navIndex + dir;
  if (navIndex < 0 || n < 0 || n >= results.length) return;
  navIndex = n;
  openDetail(results[n].id, { keepNav: true });
  $("#detail").scrollTop = 0;
}
// a step "to the right" goes forward in English and back in Hebrew
const sideStep = (side) => (side === "right" ? 1 : -1) * (isRtl() ? -1 : 1);
function updateNavButtons() {
  for (const b of $$(".navbtn")) {
    const n = navIndex + sideStep(b.dataset.side);
    b.disabled = navIndex < 0 || n < 0 || n >= results.length;
  }
}

async function openDetail(id, opts = {}) {
  const f = FILMS.find((x) => x.id === id);
  if (!f) return;
  if (!opts.keepNav) navIndex = results.findIndex((x) => x.id === id);
  openFilm = f;
  renderDetail(f);
  if (!$("#detail").open) $("#detail").showModal();
  updateNavButtons();
  if (!overviews) {
    try { overviews = await (await fetch("data/overviews.json", { cache: "no-cache" })).json(); } catch { overviews = {}; }
    if ($("#detail").open) renderDetail(openFilm);
  }
}

function renderDetail(f) {
  const ov = overviews ? overviews[f.id] || {} : null;
  const text = ov == null ? t("synLoading") : (UI === "he" ? ov.he || ov.en : ov.en || ov.he) || t("noSyn");
  const recent = daysAgo(30);
  const coll = (a, b) => country(a).localeCompare(country(b), UI);
  const av = Object.entries(f.av).sort((a, b) => (a[0] === mine ? -1 : b[0] === mine ? 1 : coll(a[0], b[0])));
  // Denmark and Israel always first (available or not), then up to 6 main countries; the rest behind "more"
  const tag = (c, d) => {
    const isNew = d > ((DATA.region_baseline || {})[c] || "") && d >= recent;
    return `<span class="tag ${c === mine ? "mine" : ""} ${isNew ? "new" : ""}" title="${isNew ? esc(t("addedOn", fmtDate(d))) : ""}">${esc(country(c))}${isNew ? t("newTag") : ""}</span>`;
  };
  const rank = (c) => { const i = MAIN_COUNTRIES.indexOf(c); return i < 0 ? 999 : i; };
  const watch = WATCH_COUNTRIES.map((c) => (f.av[c] ? tag(c, f.av[c]) : `<span class="tag off">${esc(t("notIn", country(c)))}</span>`));
  const rest = av.filter(([c]) => !WATCH_COUNTRIES.includes(c)).sort((a, b) => rank(a[0]) - rank(b[0]) || coll(a[0], b[0]));
  const first = rest.slice(0, 8 - WATCH_COUNTRIES.length), hidden = rest.slice(8 - WATCH_COUNTRIES.length);
  const avTags = watch.join("") + first.map(([c, d]) => tag(c, d)).join("") +
    (hidden.length ? `<span class="tags-more" hidden>${hidden.map(([c, d]) => tag(c, d)).join("")}</span>
      <button class="tag more" type="button" data-more>${esc(t("moreCountries", hidden.length))}</button>` : "");
  const rmTags = Object.entries(f.rm).map(([c, d]) => `<span class="tag gone" title="${esc(t("leftOn", fmtDate(d)))}">${esc(country(c))}</span>`).join("");
  const title = titleOf(f);
  const others = UI === "he" ? [f.ht ? f.t : null, f.ot !== f.t ? f.ot : null] : [f.ot !== f.t ? f.ot : null];
  const origLine = others.filter(Boolean).join(" / ");
  const langs = [...new Set([f.ol, ...(f.l || [])])].filter(Boolean).map(language);
  const q = encodeURIComponent(f.ot || f.t);
  $("#detailBody").innerHTML = `<div class="d">
    <div><div class="poster">${f.p ? `<img src="${IMG}w500${f.p}" alt="">` : `<div class="ph">${esc(f.ot || f.t)}</div>`}</div></div>
    <div>
      <h2 dir="auto">${esc(title)}</h2>
      ${origLine ? `<p class="orig" dir="auto">${esc(origLine)}</p>` : ""}
      <div class="facts">
        ${f.y ? `<span><b>${f.y}</b></span>` : ""}${f.rt ? `<span><b>${f.rt}</b> ${t("min")}</span>` : ""}
        ${f.ir ? `<span>IMDb <b class="score">${f.ir.toFixed(1)}</b> (${num(f.iv || 0)})</span>` : ""}
        ${f.tr ? `<span>TMDB <b class="score">${f.tr.toFixed(1)}</b> (${num(f.tv || 0)})</span>` : ""}
        ${f.tm != null ? `<span>Rotten Tomatoes 🍅 <b class="score">${f.tm}%</b></span>` : ""}
        ${f.mc != null ? `<span>Metacritic <b class="score">${f.mc}</b></span>` : ""}
      </div>
      ${f.cs ? `<div class="soon-banner">${esc(t("comingFrom", fmtDate(f.cs)))}</div>` : ""}
      ${!f.cs && f.na ? `<div class="arrived-line">${esc(t("arrivedOn", fmtDate(f.na)))}</div>` : ""}
      ${f.yt ? `<button class="trailer" type="button" data-yt="${esc(f.yt)}" aria-label="${esc(t("playTrailer"))}">
        <img src="https://i.ytimg.com/vi/${esc(f.yt)}/hqdefault.jpg" alt="" loading="lazy">
        <span class="play" aria-hidden="true"></span><span class="trailer-label">▶ ${esc(t("trailer"))}</span></button>` : ""}
      <p class="ov" dir="auto">${esc(text)}</p>
      ${reviewsHtml(f)}
      <dl>
        ${f.d?.length ? `<dt>${t("dirBy")}</dt><dd>${f.d.map(esc).join(", ")}</dd>` : ""}
        ${f.c?.length ? `<dt>${t("cast")}</dt><dd>${f.c.slice(0, 8).map(esc).join(", ")}</dd>` : ""}
        ${f.pc?.length ? `<dt>${t("prodCountries")}</dt><dd>${f.pc.map(country).map(esc).join(", ")}</dd>` : ""}
        ${langs.length ? `<dt>${t("languages")}</dt><dd>${langs.map(esc).join(", ")}</dd>` : ""}
        ${f.g?.length ? `<dt>${t("genreL")}</dt><dd>${f.g.map(genre).map(esc).join(", ")}</dd>` : ""}
      </dl>
      ${av.length ? `<div class="section-title">${t("availInN", av.length)}</div><div class="tags">${avTags}</div>` : `<div class="section-title">${t("notNow")}</div>`}
      ${rmTags ? `<div class="section-title">${t("leftTitle")}</div><div class="tags">${rmTags}</div>` : ""}
      <div class="actions">
        <a class="btn primary" href="https://mubi.com/search/films?query=${q}" target="_blank" rel="noopener">${t("searchMubi")}</a>
        <button class="btn ${watched.has(f.id) ? "on" : ""}" data-toggle="watched">${watched.has(f.id) ? t("watchedOn") : t("markWatched")}</button>
        <button class="btn ${watchlist.has(f.id) ? "on" : ""}" data-toggle="watchlist">${watchlist.has(f.id) ? t("inWl") : t("addWl")}</button>
        <a class="btn" href="https://www.themoviedb.org/movie/${f.id}" target="_blank" rel="noopener">TMDB</a>
        ${f.im ? `<a class="btn" href="https://www.imdb.com/title/${f.im}/" target="_blank" rel="noopener">IMDb</a>` : ""}
        <a class="btn" href="https://letterboxd.com/tmdb/${f.id}/" target="_blank" rel="noopener">Letterboxd</a>
      </div>
      <div class="actions share">
        <a class="btn wa" href="https://wa.me/?text=${encodeURIComponent(shareText(f))}" target="_blank" rel="noopener">${t("shareWa")}</a>
        <button class="btn ghost" data-copy>${t("copyLink")}</button>
      </div>
    </div>
    <div class="d-related">${relatedHtml(f)}</div></div>`;
  const more = $("#detailBody [data-more]");
  if (more) more.addEventListener("click", () => { $("#detailBody .tags-more").hidden = false; more.remove(); });
  $$("#detailBody [data-spoiler]").forEach((b) => b.addEventListener("click", () => {
    $(`#detailBody [data-spoiler-text="${b.dataset.spoiler}"]`).hidden = false;
    b.closest(".rv-spoiler").remove();
  }));
  $$("#detailBody [data-rel]").forEach((b) => b.addEventListener("click", () => {
    openDetail(+b.dataset.rel, { keepNav: true });
    $("#detail").scrollTop = 0;
  }));
  const tr = $("#detailBody .trailer");
  if (tr) tr.addEventListener("click", () => {
    const frame = document.createElement("iframe");
    frame.className = "trailer-frame";
    frame.src = `https://www.youtube-nocookie.com/embed/${encodeURIComponent(tr.dataset.yt)}?autoplay=1&rel=0&modestbranding=1&hl=${UI}`;
    frame.title = t("trailer");
    frame.allow = "autoplay; encrypted-media; picture-in-picture; fullscreen";
    frame.allowFullscreen = true;
    tr.replaceWith(frame);
  });
  $("[data-copy]").addEventListener("click", async (e) => {
    const b = e.currentTarget;
    try { await navigator.clipboard.writeText(filmLink(f)); }
    catch { const i = document.createElement("textarea"); i.value = filmLink(f); document.body.append(i); i.select(); document.execCommand("copy"); i.remove(); }
    b.textContent = t("copied");
    setTimeout(() => { if (b.isConnected) b.textContent = t("copyLink"); }, 2000);
  });
  $$("[data-toggle]").forEach((b) => b.addEventListener("click", () => {
    const set = b.dataset.toggle === "watched" ? watched : watchlist;
    set.has(f.id) ? set.delete(f.id) : set.add(f.id);
    store.set(b.dataset.toggle, [...set]);
    renderDetail(f);
    const keep = shown; run(false); while (!S.coming && shown < keep && shown < results.length) renderMore();
  }));
}

// ---------- smart search (meaning-based, runs in the browser)
const SMART_LIMIT = 120;

function renderSmartStatus() {
  const el = $("#smartStatus");
  if (!el) return;
  const msg = !S.smart ? "" : smartState === "loading" ? t("smartLoading", smartPct) : smartState === "thinking" ? t("smartThinking")
    : smartState === "fail" ? t("smartFail") : smartState === "nodata" ? t("smartNoData") : smartState === "ready" ? t("smartReady") : "";
  el.textContent = msg;
  el.hidden = !msg;
  el.classList.toggle("err", smartState === "fail" || smartState === "nodata");
}
function setSmart(state) { smartState = state; renderSmartStatus(); }

function ensureSmart() {
  if (smartLoad) return smartLoad;
  if (!DATA?.embed?.count) { setSmart("nodata"); return Promise.resolve(false); }
  setSmart("loading");
  smartLoad = (async () => {
    try {
      const [buf, emb] = await Promise.all([
        fetch("data/vectors.bin", { cache: "no-cache" }).then((r) => { if (!r.ok) throw new Error("vectors " + r.status); return r.arrayBuffer(); }),
        loadEmbedder(),
      ]);
      vectors = new Int8Array(buf);
      embedder = emb;
      setSmart("ready");
      return true;
    } catch (e) {
      console.error("smart search:", e);
      smartLoad = null;
      setSmart("fail");
      return false;
    }
  })();
  return smartLoad;
}

async function loadEmbedder() {
  if (window.MGE_EMBEDDER_OVERRIDE) return window.MGE_EMBEDDER_OVERRIDE;  // used by tests
  const { pipeline, env } = await import("https://cdn.jsdelivr.net/npm/@huggingface/transformers@3");
  env.allowLocalModels = false;
  const files = {};
  const extract = await pipeline("feature-extraction", DATA.embed.model, {
    dtype: DATA.embed.dtype,
    progress_callback: (p) => {
      if (p.status !== "progress" || !p.total) return;
      files[p.file] = [p.loaded, p.total];
      const [l, tt] = Object.values(files).reduce((a, [x, y]) => [a[0] + x, a[1] + y], [0, 0]);
      const pct = Math.round((100 * l) / tt);
      if (pct !== smartPct) { smartPct = pct; renderSmartStatus(); }
    },
  });
  return async (text) => (await extract("query: " + text, { pooling: "mean", normalize: true })).data;
}

async function requestEmbed(text) {
  const my = ++embedSeq;
  if (!(await ensureSmart())) { return; }
  setSmart("thinking");
  try {
    const v = await embedder(text);
    if (my !== embedSeq) return;          // a newer query arrived meanwhile
    qVec = v; qVecFor = text;
    setSmart("ready");
    run(false);
  } catch (e) {
    console.error("smart search:", e);
    if (my === embedSeq) setSmart("fail");
  }
}

function similarity(vi) {
  const d = DATA.embed.dim, off = vi * d;
  let s = 0;
  for (let i = 0; i < d; i++) s += qVec[i] * vectors[off + i];
  return s / 127;
}

// ---------- sharing
const filmLink = (f) => `${location.origin}${location.pathname}#film=${f.id}`;
function shareText(f) {
  const head = [titleOf(f), f.y ? `(${f.y})` : ""].filter(Boolean).join(" ");
  const dir = f.d?.length ? `${t("dirBy")}: ${f.d.join(", ")}` : "";
  const n = Object.keys(f.av).length;
  return [head, dir, n ? t("shareAvail", n) : "", filmLink(f)].filter(Boolean).join("\n");
}
function openFromHash(id = +new URLSearchParams(location.hash.slice(1)).get("film")) {
  if (id && FILMS.some((f) => f.id === id)) openDetail(id);
}

// countries always shown first in a film's availability, then the main ones in this order
const WATCH_COUNTRIES = ["DK", "IL"];
const MAIN_COUNTRIES = ["GB", "US", "DE", "TR", "CA", "JP", "FR", "ES", "IT", "AU", "NL", "SE", "BR", "MX", "IN", "IE", "BE", "AT", "CH", "NO"];

// ---------- reviews by chosen Letterboxd members
// personal headings for particular members (by Letterboxd username)
const REVIEW_TITLES = { lassewjensen: { he: "מה אמר לסה הגדול?", en: "What did Lasse say?" } };
function stars(r) {
  if (r == null) return "";
  return "★".repeat(Math.floor(r)) + (r % 1 ? "½" : "");
}
function reviewsHtml(f) {
  if (!f.rv?.length) return "";
  return f.rv.map((v, i) => {
    const meta = [v.d ? fmtDate(v.d) : "", v.lk ? `♥ ${t("liked")}` : "", v.rw ? t("rewatch") : ""].filter(Boolean).map(esc).join(" · ");
    const body = v.x
      ? v.s
        ? `<div class="rv-spoiler"><p class="muted">${esc(t("spoilerWarn"))}</p><button class="btn ghost" type="button" data-spoiler="${i}">${esc(t("showSpoiler"))}</button></div>
           <div class="rv-text" data-spoiler-text="${i}" hidden dir="auto">${v.x.split("\n\n").map((p) => `<p>${esc(p)}</p>`).join("")}</div>`
        : `<div class="rv-text" dir="auto">${v.x.split("\n\n").map((p) => `<p>${esc(p)}</p>`).join("")}</div>`
      : `<p class="muted rv-only">${esc(t(v.r != null ? "ratedOnly" : "watchedOnly"))}</p>`;
    return `<div class="review">
      <div class="rv-head"><span class="rv-name">${esc(v.x ? REVIEW_TITLES[v.un]?.[UI] || t("saidTitle", v.u) : t("onLbTitle", v.u))}</span>${v.r != null ? `<span class="rv-stars" title="${v.r}/5">${stars(v.r)}</span>` : ""}</div>
      ${meta ? `<div class="rv-meta">${meta}</div>` : ""}
      ${body}
      ${v.l ? `<a class="rv-link" href="${esc(v.l)}" target="_blank" rel="noopener">${esc(t("onLb"))} ↗</a>` : ""}
    </div>`;
  }).join("");
}

// ---------- related films: same director / same actors, currently on MUBI somewhere
let PEOPLE = null;
function peopleIndex() {
  if (PEOPLE) return PEOPLE;
  PEOPLE = { d: new Map(), c: new Map() };
  for (const f of FILMS) {
    if (!f._n) continue;
    for (const d of f.d || []) (PEOPLE.d.get(d) || PEOPLE.d.set(d, []).get(d)).push(f);
    for (const a of (f.c || []).slice(0, 8)) (PEOPLE.c.get(a) || PEOPLE.c.set(a, []).get(a)).push(f);
  }
  return PEOPLE;
}
function relatedFilms(f) {
  const idx = peopleIndex(), byRating = (a, b) => (b.ir ?? b.tr ?? 0) - (a.ir ?? a.tr ?? 0);
  const groups = [];
  const seen = new Set([f.id]);
  for (const d of (f.d || []).slice(0, 2)) {
    const list = (idx.d.get(d) || []).filter((x) => !seen.has(x.id)).sort(byRating).slice(0, 14);
    list.forEach((x) => seen.add(x.id));
    if (list.length) groups.push({ title: t("moreBy", d), films: list.map((x) => [x, null]) });
  }
  const withCast = new Map();
  for (const a of (f.c || []).slice(0, 6)) {
    for (const x of idx.c.get(a) || []) {
      if (seen.has(x.id)) continue;
      (withCast.get(x) || withCast.set(x, []).get(x)).push(a);
    }
  }
  const castList = [...withCast.entries()].sort((a, b) => b[1].length - a[1].length || byRating(a[0], b[0])).slice(0, 14);
  if (castList.length) groups.push({ title: t("moreWith"), films: castList.map(([x, names]) => [x, names.join(", ")]) });
  return groups;
}
function relatedHtml(f) {
  return relatedFilms(f).map((g) => `<div class="section-title rel-title">${esc(g.title)}</div>
    <div class="related">${g.films.map(([x, note]) => `<button class="rel" type="button" data-rel="${x.id}">
      ${x.p ? `<img loading="lazy" src="${IMG}w154${x.p}" alt="">` : `<span class="rel-ph">${esc(x.ot || x.t)}</span>`}
      <span class="rel-t" dir="auto">${esc(titleOf(x))}</span>
      <span class="rel-m">${[x.y, x.rt ? `${x.rt} ${t("min")}` : null, note].filter(Boolean).map(esc).join(" · ")}</span>
      ${x.ir || x.tr || x.tm != null ? `<span class="rel-r">${x.ir ? `<span dir="ltr">IMDb <b class="score">${x.ir.toFixed(1)}</b></span>` : ""}${x.tr ? `<span dir="ltr">TMDB <b class="score">${x.tr.toFixed(1)}</b></span>` : ""}${x.tm != null ? `<span dir="ltr">🍅 <b class="score">${x.tm}%</b></span>` : ""}</span>` : ""}
      ${x.av[mine] ? `<span class="rel-mine">${esc(t("inMine", country(mine)))}</span>` : ""}
    </button>`).join("")}</div>`).join("");
}

// ---------- Letterboxd import (watched.csv / diary.csv / ratings.csv)
function importLetterboxd(e) {
  const file = e.target.files[0];
  if (!file) return;
  const reader = new FileReader();
  reader.onload = () => {
    const rows = parseCSV(reader.result);
    const head = rows.shift() || [];
    const iName = head.indexOf("Name"), iYear = head.indexOf("Year");
    if (iName < 0) { $("#lbStatus").textContent = t("lbBad"); return; }
    const idx = new Map();
    for (const f of FILMS) for (const ti of [f.t, f.ot]) if (ti) idx.set(norm(ti) + "|" + (f.y || ""), f.id);
    let matched = 0;
    for (const r of rows) {
      const n = norm(r[iName]), y = +r[iYear];
      const id = idx.get(n + "|" + (r[iYear] || "")) ?? idx.get(n + "|" + (y - 1)) ?? idx.get(n + "|" + (y + 1));
      if (id != null && !watched.has(id)) { watched.add(id); matched++; }
    }
    store.set("watched", [...watched]);
    $("#lbStatus").textContent = t("lbDone", num(rows.length), num(matched));
    run(false);
  };
  reader.readAsText(file);
}
function parseCSV(text) {
  const rows = []; let row = [], cur = "", q = false;
  for (let i = 0; i < text.length; i++) {
    const ch = text[i];
    if (q) { if (ch === '"') { if (text[i + 1] === '"') { cur += '"'; i++; } else q = false; } else cur += ch; }
    else if (ch === '"') q = true;
    else if (ch === ",") { row.push(cur); cur = ""; }
    else if (ch === "\n" || ch === "\r") { if (ch === "\r" && text[i + 1] === "\n") i++; row.push(cur); rows.push(row); row = []; cur = ""; }
    else cur += ch;
  }
  if (cur || row.length) { row.push(cur); rows.push(row); }
  return rows.filter((r) => r.some((c) => c !== ""));
}

// ---------- URL hash (shareable searches)
function writeHashState() {
  const p = new URLSearchParams();
  for (const [k, v] of Object.entries(S)) if (v !== DEFAULTS[k] && v !== "") p.set(k, v === true ? "1" : v);
  const h = p.toString();
  if (("#" + h) !== location.hash && !(h === "" && location.hash === "")) history.replaceState(null, "", h ? "#" + h : location.pathname);
}
function readHash() {
  const p = new URLSearchParams(location.hash.slice(1));
  S = { ...DEFAULTS };
  for (const [k, v] of p) if (k in DEFAULTS) S[k] = typeof DEFAULTS[k] === "boolean" ? v === "1" : v;
}

// ---------- utils
function esc(s) { return String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c])); }
function debounce(fn, ms) { if (!ms) return fn; let tm; return (...a) => { clearTimeout(tm); tm = setTimeout(() => fn(...a), ms); }; }
function fmtDate(d) { return new Date(d + "T12:00:00").toLocaleDateString(LOCALE(), { day: "numeric", month: "long", year: "numeric" }); }
function fmtShort2(d) { return new Date(d + "T12:00:00").toLocaleDateString(LOCALE(), { day: "numeric", month: "short" }); }
function fmtDayMonth(d) { return new Date(d + "T12:00:00").toLocaleDateString(LOCALE(), { day: "numeric", month: "long" }); }
function fmtShort(d) { return new Date(d + "T12:00:00").toLocaleDateString(LOCALE(), { day: "numeric", month: "numeric" }); }
