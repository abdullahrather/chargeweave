import type { Dictionary } from './en';

const de: Dictionary = {
  map: {
    title: 'Ladepunkt finden',
    freeNow: 'Jetzt frei',
    atLeast: 'ab {power}',
    near: 'In meiner Nähe',
    unknown: 'Ihr Standort konnte nicht bestimmt werden. Sie können die Karte selbst verschieben.',
    list: 'Im Ausschnitt',
    showList: 'Liste zeigen',
    hideList: 'Karte zeigen',
    group: '{count} Standorte',
    nothing: 'Hier passt nichts. Verschieben Sie die Karte oder ändern Sie die Auswahl.',
    more: 'Hier gibt es mehr, als die Karte zeigen kann. Vergrößern Sie sie, um alles zu sehen.',
    offline: 'Keine Verbindung zum Server. Was Sie sehen, kann veraltet sein.',
    noMap: 'Der Kartenhintergrund kann gerade nicht geladen werden.',
    free: '{free} von {points} frei',
    upTo: 'bis {power}',
  },
  plugs: { type_2: 'Typ 2', ccs: 'CCS', chademo: 'CHAdeMO' },
  site: {
    loading: 'Wird geladen',
    back: 'Zurück',
    directions: 'Route',
    prices: 'Preise',
    points: 'Ladepunkte',
    point: 'Ladepunkt {number}',
    reserve: '{amount} werden auf Ihrer Karte reserviert. Sie zahlen nur, was das Laden kostet.',
    runBy: 'Betrieben von {name}',
    gone: 'Hier können Gäste nicht mehr zahlen.',
    failed: 'Das kann gerade nicht geladen werden.',
    retry: 'Noch einmal versuchen',
  },
  states: { free: 'Frei', in_use: 'Belegt', out_of_order: 'Außer Betrieb', offline: 'Nicht verbunden' },
  prices: {
    kinds: { energy: 'Energie', charging: 'Ladezeit', idle: 'Stehen ohne Laden', start: 'Start' },
    per: { energy: ' / kWh', charging: ' / h', idle: ' / h', start: '' },
    free: 'Laden ist kostenlos.',
    taxIn: 'Mit {percent} % Steuer.',
    freeIdle: '{minutes} Minuten ohne Laden sind frei.',
  },
};

export default de;
