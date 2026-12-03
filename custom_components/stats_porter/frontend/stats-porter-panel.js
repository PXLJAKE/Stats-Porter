/*
 * Stats Porter page.
 *
 * Plain web component without a build step: small, fast and easy to audit.
 * It only talks to Home Assistant through the stats_porter/* commands.
 */

const TEXT = {
  de: {
    title: "Stats Porter",
    tabExport: "Exportieren",
    tabImport: "Importieren",
    tabFix: "Korrigieren",
    whatTitle: "Was wird hier exportiert?",
    whatBody:
      "Home Assistant speichert für Sensoren mit Messwerten (z. B. Temperatur, Leistung, Zählerstände) dauerhaft einen Wert pro Stunde: die Langzeitstatistik. Daraus entstehen das Energie-Dashboard und die Statistik-Diagramme. Sie wird nie automatisch gelöscht. Hier holst du diese Werte als Datei heraus, z. B. für Excel oder als Sicherung.",
    step1: "1. Was?",
    step2: "2. Welcher Zeitraum?",
    step3: "3. Wie soll die Datei aussehen?",
    search: "Suchen …",
    allAreas: "Alle Bereiche",
    noArea: "Ohne Bereich",
    allKinds: "Alle Arten",
    meters: "Zähler (Verbrauch)",
    measurements: "Messwerte (Durchschnitt)",
    selectVisible: "Alle sichtbaren auswählen",
    clear: "Auswahl leeren",
    selected: "ausgewählt",
    none: "Keine Statistiken gefunden.",
    loading: "Lade …",
    meterHint: "Zähler",
    range: "Zeitraum",
    presets: {
      today: "Heute",
      yesterday: "Gestern",
      last_7_days: "Letzte 7 Tage",
      this_month: "Dieser Monat",
      last_month: "Letzter Monat",
      this_year: "Dieses Jahr",
      last_year: "Letztes Jahr",
      custom: "Eigener Zeitraum",
    },
    from: "Von",
    to: "Bis (nicht mehr enthalten)",
    period: "Auflösung",
    periods: { "5minute": "5 Minuten", hour: "Stunde", day: "Tag", week: "Woche", month: "Monat" },
    periodHint:
      "Ein Wert pro gewähltem Zeitabschnitt. 5-Minuten-Werte hebt Home Assistant nur 10 Tage lang auf, alles andere für immer.",
    layout: "Aufbau",
    layoutWide: "Eine Spalte pro Sensor",
    layoutWideHint:
      "Am einfachsten für Excel-Diagramme. Bei Zählern steht dort der Verbrauch im Zeitabschnitt, bei Messwerten der Durchschnitt.",
    layoutLong: "Eine Zeile pro Wert",
    layoutLongHint:
      "Enthält alles (Durchschnitt, Minimum, Maximum, Zählerstand, Summe) mit genauer Zeitzone. Dieses Format kann Stats Porter später wieder importieren.",
    format: "Dateityp",
    csvStyle: "CSV für",
    csvDe: "deutsches Excel (; und Komma)",
    csvEn: "englisches Excel (, und Punkt)",
    preview: "Vorschau",
    download: "Herunterladen",
    rows: "Zeilen",
    previewOf: "Vorschau der ersten Zeilen von",
    pickFirst: "Wähle mindestens eine Statistik aus.",
    rangeWrong: "Der Start muss vor dem Ende liegen.",
    tooLarge: (rows) =>
      `Das wären ${rows} Zeilen, zu viel für kleine Geräte wie einen Raspberry Pi. Wähle eine gröbere Auflösung (z. B. Tag statt Stunde) oder einen kürzeren Zeitraum.`,
    empty: "In diesem Zeitraum gibt es keine Werte für die Auswahl.",
    error: "Das hat nicht geklappt:",
    started: "Download gestartet.",
    actionHint:
      "Tipp: Mit der Aktion „Stats Porter: Statistiken exportieren“ kann eine Automation das jeden Monat automatisch machen. Die Datei landet dann im Ordner stats_porter in deinem Konfigurationsordner.",
  },
  en: {
    title: "Stats Porter",
    tabExport: "Export",
    tabImport: "Import",
    tabFix: "Fix",
    whatTitle: "What is exported here?",
    whatBody:
      "For sensors with measurements (e.g. temperature, power, meter readings) Home Assistant permanently keeps one value per hour: the long-term statistics. The energy dashboard and statistics graphs are built from them. They are never deleted automatically. Here you get these values as a file, e.g. for Excel or as a backup.",
    step1: "1. What?",
    step2: "2. Which time range?",
    step3: "3. What should the file look like?",
    search: "Search …",
    allAreas: "All areas",
    noArea: "No area",
    allKinds: "All kinds",
    meters: "Meters (consumption)",
    measurements: "Measurements (average)",
    selectVisible: "Select all shown",
    clear: "Clear selection",
    selected: "selected",
    none: "No statistics found.",
    loading: "Loading …",
    meterHint: "meter",
    range: "Time range",
    presets: {
      today: "Today",
      yesterday: "Yesterday",
      last_7_days: "Last 7 days",
      this_month: "This month",
      last_month: "Last month",
      this_year: "This year",
      last_year: "Last year",
      custom: "Custom range",
    },
    from: "From",
    to: "To (not included)",
    period: "Resolution",
    periods: { "5minute": "5 minutes", hour: "Hour", day: "Day", week: "Week", month: "Month" },
    periodHint:
      "One value per chosen period. Home Assistant keeps 5-minute values for 10 days only, everything else forever.",
    layout: "Layout",
    layoutWide: "One column per sensor",
    layoutWideHint:
      "Easiest for Excel charts. Meters show the consumption in the period, measurements the average.",
    layoutLong: "One row per value",
    layoutLongHint:
      "Contains everything (mean, minimum, maximum, meter reading, sum) with the exact time zone. Stats Porter can import this format again later.",
    format: "File type",
    csvStyle: "CSV for",
    csvDe: "German Excel (; and comma)",
    csvEn: "English Excel (, and dot)",
    preview: "Preview",
    download: "Download",
    rows: "rows",
    previewOf: "Preview of the first rows of",
    pickFirst: "Choose at least one statistic.",
    rangeWrong: "The start has to be before the end.",
    tooLarge: (rows) =>
      `That would be ${rows} rows, too much for small devices like a Raspberry Pi. Choose a coarser resolution (e.g. day instead of hour) or a shorter time range.`,
    empty: "There are no values for the selection in this time range.",
    error: "That did not work:",
    started: "Download started.",
    actionHint:
      "Tip: with the action “Stats Porter: Export statistics” an automation can do this every month. The file is then saved in the folder stats_porter in your config folder.",
  },
};

const KINDS = ["mean", "state", "delta", "sum"];

const lineList = (p) => (p.lines?.length ? ` (${p.lines.join(", ")}${p.count > p.lines.length ? " …" : ""})` : "");

