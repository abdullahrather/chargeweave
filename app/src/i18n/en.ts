const en = {
  map: {
    title: 'Find a charging point',
    freeNow: 'Free now',
    atLeast: '{power} or more',
    near: 'Near me',
    unknown: 'Your position couldn’t be found. You can move the map yourself.',
    list: 'In view',
    showList: 'Show the list',
    hideList: 'Show the map',
    group: '{count} sites',
    nothing: 'Nothing here fits. Move the map or change what you are looking for.',
    more: 'There are more here than the map can show. Zoom in to see them.',
    offline: 'No connection to the server. What you see may be out of date.',
    noMap: 'The map’s background can’t be loaded right now.',
    free: '{free} of {points} free',
    upTo: 'up to {power}',
  },
  plugs: { type_2: 'Type 2', ccs: 'CCS', chademo: 'CHAdeMO' },
  site: {
    loading: 'Loading',
    back: 'Back',
    directions: 'Directions',
    prices: 'Prices',
    points: 'Charging points',
    point: 'Charging point {number}',
    reserve: '{amount} are reserved on your card. You pay only what it costs.',
    runBy: 'Run by {name}',
    gone: 'Guests can’t pay here any more.',
    failed: 'This can’t be loaded right now.',
    retry: 'Try again',
  },
  states: { free: 'Free', in_use: 'In use', out_of_order: 'Out of order', offline: 'Not connected' },
  prices: {
    kinds: { energy: 'Energy', charging: 'Charging time', idle: 'Standing without charging', start: 'Start' },
    per: { energy: ' / kWh', charging: ' / h', idle: ' / h', start: '' },
    free: 'Charging is free.',
    taxIn: 'With {percent} % tax.',
    freeIdle: '{minutes} minutes without charging are free.',
  },
};

export type Dictionary = typeof en;
export default en;