const IMPORT_TEXT = {
  de: {
    importWhatTitle: "Was passiert beim Import?",
    importWhatBody:
      "Du lädst eine Datei mit Werten hoch, z. B. alte Zählerstände aus Excel, einen Export von Stats Porter oder eine Datei für die Integration „Import Statistics“. Stats Porter prüft alles und zeigt dir vorher genau, was sich ändert. Erst wenn du auf „Importieren“ drückst, wird etwas geschrieben. Davor wird automatisch eine Sicherung angelegt, die du unten mit einem Klick zurückholen kannst.",
    importStep1: "1. Datei wählen",
    dropHint: "CSV oder Excel (XLSX) hierher ziehen oder klicken zum Auswählen",
    uploading: "Datei wird gelesen …",
    fileInfo: (name, rows) => `${name}: ${rows} Zeilen gefunden.`,
    modeMulti: "Die Datei enthält eine Spalte statistic_id. Jede Zeile weiß selbst, zu welcher Statistik sie gehört.",
    modeSingle: "Die Datei hat eine Zeitspalte und Werte. Wähle unten, wohin die Werte sollen.",
    sampleTitle: "So sieht der Anfang der Datei aus",
    importStep2: "2. Wohin und was bedeuten die Zahlen?",
    target: "Statistik",
    targetHint: "Eine vorhandene Statistik aus der Liste oder eine neue Kennung wie stats_porter:alter_zaehler.",
    valueColumn: "Spalte mit den Werten",
    kind: "Die Zahlen sind …",
    kindAuto: "automatisch erkennen",
    kinds: {
      mean: "Messwerte (z. B. Temperatur), ein Durchschnitt pro Stunde",
      state: "Zählerstände, wie auf dem Zähler abgelesen",
      delta: "Verbrauch pro Zeile (z. B. kWh in dieser Stunde oder an diesem Tag)",
      sum: "genaue Werte aus Stats Porter (Summe und Zählerstand)",
    },
    kindHint:
      "Zählerstände und Verbrauch rechnet Stats Porter selbst in die laufende Summe um, die das Energie-Dashboard braucht. Werte, die nicht auf einer vollen Stunde liegen, kommen in die Stunde, in der sie liegen.",
    unit: "Einheit",
    unitHint: "Nur nötig bei einer neuen Statistik, z. B. kWh, m³ oder °C.",
    importStep3: "3. Prüfung",
    newStat: "neu",
    hours: "Stunden",
    rangeText: (first, last) => `${first} bis ${last}`,
    replaced: (n) => `${n} vorhandene Stunden werden ersetzt.`,
    chartBefore: "bisher",
    chartAfter: "nach dem Import",
    chartMeter: "Verbrauch pro Stunde",
    chartMean: "Wert pro Stunde",
    pickTarget: "Wähle zuerst die Statistik, in die importiert werden soll.",
    allGood: "Keine Probleme gefunden.",
    importButton: "Importieren",
    confirmText: (n) =>
      `${n} Stunden werden jetzt geschrieben. Vorher wird eine Sicherung angelegt, die du unten rückgängig machen kannst.`,
    confirmButton: "Ja, jetzt importieren",
    cancel: "Abbrechen",
    blocked: "Behebe zuerst die rot markierten Punkte in der Datei und lade sie neu hoch.",
    imported: (n) => `Fertig: ${n} Stunden importiert. Die Sicherung findest du unten.`,
    backupsTitle: "Sicherungen vor früheren Änderungen",
    backupsNone: "Noch keine Importe.",
    undo: "Rückgängig",
    undone: "zurückgeholt",
    undoDone: "Der Stand vor dem Import ist wiederhergestellt.",
    levels: { error: "Fehler", warning: "Achtung", info: "Hinweis" },
    issues: {
      bad_time: (p) => `${p.count} Zeilen haben kein lesbares Datum${lineList(p)}.`,
      bad_number: (p) => `${p.count} Zeilen haben keine lesbare Zahl${lineList(p)}.`,
      kind_mismatch: (p) =>
        p.meter
          ? "Diese Statistik ist ein Zähler. Wähle „Zählerstände“, „Verbrauch“ oder „genaue Werte“."
          : "Diese Statistik speichert Messwerte (Durchschnitt). Zählerstände oder Verbrauch passen nicht dazu.",
      unit_mismatch: (p) =>
        `Die Einheit passt nicht: Datei ${p.file}, Statistik ${p.statistic}. Rechne die Werte vorher um oder wähle die richtige Statistik.`,
      no_rows: () => "Für diese Statistik gibt es keine Zeilen mit Werten.",
      too_recent: (p) =>
        `Die Datei enthält Werte aus den letzten ${p.hours} Stunden. Die schreibt Home Assistant gerade selbst, bitte lass sie weg.`,
      same_hour: (p) =>
        `${p.count} Werte liegen in einer Stunde, die schon belegt ist${lineList(p)}. Sie werden zusammengefasst (Verbrauch addiert, Messwerte gemittelt, beim Zählerstand zählt der letzte).`,
      same_hour_error: (p) =>
        `${p.count} Zeilen haben dieselbe Stunde${lineList(p)}. Bei genauen Werten muss jede Stunde einmal vorkommen.`,
      invalid_statistic_id: () =>
        "Die Kennung ist ungültig. Erlaubt sind z. B. sensor.name oder stats_porter:name (klein, ohne Leerzeichen).",
      new_statistic: () =>
        "Diese Statistik gibt es noch nicht. Sie wird neu angelegt und erscheint danach z. B. im Energie-Dashboard zur Auswahl.",
      overwrite: (p) => `${p.count} Stunden haben schon Werte und werden ersetzt.`,
      meter_reset: (p) =>
        `Der Zählerstand fällt an ${p.count} Stellen (z. B. neuer Zähler). Das wird als Neustart gewertet, nicht als negativer Verbrauch.`,
      negative_consumption: (p) => `${p.count} Werte sind negativ. Prüfe, ob das gewollt ist (z. B. Einspeisung).`,
      sum_below_before: () =>
        "Die Summe am Anfang der Datei ist kleiner als die Stunde davor. Das Energie-Dashboard würde dort negativen Verbrauch zeigen.",
      moved_to_hour: (p) => `${p.count} Werte lagen nicht auf einer vollen Stunde und kommen in ihre Stunde.`,
      gaps: (p) => `Im Zeitraum fehlen ${p.count} Stunden. Das ist erlaubt, dort bleibt es einfach leer.`,
      shift_later: (p) =>
        `Die Werte danach rücken um ${p.amount} nach, damit es an der Grenze keinen Sprung im Verbrauch gibt.`,
    },
    fileErrors: {
      too_big: "Die Datei ist größer als 20 MB.",
      empty: "In der Datei stehen keine Werte.",
      too_many_rows: "Die Datei hat mehr als 200.000 Zeilen. Teile sie bitte auf.",
      unreadable: "Die Datei konnte nicht gelesen werden. Möglich sind CSV (auch mit Tab) und Excel (XLSX).",
      one_column:
        "Es wurde nur eine Spalte gefunden. Es braucht eine Spalte mit Datum und eine mit Werten, getrennt durch Semikolon, Komma oder Tab.",
      no_time_column: "Keine Spalte mit Datum und Uhrzeit gefunden.",
      no_value_column: "Keine Spalte mit Zahlen gefunden.",
      no_file: "Es kam keine Datei an.",
      expired: "Die hochgeladene Datei ist abgelaufen (30 Minuten). Bitte lade sie neu hoch.",
      not_ready: "Die Datei hat noch Fehler.",
      needs_2026_11: "Rückgängig machen braucht Home Assistant 2026.11 oder neuer.",
      already_undone: "Diese Sicherung wurde schon zurückgeholt.",
      not_found: "Die Sicherung wurde nicht gefunden.",
    },
  },
  en: {
    importWhatTitle: "What happens on import?",
    importWhatBody:
      "You upload a file with values, e.g. old meter readings from Excel, an export from Stats Porter or a file for the “Import Statistics” integration. Stats Porter checks everything and shows you exactly what changes. Nothing is written until you press “Import”. Before that a backup is made automatically, which you can restore below with one click.",
    importStep1: "1. Choose a file",
    dropHint: "Drop a CSV or Excel (XLSX) file here or click to choose one",
    uploading: "Reading the file …",
    fileInfo: (name, rows) => `${name}: ${rows} rows found.`,
    modeMulti: "The file has a statistic_id column. Every row says which statistic it belongs to.",
    modeSingle: "The file has a time column and values. Choose below where the values should go.",
    sampleTitle: "The beginning of the file",
    importStep2: "2. Where to, and what do the numbers mean?",
    target: "Statistic",
    targetHint: "An existing statistic from the list or a new id like stats_porter:old_meter.",
    valueColumn: "Column with the values",
    kind: "The numbers are …",
    kindAuto: "detect automatically",
    kinds: {
      mean: "measurements (e.g. temperature), one average per hour",
      state: "meter readings, as read from the meter",
      delta: "consumption per row (e.g. kWh in that hour or on that day)",
      sum: "exact values from Stats Porter (sum and meter reading)",
    },
    kindHint:
      "Stats Porter turns meter readings and consumption into the running total the energy dashboard needs. Values that are not on a full hour go into the hour they are in.",
    unit: "Unit",
    unitHint: "Only needed for a new statistic, e.g. kWh, m³ or °C.",
    importStep3: "3. Check",
    newStat: "new",
    hours: "hours",
    rangeText: (first, last) => `${first} to ${last}`,
    replaced: (n) => `${n} existing hours are replaced.`,
    chartBefore: "before",
    chartAfter: "after the import",
    chartMeter: "consumption per hour",
    chartMean: "value per hour",
    pickTarget: "First choose the statistic to import into.",
    allGood: "No problems found.",
    importButton: "Import",
    confirmText: (n) => `${n} hours will be written now. A backup is made first, which you can undo below.`,
    confirmButton: "Yes, import now",
    cancel: "Cancel",
    blocked: "First fix the points marked red in the file and upload it again.",
    imported: (n) => `Done: ${n} hours imported. The backup is listed below.`,
    backupsTitle: "Backups from earlier changes",
    backupsNone: "No imports yet.",
    undo: "Undo",
    undone: "restored",
    undoDone: "The state before the import is back.",
    levels: { error: "Error", warning: "Attention", info: "Note" },
    issues: {
      bad_time: (p) => `${p.count} rows have no readable date${lineList(p)}.`,
      bad_number: (p) => `${p.count} rows have no readable number${lineList(p)}.`,
      kind_mismatch: (p) =>
        p.meter
          ? "This statistic is a meter. Choose “meter readings”, “consumption” or “exact values”."
          : "This statistic stores measurements (average). Meter readings or consumption do not fit.",
      unit_mismatch: (p) =>
        `The unit does not match: file ${p.file}, statistic ${p.statistic}. Convert the values first or choose the right statistic.`,
      no_rows: () => "There are no rows with values for this statistic.",
      too_recent: (p) =>
        `The file has values from the last ${p.hours} hours. Home Assistant is writing those itself right now, please leave them out.`,
      same_hour: (p) =>
        `${p.count} values are in an hour that already has one${lineList(p)}. They are combined (consumption added, measurements averaged, for meter readings the last one counts).`,
      same_hour_error: (p) =>
        `${p.count} rows have the same hour${lineList(p)}. With exact values every hour must appear once.`,
      invalid_statistic_id: () =>
        "The id is not valid. Allowed are e.g. sensor.name or stats_porter:name (lower case, no spaces).",
      new_statistic: () =>
        "This statistic does not exist yet. It is created and can then be chosen e.g. in the energy dashboard.",
      overwrite: (p) => `${p.count} hours already have values and are replaced.`,
      meter_reset: (p) =>
        `The meter reading drops in ${p.count} places (e.g. a new meter). This counts as a restart, not as negative consumption.`,
      negative_consumption: (p) => `${p.count} values are negative. Check that this is intended (e.g. feed-in).`,
      sum_below_before: () =>
        "The sum at the start of the file is lower than the hour before. The energy dashboard would show negative consumption there.",
      moved_to_hour: (p) => `${p.count} values were not on a full hour and go into their hour.`,
      gaps: (p) => `${p.count} hours are missing in the range. That is fine, they simply stay empty.`,
      shift_later: (p) => `The values after it move by ${p.amount}, so there is no jump in consumption at the border.`,
    },
    fileErrors: {
      too_big: "The file is larger than 20 MB.",
      empty: "There are no values in the file.",
      too_many_rows: "The file has more than 200,000 rows. Please split it.",
      unreadable: "The file could not be read. CSV (also with tabs) and Excel (XLSX) work.",
      one_column:
        "Only one column was found. A column with the date and one with values are needed, separated by semicolon, comma or tab.",
      no_time_column: "No column with date and time found.",
      no_value_column: "No column with numbers found.",
      no_file: "No file arrived.",
      expired: "The uploaded file expired (30 minutes). Please upload it again.",
      not_ready: "The file still has errors.",
      needs_2026_11: "Undo needs Home Assistant 2026.11 or newer.",
      already_undone: "This backup was already restored.",
      not_found: "The backup was not found.",
    },
  },
};
Object.assign(TEXT.de, IMPORT_TEXT.de);
Object.assign(TEXT.en, IMPORT_TEXT.en);

const FIX_TEXT = {
  de: {
    fixWhatTitle: "Was kann ich hier korrigieren?",
    fixWhatBody:
      "Manchmal stimmt eine Stunde nicht: ein Zähler hat nach einem Neustart einen riesigen Sprung gemeldet, ein Sensor war offline oder ein Wert ist schlicht falsch. Hier siehst du die Stunden eines Tages und kannst einen Wert ersetzen, eine Lücke auffüllen oder einen Zeitraum löschen. Vor jeder Änderung zeigt Stats Porter genau, was passiert, und legt eine Sicherung an, die du unten zurückholen kannst.",
    fixStep1: "1. Welche Statistik und welcher Tag?",
    fixLabels: { replace: "Wert ersetzt", fill: "Lücke gefüllt", delete: "Zeitraum gelöscht" },
    day: "Tag",
    show: "Anzeigen",
    fixPick: "Wähle eine Statistik und einen Tag.",
    time: "Uhrzeit",
    consumption: "Verbrauch",
    value: "Wert",
    reading: "Zählerstand",
    missing: "fehlt",
    change: "Ändern",
    fillGap: "Lücke füllen",
    check: "Prüfen",
    newValue: "Neuer Wert",
    fixStep2: "Zeitraum löschen",
    deleteHint:
      "Löscht alle Stundenwerte im Zeitraum. Bei Zählern erscheint der Verbrauch dieser Stunden danach gesammelt in der ersten Stunde nach der Lücke. Soll er ganz weg, ersetze danach den Wert dieser Stunde.",
    deleteButton: "Löschen prüfen",
    confirmFix: "Ja, ändern",
    fixDone: "Erledigt. Die Sicherung findest du unten.",
    planReplace: (time, value, unit, meter) =>
      `Die Stunde ${time} bekommt ${meter ? "den Verbrauch" : "den Wert"} ${value}${unit}.` +
      (meter ? " Die Stunden danach behalten ihren Verbrauch, ihre laufende Summe rückt automatisch mit." : ""),
    planFill: (n, first, last, meter) =>
      `${n} fehlende Stunden von ${first} bis ${last} werden aufgefüllt` +
      (meter
        ? ". Der Verbrauch, der nach der Lücke auf einmal kam, wird gleichmäßig auf sie verteilt."
        : " mit einer geraden Linie zwischen dem Wert davor und danach."),
    planDelete: (n, first, last) => `${n} Stunden von ${first} bis ${last} werden gelöscht.`,
    fixErrors: {
      unknown_statistic: "Diese Statistik gibt es nicht.",
      invalid_range: "Der Zeitraum passt nicht. Der Start muss vor dem Ende liegen, höchstens 31 Tage.",
      missing_hour: "Diese Stunde hat keinen Wert. Nutze „Lücke füllen“.",
      no_previous_hour: "Die Stunde davor fehlt, deshalb lässt sich der Verbrauch dieser Stunde nicht berechnen.",
      no_value: "Gib zuerst einen neuen Wert ein.",
      no_neighbours: "Vor oder nach der Lücke gibt es innerhalb einer Woche keinen Wert, an dem sich Stats Porter orientieren kann.",
      nothing_to_do: "Hier gibt es nichts zu ändern.",
      needs_2026_11: "Löschen braucht Home Assistant 2026.11 oder neuer.",
    },
  },
  en: {
    fixWhatTitle: "What can I fix here?",
    fixWhatBody:
      "Sometimes an hour is wrong: a meter reported a huge jump after a restart, a sensor was offline or a value is simply wrong. Here you see the hours of a day and can replace a value, fill a gap or delete a time range. Before every change Stats Porter shows exactly what happens and makes a backup that you can restore below.",
    fixStep1: "1. Which statistic and which day?",
    fixLabels: { replace: "Value replaced", fill: "Gap filled", delete: "Range deleted" },
    day: "Day",
    show: "Show",
    fixPick: "Choose a statistic and a day.",
    time: "Time",
    consumption: "Consumption",
    value: "Value",
    reading: "Meter reading",
    missing: "missing",
    change: "Change",
    fillGap: "Fill gap",
    check: "Check",
    newValue: "New value",
    fixStep2: "Delete a time range",
    deleteHint:
      "Deletes all hourly values in the range. For meters the consumption of these hours then shows up at once in the first hour after the gap. To remove it completely, replace the value of that hour afterwards.",
    deleteButton: "Check deletion",
    confirmFix: "Yes, change it",
    fixDone: "Done. The backup is listed below.",
    planReplace: (time, value, unit, meter) =>
      `The hour ${time} gets ${meter ? "the consumption" : "the value"} ${value}${unit}.` +
      (meter ? " The hours after it keep their consumption, their running total moves along automatically." : ""),
    planFill: (n, first, last, meter) =>
      `${n} missing hours from ${first} to ${last} are filled` +
      (meter
        ? ". The consumption that came all at once after the gap is spread evenly over them."
        : " with a straight line between the value before and after."),
    planDelete: (n, first, last) => `${n} hours from ${first} to ${last} are deleted.`,
    fixErrors: {
      unknown_statistic: "This statistic does not exist.",
      invalid_range: "The time range does not fit. The start has to be before the end, at most 31 days.",
      missing_hour: "This hour has no value. Use “Fill gap”.",
      no_previous_hour: "The hour before is missing, so the consumption of this hour can not be worked out.",
      no_value: "Enter a new value first.",
      no_neighbours: "There is no value within a week before or after the gap that Stats Porter can use.",
      nothing_to_do: "There is nothing to change here.",
      needs_2026_11: "Deleting needs Home Assistant 2026.11 or newer.",
    },
  },
};
Object.assign(TEXT.de, FIX_TEXT.de);
Object.assign(TEXT.en, FIX_TEXT.en);

const STORAGE_KEY = "stats-porter-export";
const PRESETS = ["today", "yesterday", "last_7_days", "this_month", "last_month", "this_year", "last_year", "custom"];
const PERIODS = ["5minute", "hour", "day", "week", "month"];

function esc(value) {
  return String(value ?? "").replace(/[&<>"']/g, (c) => `&#${c.charCodeAt(0)};`);
}

function load() {
  try {
    return JSON.parse(localStorage.getItem(STORAGE_KEY) || "{}");
  } catch (_err) {
    return {};
  }
}

function save(state) {
  try {
    localStorage.setItem(STORAGE_KEY, JSON.stringify(state));
  } catch (_err) {
    /* private window: remembering the choice is just a convenience */
  }
}

function localInput(date) {
  const pad = (n) => String(n).padStart(2, "0");
  return `${date.getFullYear()}-${pad(date.getMonth() + 1)}-${pad(date.getDate())}T${pad(date.getHours())}:00`;
}

class StatsPorterPanel extends HTMLElement {
  constructor() {
    super();
    const stored = load();
    const today = new Date();
    today.setHours(0, 0, 0, 0);
    const weekAgo = new Date(today.getTime() - 7 * 86400000);
    this._state = {
      tab: "export",
      search: "",
      area: "",
      kind: "",
      selected: new Set(stored.selected || []),
      preset: stored.preset || "last_month",
      start: stored.start || localInput(weekAgo),
      end: stored.end || localInput(today),
      period: stored.period || "hour",
      layout: stored.layout || "wide",
      format: stored.format || "csv",
      csvStyle: stored.csvStyle || null,
    };
    this._statistics = null;
    this._preview = null;
    this._message = null;
    this._busy = false;
    this._imp = { result: null, target: "", valueColumn: null, kind: "", unit: "", busy: false, message: null, confirm: false };
    this._backups = null;
    let fixStored = {};
    try {
      fixStored = JSON.parse(localStorage.getItem(`${STORAGE_KEY}-fix`) || "{}");
    } catch (_err) {
      fixStored = {};
    }
    this._fix = {
      target: fixStored.target || "",
      day: fixStored.day || localInput(new Date(Date.now() - 86400000)).slice(0, 10),
      data: null,
      busy: false,
      message: null,
      edit: null,
      pending: null,
      delStart: null,
      delEnd: null,
    };
  }

  set hass(hass) {
    const first = !this._hass;
    this._hass = hass;
    if (first) {
      if (!this._state.csvStyle) this._state.csvStyle = this._lang() === "de" ? "de" : "en";
      this._render();
      this._loadStatistics();
    }
  }

  set narrow(value) {
    this._narrow = value;
  }

  set panel(value) {
    this._panel = value;
  }

  _lang() {
    return (this._hass?.locale?.language || this._hass?.language || "en").split("-")[0];
  }

  _t(key) {
    return (TEXT[this._lang()] || TEXT.en)[key] ?? TEXT.en[key];
  }

  _persist() {
    const s = this._state;
    save({
      selected: [...s.selected],
      preset: s.preset,
      start: s.start,
      end: s.end,
      period: s.period,
      layout: s.layout,
      format: s.format,
      csvStyle: s.csvStyle,
    });
  }

  async _loadStatistics() {
    try {
      this._statistics = await this._hass.callWS({ type: "stats_porter/statistics" });
      const known = new Set(this._statistics.map((s) => s.statistic_id));
      this._state.selected = new Set([...this._state.selected].filter((id) => known.has(id)));
    } catch (err) {
      this._statistics = [];
      this._message = { kind: "error", text: `${this._t("error")} ${err.message || err}` };
    }
    this._render();
  }

  _areaOf(statisticId) {
    const entity = this._hass.entities?.[statisticId];
    if (!entity) return "";
    if (entity.area_id) return entity.area_id;
    return this._hass.devices?.[entity.device_id]?.area_id || "";
  }

  _visible() {
    const s = this._state;
    const query = s.search.trim().toLowerCase();
    return (this._statistics || []).filter((stat) => {
      if (s.kind === "sum" && !stat.has_sum) return false;
      if (s.kind === "mean" && stat.has_sum) return false;
      if (s.area) {
        const area = this._areaOf(stat.statistic_id);
        if (s.area === "-" ? area : area !== s.area) return false;
      }
      if (!query) return true;
      return `${stat.name || ""} ${stat.statistic_id}`.toLowerCase().includes(query);
    });
  }

  _request() {
    const s = this._state;
    const csv = s.csvStyle === "de" ? { delimiter: ";", decimal: "," } : { delimiter: ",", decimal: "." };
    const req = {
      statistic_ids: [...s.selected],
      period: s.period,
      layout: s.layout,
      format: s.format,
      ...csv,
    };
    if (s.preset === "custom") {
      req.start = s.start;
      req.end = s.end;
    } else {
      req.preset = s.preset;
    }
    return req;
  }

  _check() {
    if (!this._state.selected.size) return this._t("pickFirst");
    if (this._state.preset === "custom" && !(this._state.start && this._state.end && this._state.start < this._state.end)) {
      return this._t("rangeWrong");
    }
    return null;
  }

  _errorText(err) {
    if (err?.code === "too_large") return this._t("tooLarge")(Number(err.message).toLocaleString(this._lang()));
    if (err?.code === "invalid_range") return this._t("rangeWrong");
    return `${this._t("error")} ${err?.message || err}`;
  }

  async _run(kind) {
    const problem = this._check();
    if (problem) {
      this._message = { kind: "error", text: problem };
      this._render();
      return;
    }
    this._busy = true;
    this._message = null;
    this._render();
    try {
      if (kind === "preview") {
        this._preview = await this._hass.callWS({ type: "stats_porter/preview", ...this._request() });
        if (!this._preview.total) this._message = { kind: "info", text: this._t("empty") };
      } else {
        const { url } = await this._hass.callWS({ type: "stats_porter/download_url", ...this._request() });
        const link = document.createElement("a");
        link.href = url;
        link.download = "";
        link.rel = "noopener";
        document.body.appendChild(link);
        link.click();
        link.remove();
        this._message = { kind: "success", text: this._t("started") };
      }
    } catch (err) {
      this._message = { kind: "error", text: this._errorText(err) };
    }
    this._busy = false;
    this._render();
  }

  _formatCell(cell) {
    if (cell === null || cell === undefined) return "";
    if (typeof cell === "number") return cell.toLocaleString(this._lang(), { maximumFractionDigits: 3 });
    const time = /^(\d{4})-(\d\d)-(\d\d)T(\d\d:\d\d)/.exec(cell);
    if (time) {
      // Shown as written in the file (Home Assistant time zone), not converted
      // to the time zone of this browser.
      const [, y, m, d, hm] = time;
      return this._lang() === "de" ? `${d}.${m}.${y} ${hm}` : `${y}-${m}-${d} ${hm}`;
    }
    return cell;
  }

  _renderList() {
    if (this._statistics === null) return `<p class="muted">${this._t("loading")}</p>`;
    const visible = this._visible();
    if (!visible.length) return `<p class="muted">${this._t("none")}</p>`;
    return `<ul class="list">${visible
      .map(
        (stat) => `
        <li><label>
          <input type="checkbox" data-id="${esc(stat.statistic_id)}" ${this._state.selected.has(stat.statistic_id) ? "checked" : ""}>
          <span class="name">${esc(stat.name || stat.statistic_id)}</span>
          <span class="meta">${esc(stat.statistic_id)}${stat.unit ? ` · ${esc(stat.unit)}` : ""}${stat.has_sum ? ` · ${this._t("meterHint")}` : ""}</span>
        </label></li>`
      )
      .join("")}</ul>`;
  }

  _renderAreas() {
    const areas = Object.values(this._hass.areas || {}).sort((a, b) => a.name.localeCompare(b.name));
    return `<select id="area" aria-label="${this._t("allAreas")}">
      <option value="">${this._t("allAreas")}</option>
      ${areas.map((a) => `<option value="${esc(a.area_id)}" ${this._state.area === a.area_id ? "selected" : ""}>${esc(a.name)}</option>`).join("")}
      <option value="-" ${this._state.area === "-" ? "selected" : ""}>${this._t("noArea")}</option>
    </select>`;
  }

  _renderPreview() {
    const p = this._preview;
    if (!p || !p.total) return "";
    return `<section class="card">
      <p class="muted">${this._t("previewOf")} ${p.total.toLocaleString(this._lang())} ${this._t("rows")}</p>
      <div class="table"><table>
        <thead><tr>${p.headers.map((h) => `<th>${esc(h)}</th>`).join("")}</tr></thead>
        <tbody>${p.rows.map((row) => `<tr>${row.map((c) => `<td>${esc(this._formatCell(c))}</td>`).join("")}</tr>`).join("")}</tbody>
      </table></div>
    </section>`;
  }

  _renderExport() {
    const s = this._state;
    const t = (k) => this._t(k);
    return `
      <details class="card what">
        <summary>${t("whatTitle")}</summary>
        <p>${t("whatBody")}</p>
      </details>

      <section class="card">
        <h2>${t("step1")}</h2>
        <div class="filters">
          <input id="search" type="search" placeholder="${t("search")}" value="${esc(s.search)}">
          ${this._renderAreas()}
          <select id="kind">
            <option value="">${t("allKinds")}</option>
            <option value="sum" ${s.kind === "sum" ? "selected" : ""}>${t("meters")}</option>
            <option value="mean" ${s.kind === "mean" ? "selected" : ""}>${t("measurements")}</option>
          </select>
        </div>
        <div class="row">
          <button class="text" id="all">${t("selectVisible")}</button>
          <button class="text" id="none">${t("clear")}</button>
          <span class="count">${s.selected.size} ${t("selected")}</span>
        </div>
        <div id="list">${this._renderList()}</div>
      </section>

      <section class="card">
        <h2>${t("step2")}</h2>
        <div class="grid">
          <label>${t("range")}
            <select id="preset">${PRESETS.map((p) => `<option value="${p}" ${s.preset === p ? "selected" : ""}>${this._t("presets")[p]}</option>`).join("")}</select>
          </label>
          <label>${t("period")}
            <select id="period">${PERIODS.map((p) => `<option value="${p}" ${s.period === p ? "selected" : ""}>${this._t("periods")[p]}</option>`).join("")}</select>
          </label>
          ${
            s.preset === "custom"
              ? `<label>${t("from")}<input id="start" type="datetime-local" step="3600" value="${esc(s.start)}"></label>
                 <label>${t("to")}<input id="end" type="datetime-local" step="3600" value="${esc(s.end)}"></label>`
              : ""
          }
        </div>
        <p class="hint">${t("periodHint")}</p>
      </section>

      <section class="card">
        <h2>${t("step3")}</h2>
        <div class="choices">
          <label class="choice"><input type="radio" name="layout" value="wide" ${s.layout === "wide" ? "checked" : ""}>
            <span><strong>${t("layoutWide")}</strong><small>${t("layoutWideHint")}</small></span></label>
          <label class="choice"><input type="radio" name="layout" value="long" ${s.layout === "long" ? "checked" : ""}>
            <span><strong>${t("layoutLong")}</strong><small>${t("layoutLongHint")}</small></span></label>
        </div>
        <div class="grid">
          <label>${t("format")}
            <select id="format">
              <option value="csv" ${s.format === "csv" ? "selected" : ""}>CSV</option>
              <option value="xlsx" ${s.format === "xlsx" ? "selected" : ""}>Excel (XLSX)</option>
            </select>
          </label>
          ${
            s.format === "csv"
              ? `<label>${t("csvStyle")}
                  <select id="csvStyle">
                    <option value="de" ${s.csvStyle === "de" ? "selected" : ""}>${t("csvDe")}</option>
                    <option value="en" ${s.csvStyle === "en" ? "selected" : ""}>${t("csvEn")}</option>
                  </select></label>`
              : ""
          }
        </div>
      </section>

      ${this._message ? `<p class="message ${this._message.kind}" role="status">${esc(this._message.text)}</p>` : ""}

      <div class="actions">
        <button class="secondary" id="preview" ${this._busy ? "disabled" : ""}>${t("preview")}</button>
        <button class="primary" id="download" ${this._busy ? "disabled" : ""}>${t("download")}</button>
      </div>

      ${this._renderPreview()}

      <p class="hint">${t("actionHint")}</p>`;
  }

  // --- import ---------------------------------------------------------------

  _impError(code, fallback) {
    return this._t("fileErrors")[code] || `${this._t("error")} ${fallback || code}`;
  }

  async _upload(file) {
    const imp = this._imp;
    if (!file) return;
    imp.result = null;
    imp.confirm = false;
    imp.busy = true;
    imp.message = { kind: "info", text: this._t("uploading") };
    imp.target = "";
    imp.valueColumn = null;
    imp.kind = "";
    imp.unit = "";
    this._render();
    try {
      const form = new FormData();
      form.append("file", file, file.name);
      const response = await this._hass.fetchWithAuth("/api/stats_porter/import", { method: "POST", body: form });
      let body = {};
      try {
        body = await response.json();
      } catch (_err) {
        /* no JSON, e.g. 403 */
      }
      if (!response.ok) {
        imp.message = { kind: "error", text: this._impError(body.error, response.status) };
      } else {
        imp.result = body;
        imp.valueColumn = body.value_columns?.[0] ?? null;
        imp.message = null;
      }
    } catch (err) {
      imp.message = { kind: "error", text: `${this._t("error")} ${err.message || err}` };
    }
    imp.busy = false;
    this._render();
  }

  async _analyze() {
    const imp = this._imp;
    if (!imp.result) return;
    imp.confirm = false;
    imp.busy = true;
    this._render();
    try {
      imp.result = await this._hass.callWS({
        type: "stats_porter/import/analyze",
        token: imp.result.token,
        target: imp.result.mode === "single" ? imp.target.trim() || null : null,
        value_column: imp.valueColumn,
        kind: imp.kind || null,
        unit: imp.unit.trim() || null,
      });
      imp.message = null;
    } catch (err) {
      imp.message = { kind: "error", text: this._impError(err.code, err.message) };
      if (err.code === "expired") imp.result = null;
    }
    imp.busy = false;
    this._render();
  }

  async _apply() {
    const imp = this._imp;
    imp.busy = true;
    this._render();
    try {
      const done = await this._hass.callWS({ type: "stats_porter/import/apply", token: imp.result.token });
      imp.result = null;
      imp.message = { kind: "success", text: this._t("imported")(done.rows.toLocaleString(this._lang())) };
      this._loadBackups();
    } catch (err) {
      imp.message = { kind: "error", text: this._impError(err.code, err.message) };
    }
    imp.confirm = false;
    imp.busy = false;
    this._render();
  }

  async _loadBackups() {
    try {
      this._backups = await this._hass.callWS({ type: "stats_porter/import/backups" });
    } catch (_err) {
      this._backups = [];
    }
    this._render();
  }

  async _undo(name) {
    const box = this._state.tab === "fix" ? this._fix : this._imp;
    box.busy = true;
    box.pending = null;
    this._render();
    try {
      await this._hass.callWS({ type: "stats_porter/import/undo", name });
      box.message = { kind: "success", text: this._t("undoDone") };
    } catch (err) {
      box.message = { kind: "error", text: this._impError(err.code, err.message) };
    }
    box.busy = false;
    await this._loadBackups();
    if (box === this._fix && this._fix.data) {
      const message = box.message;
      await this._loadHours();
      box.message = message;
      this._render();
    }
  }

  _issueText(issue, unit) {
    const texts = this._t("issues");
    const key = issue.code === "same_hour" && issue.level === "error" ? "same_hour_error" : issue.code;
    const params = { ...(issue.params || {}) };
    if (typeof params.amount === "number") {
      params.amount = `${params.amount.toLocaleString(this._lang(), { maximumFractionDigits: 3 })}${unit ? ` ${unit}` : ""}`;
    }
    const fn = texts[key];
    return fn ? fn(params) : issue.code;
  }

  _renderChart(plan) {
    const { before = [], after = [] } = plan.chart || {};
    if (!after.length) return "";
    const all = [...before, ...after];
    const xs = all.map((p) => p[0]);
    const ys = all.map((p) => p[1]);
    const x0 = Math.min(...xs);
    const x1 = Math.max(...xs);
    const y0 = Math.min(0, ...ys);
    const y1 = Math.max(...ys);
    const w = 600;
    const h = 140;
    const sx = (x) => (x1 === x0 ? w / 2 : ((x - x0) / (x1 - x0)) * w);
    const sy = (y) => (y1 === y0 ? h / 2 : h - ((y - y0) / (y1 - y0)) * h);
    const line = (points) => points.map((p) => `${sx(p[0]).toFixed(1)},${sy(p[1]).toFixed(1)}`).join(" ");
    const dot = (points, cls) =>
      points.length === 1 ? `<circle class="${cls}" cx="${sx(points[0][0])}" cy="${sy(points[0][1])}" r="3"></circle>` : "";
    const num = (v) => v.toLocaleString(this._lang(), { maximumFractionDigits: 2 });
    const unit = plan.unit ? ` ${esc(plan.unit)}` : "";
    return `<figure class="chart">
      <figcaption>
        <span>${plan.has_sum ? this._t("chartMeter") : this._t("chartMean")}</span>
        <span class="legend"><i class="before"></i>${this._t("chartBefore")} <i class="after"></i>${this._t("chartAfter")}</span>
      </figcaption>
      <div class="plot">
        <span class="ymax">${num(y1)}${unit}</span><span class="ymin">${num(y0)}${unit}</span>
        <svg viewBox="0 0 ${w} ${h}" preserveAspectRatio="none" role="img" aria-label="${this._t("chartAfter")}">
          ${before.length ? `<polyline class="before" points="${line(before)}"></polyline>` : ""}
          <polyline class="after" points="${line(after)}"></polyline>
          ${dot(before, "before")}${dot(after, "after")}
        </svg>
      </div>
    </figure>`;
  }

  _renderPlan(plan) {
    const t = (k) => this._t(k);
    const time = (iso) => (iso ? this._formatCell(iso) : "");
    const order = { error: 0, warning: 1, info: 2 };
    const issues = [...plan.issues].sort((a, b) => order[a.level] - order[b.level]);
    return `<section class="card plan">
      <h3>${esc(plan.name || plan.statistic_id)} ${plan.exists ? "" : `<span class="badge">${t("newStat")}</span>`}</h3>
      <p class="meta">${esc(plan.statistic_id)}${plan.unit ? ` · ${esc(plan.unit)}` : ""} · ${t("kinds")[plan.kind] || plan.kind}</p>
      ${
        plan.rows
          ? `<p>${plan.rows.toLocaleString(this._lang())} ${t("hours")}: ${t("rangeText")(time(plan.first), time(plan.last))}</p>`
          : ""
      }
      <ul class="issues">
        ${
          issues.length
            ? issues
                .map(
                  (i) =>
                    `<li class="${i.level}"><strong>${t("levels")[i.level]}:</strong> ${esc(this._issueText(i, plan.unit))}</li>`
                )
                .join("")
            : `<li class="ok">${t("allGood")}</li>`
        }
      </ul>
      ${this._renderChart(plan)}
    </section>`;
  }

  _renderImport() {
    const t = (k) => this._t(k);
    const imp = this._imp;
    const r = imp.result;
    let html = `
      <details class="card what">
        <summary>${t("importWhatTitle")}</summary>
        <p>${t("importWhatBody")}</p>
      </details>
      <section class="card">
        <h2>${t("importStep1")}</h2>
        <label class="drop" id="drop">
          <input id="file" type="file" accept=".csv,.tsv,.txt,.xlsx,text/csv,application/vnd.openxmlformats-officedocument.spreadsheetml.sheet" ${imp.busy ? "disabled" : ""}>
          <span>${t("dropHint")}</span>
        </label>
        ${
          r
            ? `<p>${esc(t("fileInfo")(r.file, r.rows_in_file.toLocaleString(this._lang())))} ${t(r.mode === "multi" ? "modeMulti" : "modeSingle")}</p>
               <details><summary>${t("sampleTitle")}</summary><div class="table"><table>
                 <thead><tr>${r.headers.map((h) => `<th>${esc(h)}</th>`).join("")}</tr></thead>
                 <tbody>${r.sample.map((row) => `<tr>${row.map((c) => `<td>${esc(this._formatCell(c))}</td>`).join("")}</tr>`).join("")}</tbody>
               </table></div></details>`
            : ""
        }
      </section>`;

    if (r) {
      const stats = this._statistics || [];
      html += `<section class="card">
        <h2>${t("importStep2")}</h2>
        <div class="grid">
          ${
            r.mode === "single"
              ? `<label>${t("target")}
                   <input id="target" list="targets" value="${esc(imp.target)}" placeholder="sensor.…" autocomplete="off">
                   <datalist id="targets">${stats.map((s) => `<option value="${esc(s.statistic_id)}">${esc(s.name || "")}</option>`).join("")}</datalist>
                   <small>${t("targetHint")}</small></label>
                 ${
                   r.value_columns.length > 1
                     ? `<label>${t("valueColumn")}
                          <select id="valueColumn">${r.value_columns
                            .map((i) => `<option value="${i}" ${imp.valueColumn === i ? "selected" : ""}>${esc(r.headers[i] || `#${i + 1}`)}</option>`)
                            .join("")}</select></label>`
                     : ""
                 }`
              : ""
          }
          <label>${t("kind")}
            <select id="kind-import">
              <option value="">${t("kindAuto")}</option>
              ${KINDS.map((k) => `<option value="${k}" ${imp.kind === k ? "selected" : ""}>${t("kinds")[k]}</option>`).join("")}
            </select></label>
          <label>${t("unit")}
            <input id="unit" value="${esc(imp.unit)}" placeholder="kWh" autocomplete="off">
            <small>${t("unitHint")}</small></label>
        </div>
        <p class="hint">${t("kindHint")}</p>
      </section>`;

      html += `<h2 class="section">${t("importStep3")}</h2>`;
      if (!r.plans.length) html += `<p class="message info">${t("pickTarget")}</p>`;
      html += r.plans.map((plan) => this._renderPlan(plan)).join("");
    }

    if (imp.message) html += `<p class="message ${imp.message.kind}" role="status">${esc(imp.message.text)}</p>`;

    if (r && r.plans.length) {
      const hours = r.plans.reduce((n, p) => n + p.rows, 0).toLocaleString(this._lang());
      if (!r.can_apply) {
        html += `<p class="message error">${t("blocked")}</p>`;
      } else if (imp.confirm) {
        html += `<p class="message info">${t("confirmText")(hours)}</p>
          <div class="actions">
            <button class="secondary" id="cancel" ${imp.busy ? "disabled" : ""}>${t("cancel")}</button>
            <button class="primary" id="apply" ${imp.busy ? "disabled" : ""}>${t("confirmButton")}</button>
          </div>`;
      } else {
        html += `<div class="actions"><button class="primary" id="ask" ${imp.busy ? "disabled" : ""}>${t("importButton")}</button></div>`;
      }
    }

    return html + this._renderBackups();
  }

  _renderBackups() {
    const t = (k) => this._t(k);
    const busy = this._imp.busy || this._fix.busy;
    const backups = this._backups;
    return `<section class="card">
      <h2>${t("backupsTitle")}</h2>
      ${
        backups === null
          ? `<p class="muted">${t("loading")}</p>`
          : backups.length
            ? `<ul class="backups">${backups
                .map(
                  (b) => `<li>
                    <span><strong>${esc(new Date(b.created).toLocaleString(this._lang(), { dateStyle: "short", timeStyle: "short" }))}</strong>
                    · ${esc(String(b.file || "").replace(/^(replace|fill|delete) /, (_m, a) => `${t("fixLabels")[a]}: `))}<br><small>${b.statistics.map(esc).join(", ")}</small></span>
                    ${
                      b.undone
                        ? `<span class="muted">${t("undone")}</span>`
                        : `<button class="secondary" data-undo="${esc(b.name)}" ${busy ? "disabled" : ""}>${t("undo")}</button>`
                    }
                  </li>`
                )
                .join("")}</ul>`
            : `<p class="muted">${t("backupsNone")}</p>`
      }
    </section>`;
  }

  _bindImport() {
    const root = this.shadowRoot;
    const on = (id, event, fn) => root.getElementById(id)?.addEventListener(event, fn);
    on("file", "change", (e) => this._upload(e.target.files?.[0]));
    const drop = root.getElementById("drop");
    if (drop) {
      drop.addEventListener("dragover", (e) => {
        e.preventDefault();
        drop.classList.add("over");
      });
      drop.addEventListener("dragleave", () => drop.classList.remove("over"));
      drop.addEventListener("drop", (e) => {
        e.preventDefault();
        drop.classList.remove("over");
        this._upload(e.dataTransfer?.files?.[0]);
      });
    }
    on("target", "change", (e) => {
      this._imp.target = e.target.value;
      this._analyze();
    });
    on("valueColumn", "change", (e) => {
      this._imp.valueColumn = Number(e.target.value);
      this._analyze();
    });
    on("kind-import", "change", (e) => {
      this._imp.kind = e.target.value;
      this._analyze();
    });
    on("unit", "change", (e) => {
      this._imp.unit = e.target.value;
      this._analyze();
    });
    on("ask", "click", () => {
      this._imp.confirm = true;
      this._render();
    });
    on("cancel", "click", () => {
      this._imp.confirm = false;
      this._render();
    });
    on("apply", "click", () => this._apply());
  }

  // --- fix --------------------------------------------------------------------

  _fixError(err) {
    return this._t("fixErrors")[err?.code] || this._impError(err?.code, err?.message);
  }

  _dayRange() {
    const day = this._fix.day;
    const next = new Date(`${day}T12:00`);
    next.setDate(next.getDate() + 1);
    return { start: `${day}T00:00`, end: `${localInput(next).slice(0, 10)}T00:00` };
  }

  async _loadHours() {
    const fix = this._fix;
    fix.pending = null;
    fix.edit = null;
    if (!fix.target.trim() || !fix.day) {
      fix.message = { kind: "error", text: this._t("fixPick") };
      this._render();
      return;
    }
    fix.busy = true;
    fix.message = null;
    this._render();
    try {
      fix.data = await this._hass.callWS({ type: "stats_porter/fix/hours", statistic_id: fix.target.trim(), ...this._dayRange() });
    } catch (err) {
      fix.data = null;
      fix.message = { kind: "error", text: this._fixError(err) };
    }
    fix.busy = false;
    this._render();
  }

  async _checkFix(msg) {
    const fix = this._fix;
    fix.busy = true;
    fix.message = null;
    this._render();
    try {
      const summary = await this._hass.callWS({ type: "stats_porter/fix/apply", statistic_id: fix.data.statistic_id, ...msg, dry_run: true });
      fix.pending = { msg, summary };
    } catch (err) {
      fix.pending = null;
      fix.message = { kind: "error", text: this._fixError(err) };
    }
    fix.busy = false;
    this._render();
  }

  async _applyFix() {
    const fix = this._fix;
    fix.busy = true;
    this._render();
    try {
      await this._hass.callWS({ type: "stats_porter/fix/apply", statistic_id: fix.data.statistic_id, ...fix.pending.msg });
      fix.message = { kind: "success", text: this._t("fixDone") };
      fix.pending = null;
      fix.edit = null;
      this._loadBackups();
      await this._loadHours();
      fix.message = { kind: "success", text: this._t("fixDone") };
    } catch (err) {
      fix.message = { kind: "error", text: this._fixError(err) };
    }
    fix.busy = false;
    this._render();
  }

  _gapEnd(index) {
    const hours = this._fix.data.hours;
    for (let i = index; i < hours.length; i += 1) if (!hours[i].missing) return hours[i].start;
    return this._dayRange().end;
  }

  _pendingText() {
    const { msg, summary } = this._fix.pending;
    const data = this._fix.data;
    const time = (iso) => this._formatCell(iso);
    const unit = data.unit ? ` ${data.unit}` : "";
    if (msg.action === "replace") {
      return this._t("planReplace")(time(summary.first), Number(msg.value).toLocaleString(this._lang()), unit, data.has_sum);
    }
    if (msg.action === "fill") return this._t("planFill")(summary.rows.length, time(summary.first), time(summary.last), data.has_sum);
    return this._t("planDelete")(summary.removed, time(summary.first), time(summary.last));
  }

  _renderHours() {
    const t = (k) => this._t(k);
    const fix = this._fix;
    const data = fix.data;
    const num = (v) => (typeof v === "number" ? v.toLocaleString(this._lang(), { maximumFractionDigits: 3 }) : "");
    const unit = data.unit ? ` (${esc(data.unit)})` : "";
    const rows = data.hours
      .map((h, i) => {
        const shown = data.has_sum ? h.change : h.mean;
        const editing = fix.edit === h.start;
        let action;
        if (h.missing) action = `<button class="text" data-fill="${i}" ${fix.busy ? "disabled" : ""}>${t("fillGap")}</button>`;
        else if (editing)
          action = `<span class="inline"><input id="fix-value" type="number" step="any" inputmode="decimal" aria-label="${t("newValue")}" value="${typeof shown === "number" ? Number(shown.toFixed(6)) : ""}">
            <button class="secondary" id="fix-check" ${fix.busy ? "disabled" : ""}>${t("check")}</button></span>`;
        else if (data.has_sum && shown === undefined) action = "";
        else action = `<button class="text" data-edit="${esc(h.start)}" ${fix.busy ? "disabled" : ""}>${t("change")}</button>`;
        return `<tr class="${h.missing ? "gap" : ""}">
          <td>${esc(this._formatCell(h.start).slice(-5))}</td>
          <td>${h.missing ? `<span class="muted">${t("missing")}</span>` : esc(num(shown))}</td>
          ${data.has_sum ? `<td>${esc(num(h.state))}</td>` : ""}
          <td class="act">${action}</td></tr>`;
      })
      .join("");
    return `<section class="card">
      <h3>${esc(data.name || data.statistic_id)}</h3>
      <div class="table"><table class="hours">
        <thead><tr><th>${t("time")}</th><th>${data.has_sum ? t("consumption") : t("value")}${unit}</th>${data.has_sum ? `<th>${t("reading")}${unit}</th>` : ""}<th></th></tr></thead>
        <tbody>${rows}</tbody>
      </table></div>
    </section>`;
  }

  _renderFix() {
    const t = (k) => this._t(k);
    const fix = this._fix;
    const stats = this._statistics || [];
    const range = this._dayRange();
    let html = `
      <details class="card what">
        <summary>${t("fixWhatTitle")}</summary>
        <p>${t("fixWhatBody")}</p>
      </details>
      <section class="card">
        <h2>${t("fixStep1")}</h2>
        <div class="grid">
          <label>${t("target")}
            <input id="fix-target" list="fix-targets" value="${esc(fix.target)}" placeholder="sensor.…" autocomplete="off">
            <datalist id="fix-targets">${stats.map((s) => `<option value="${esc(s.statistic_id)}">${esc(s.name || "")}</option>`).join("")}</datalist></label>
          <label>${t("day")}<input id="fix-day" type="date" value="${esc(fix.day)}"></label>
        </div>
        <div class="actions"><button class="secondary" id="fix-show" ${fix.busy ? "disabled" : ""}>${t("show")}</button></div>
      </section>`;
    if (fix.data) html += this._renderHours();
    if (fix.message) html += `<p class="message ${fix.message.kind}" role="status">${esc(fix.message.text)}</p>`;
    if (fix.pending) {
      html += `<p class="message info">${esc(this._pendingText())}</p>
        <div class="actions">
          <button class="secondary" id="fix-cancel" ${fix.busy ? "disabled" : ""}>${t("cancel")}</button>
          <button class="primary" id="fix-apply" ${fix.busy ? "disabled" : ""}>${t("confirmFix")}</button>
        </div>`;
    }
    if (fix.data) {
      html += `<section class="card">
        <h2>${t("fixStep2")}</h2>
        <div class="grid">
          <label>${t("from")}<input id="del-start" type="datetime-local" step="3600" value="${esc(fix.delStart || range.start)}"></label>
          <label>${t("to")}<input id="del-end" type="datetime-local" step="3600" value="${esc(fix.delEnd || range.end)}"></label>
        </div>
        <p class="hint">${t("deleteHint")}</p>
        <div class="actions"><button class="secondary" id="del-check" ${fix.busy ? "disabled" : ""}>${t("deleteButton")}</button></div>
      </section>`;
    }
    return html + this._renderBackups();
  }

  _bindFix() {
    const root = this.shadowRoot;
    const fix = this._fix;
    const on = (id, event, fn) => root.getElementById(id)?.addEventListener(event, fn);
    on("fix-target", "change", (e) => {
      fix.target = e.target.value;
      this._persistFix();
      if (fix.day) this._loadHours();
    });
    on("fix-day", "change", (e) => {
      fix.day = e.target.value;
      fix.delStart = null;
      fix.delEnd = null;
      this._persistFix();
      this._loadHours();
    });
    on("fix-show", "click", () => this._loadHours());
    root.querySelectorAll("[data-edit]").forEach((el) =>
      el.addEventListener("click", () => {
        fix.edit = el.dataset.edit;
        fix.pending = null;
        this._render();
        root.getElementById("fix-value")?.focus();
      })
    );
    on("fix-check", "click", () => {
      const raw = root.getElementById("fix-value")?.value;
      const value = raw === "" || raw === undefined ? null : Number(raw);
      this._checkFix({ action: "replace", start: fix.edit, value });
    });
    on("fix-value", "keydown", (e) => {
      if (e.key === "Enter") root.getElementById("fix-check")?.click();
    });
    root.querySelectorAll("[data-fill]").forEach((el) =>
      el.addEventListener("click", () => {
        const index = Number(el.dataset.fill);
        fix.edit = null;
        this._checkFix({ action: "fill", start: fix.data.hours[index].start, end: this._gapEnd(index) });
      })
    );
    on("del-start", "change", (e) => (fix.delStart = e.target.value));
    on("del-end", "change", (e) => (fix.delEnd = e.target.value));
    on("del-check", "click", () => {
      const range = this._dayRange();
      this._checkFix({ action: "delete", start: fix.delStart || range.start, end: fix.delEnd || range.end });
    });
    on("fix-cancel", "click", () => {
      fix.pending = null;
      this._render();
    });
    on("fix-apply", "click", () => this._applyFix());
  }

  _persistFix() {
    try {
      localStorage.setItem(`${STORAGE_KEY}-fix`, JSON.stringify({ target: this._fix.target, day: this._fix.day }));
    } catch (_err) {
      /* only a convenience */
    }
  }

  _render() {
    if (!this._hass) return;
    if (!this.shadowRoot) this.attachShadow({ mode: "open" });
    const s = this._state;
    const focused = this.shadowRoot.activeElement?.id;
    const tab = (id, label) =>
      `<button role="tab" class="tab ${s.tab === id ? "active" : ""}" data-tab="${id}" aria-selected="${s.tab === id}">${label}</button>`;
    let body;
    if (s.tab === "export") body = this._renderExport();
    else if (s.tab === "import") body = this._renderImport();
    else body = this._renderFix();

    this.shadowRoot.innerHTML = `
      <style>${STYLE}</style>
      <header>
        ${this._narrow ? `<ha-menu-button></ha-menu-button>` : ""}
        <h1>${this._t("title")}</h1>
      </header>
      <nav role="tablist">${tab("export", this._t("tabExport"))}${tab("import", this._t("tabImport"))}${tab("fix", this._t("tabFix"))}</nav>
      <main>${body}</main>`;

    const menu = this.shadowRoot.querySelector("ha-menu-button");
    if (menu) {
      menu.hass = this._hass;
      menu.narrow = this._narrow;
    }
    this._bind();
    if (focused) {
      const el = this.shadowRoot.getElementById(focused);
      if (el) {
        el.focus();
        if (el.id === "search") el.setSelectionRange(el.value.length, el.value.length);
      }
    }
  }

  _bind() {
    const root = this.shadowRoot;
    const on = (id, event, fn) => root.getElementById(id)?.addEventListener(event, fn);
    root.querySelectorAll("[data-tab]").forEach((el) =>
      el.addEventListener("click", () => {
        this._state.tab = el.dataset.tab;
        if (this._state.tab !== "export" && this._backups === null) this._loadBackups();
        this._render();
      })
    );
    on("search", "input", (e) => {
      this._state.search = e.target.value;
      root.getElementById("list").innerHTML = this._renderList();
      this._bindList();
    });
    on("area", "change", (e) => {
      this._state.area = e.target.value;
      this._render();
    });
    on("kind", "change", (e) => {
      this._state.kind = e.target.value;
      this._render();
    });
    on("all", "click", () => {
      this._visible().forEach((stat) => this._state.selected.add(stat.statistic_id));
      this._changed();
    });
    on("none", "click", () => {
      this._state.selected.clear();
      this._changed();
    });
    for (const id of ["preset", "period", "format", "csvStyle", "start", "end"]) {
      on(id, "change", (e) => {
        this._state[id] = e.target.value;
        this._changed();
      });
    }
    root.querySelectorAll('input[name="layout"]').forEach((el) =>
      el.addEventListener("change", () => {
        this._state.layout = el.value;
        this._changed();
      })
    );
    on("preview", "click", () => this._run("preview"));
    on("download", "click", () => this._run("download"));
    this._bindList();
    this._bindImport();
    this._bindFix();
    root.querySelectorAll("[data-undo]").forEach((el) => el.addEventListener("click", () => this._undo(el.dataset.undo)));
  }

  _bindList() {
    this.shadowRoot.querySelectorAll("#list input[type=checkbox]").forEach((el) =>
      el.addEventListener("change", () => {
        if (el.checked) this._state.selected.add(el.dataset.id);
        else this._state.selected.delete(el.dataset.id);
        this._persist();
        const count = this.shadowRoot.querySelector(".count");
        if (count) count.textContent = `${this._state.selected.size} ${this._t("selected")}`;
        this._preview = null;
      })
    );
  }

  _changed() {
    this._preview = null;
    this._message = null;
    this._persist();
    this._render();
  }
}

const STYLE = `
  :host { display: block; min-height: 100%; box-sizing: border-box;
    background: var(--primary-background-color); color: var(--primary-text-color);
    font-family: var(--ha-font-family-body, Roboto, sans-serif); }
  header { display: flex; align-items: center; gap: 8px; height: 56px; padding: 0 16px;
    background: var(--app-header-background-color, var(--primary-background-color));
    color: var(--app-header-text-color, var(--primary-text-color));
    border-bottom: 1px solid var(--divider-color); }
  h1 { font-size: 20px; font-weight: 400; margin: 0; }
  nav { display: flex; gap: 4px; padding: 8px 16px 0; max-width: 960px; margin: 0 auto; }
  .tab { border: none; background: none; color: var(--secondary-text-color); font: inherit;
    padding: 10px 14px; border-bottom: 2px solid transparent; cursor: pointer; }
  .tab.active { color: var(--primary-color); border-bottom-color: var(--primary-color); font-weight: 500; }
  main { max-width: 960px; margin: 0 auto; padding: 8px 16px 32px; }
  .card { background: var(--card-background-color); border-radius: var(--ha-card-border-radius, 12px);
    border: 1px solid var(--divider-color); padding: 16px; margin: 12px 0; }
  h2 { font-size: 16px; font-weight: 500; margin: 0 0 12px; }
  .muted, .hint, small, .meta { color: var(--secondary-text-color); }
  .hint { font-size: 13px; margin: 8px 0 0; }
  .what summary { cursor: pointer; font-weight: 500; }
  .what p { margin: 8px 0 0; line-height: 1.5; }
  input, select { font: inherit; color: var(--primary-text-color); background: var(--secondary-background-color, transparent);
    border: 1px solid var(--divider-color); border-radius: 8px; padding: 8px 10px; min-height: 40px; box-sizing: border-box; }
  input:focus, select:focus { outline: 2px solid var(--primary-color); outline-offset: -1px; }
  input[type=checkbox], input[type=radio] { min-height: 0; width: 18px; height: 18px; margin: 2px 0 0; accent-color: var(--primary-color); }
  .filters { display: grid; grid-template-columns: 2fr 1fr 1fr; gap: 8px; }
  .row { display: flex; align-items: center; gap: 8px; flex-wrap: wrap; margin: 8px 0; }
  .count { margin-left: auto; color: var(--secondary-text-color); font-size: 14px; }
  .list { list-style: none; margin: 0; padding: 0; max-height: 340px; overflow: auto;
    border: 1px solid var(--divider-color); border-radius: 8px; }
  .list li + li { border-top: 1px solid var(--divider-color); }
  .list label { display: grid; grid-template-columns: 24px 1fr; column-gap: 8px; padding: 8px 10px; cursor: pointer; }
  .list .name { grid-column: 2; }
  .list .meta { grid-column: 2; font-size: 12px; word-break: break-all; }
  .grid { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 12px; }
  .grid label { display: flex; flex-direction: column; gap: 4px; font-size: 14px; }
  .choices { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 8px; margin-bottom: 12px; }
  .choice { display: flex; gap: 10px; border: 1px solid var(--divider-color); border-radius: 8px; padding: 10px; cursor: pointer; }
  .choice:has(input:checked) { border-color: var(--primary-color); }
  .choice span { display: flex; flex-direction: column; gap: 4px; }
  .choice small { font-size: 12px; line-height: 1.4; }
  button { font: inherit; cursor: pointer; border-radius: 8px; }
  button.text { border: none; background: none; color: var(--primary-color); padding: 6px 4px; }
  .actions { display: flex; gap: 8px; justify-content: flex-end; margin: 12px 0; }
  .primary, .secondary { padding: 10px 18px; min-height: 40px; }
  .primary { background: var(--primary-color); color: var(--text-primary-color, #fff); border: none; }
  .secondary { background: none; color: var(--primary-color); border: 1px solid var(--primary-color); }
  button:disabled { opacity: 0.5; cursor: default; }
  .message { padding: 10px 12px; border-radius: 8px; margin: 12px 0; line-height: 1.4; }
  .message.error { background: rgba(219, 68, 55, 0.12); color: var(--error-color, #db4437); }
  .message.success { background: rgba(67, 160, 71, 0.12); color: var(--success-color, #43a047); }
  .message.info { background: rgba(3, 155, 229, 0.12); color: var(--info-color, #039be5); }
  .table { overflow: auto; }
  table { border-collapse: collapse; font-size: 13px; width: 100%; }
  th, td { text-align: left; padding: 6px 8px; border-bottom: 1px solid var(--divider-color); white-space: nowrap; }
  th { color: var(--secondary-text-color); font-weight: 500; }
  h2.section { margin: 20px 0 0; }
  h3 { font-size: 16px; font-weight: 500; margin: 0 0 4px; display: flex; align-items: center; gap: 8px; }
  .plan .meta { font-size: 13px; margin: 0 0 8px; word-break: break-all; }
  .badge { font-size: 11px; padding: 2px 8px; border-radius: 10px; background: var(--primary-color); color: var(--text-primary-color, #fff); }
  .drop { display: flex; align-items: center; justify-content: center; text-align: center; min-height: 96px; padding: 16px;
    border: 2px dashed var(--divider-color); border-radius: 12px; cursor: pointer; color: var(--secondary-text-color); }
  .drop.over, .drop:hover { border-color: var(--primary-color); color: var(--primary-color); }
  .drop input { position: absolute; width: 1px; height: 1px; opacity: 0; }
  .grid small { font-size: 12px; }
  .issues { list-style: none; padding: 0; margin: 8px 0; display: flex; flex-direction: column; gap: 6px; }
  .issues li { padding: 8px 10px; border-radius: 8px; line-height: 1.4; font-size: 14px; }
  .issues .error { background: rgba(219, 68, 55, 0.12); }
  .issues .warning { background: rgba(255, 152, 0, 0.14); }
  .issues .info, .issues .ok { background: var(--secondary-background-color, rgba(127, 127, 127, 0.08)); }
  .chart { margin: 12px 0 0; }
  .chart figcaption { display: flex; justify-content: space-between; flex-wrap: wrap; gap: 8px; font-size: 13px; color: var(--secondary-text-color); margin-bottom: 4px; }
  .legend i { display: inline-block; width: 14px; height: 3px; margin: 0 4px 3px 8px; vertical-align: middle; }
  .legend i.before { background: var(--secondary-text-color); }
  .legend i.after { background: var(--primary-color); }
  .plot { position: relative; padding-left: 64px; }
  .plot svg { width: 100%; height: 140px; display: block; overflow: visible; border-left: 1px solid var(--divider-color); border-bottom: 1px solid var(--divider-color); }
  .plot .ymax, .plot .ymin { position: absolute; left: 0; width: 60px; text-align: right; font-size: 11px; color: var(--secondary-text-color); }
  .plot .ymax { top: 0; }
  .plot .ymin { bottom: 0; }
  polyline { fill: none; stroke-width: 2; vector-effect: non-scaling-stroke; stroke-linejoin: round; }
  polyline.before { stroke: var(--secondary-text-color); stroke-dasharray: 4 3; }
  polyline.after, circle.after { stroke: var(--primary-color); }
  circle.after { fill: var(--primary-color); }
  circle.before { fill: var(--secondary-text-color); }
  .backups { list-style: none; margin: 0; padding: 0; }
  .backups li { display: flex; align-items: center; justify-content: space-between; gap: 12px; padding: 8px 0; }
  .backups li + li { border-top: 1px solid var(--divider-color); }
  .backups small { word-break: break-all; }
  .hours td.act { text-align: right; }
  .hours tr.gap td { background: rgba(255, 152, 0, 0.08); }
  .inline { display: inline-flex; gap: 6px; align-items: center; }
  .inline input { width: 120px; min-height: 34px; padding: 4px 8px; }
  .inline button { padding: 6px 12px; }
  @media (max-width: 600px) {
    .filters, .grid, .choices { grid-template-columns: 1fr; }
    .actions { flex-direction: column-reverse; }
    .actions button { width: 100%; }
  }
`;

if (!customElements.get("stats-porter-panel")) {
  customElements.define("stats-porter-panel", StatsPorterPanel);
}
