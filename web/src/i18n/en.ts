import type { Failure } from "@/lib/answers";
import type { Who } from "@/lib/contract";
import type { SettingState } from "@/lib/setting-state";
import type { Delivery, EventType, StationCertificate, UsageStep, Webhook } from "@/lib/api/client";
import type { components } from "@/lib/api/schema";

type Schemas = components["schemas"];

export type Dictionary = {
  meta: { title: string; description: string };
  nav: { skip: string; main: string; signIn: string; signUp: string; loading: string };
  home: { status: string; title: string; text: string; map: string; source: string };
  branding: {
    title: string;
    intro: string;
    open: string;
    colour: string;
    colourHint: string;
    pick: string;
    usual: string;
    logo: string;
    logoHint: string;
    upload: string;
    remove: string;
    preview: string;
    light: string;
    dark: string;
    examplePay: string;
    exampleLink: string;
    kept: string;
    runsOn: string;
    problems: { no_logo: string; logo_too_large: string };
  };
  developers: {
    title: string;
    intro: string;
    all: string;
    allText: string;
    contract: string;
    link: string;
    start: string;
    startText: string;
    keyText: string;
    example: string;
    errors: string;
    errorsText: string;
    status: string;
    meaning: string;
    refusals: Record<string, string>;
    webhooks: string;
    webhooksText: string;
    webhooksRest: string;
    event: string;
    when: string;
    sdk: string;
    sdkText: string;
    sdkOpen: string;
    count: string;
    countOne: string;
    group: string;
    english: string;
    operations: string;
    who: Record<Who, string>;
    parameters: string;
    fields: string;
    body: string;
    answer: string;
    refused: string;
    optional: string;
    models: string;
  };
  notFound: { title: string; home: string };
  error: { title: string; text: string; retry: string };
  fields: { name: string; email: string; password: string; newPassword: string; role: string };
  hints: { password: string };
  reasons: Record<Schemas["FieldProblem"], string>;
  errors: { generic: string; rateLimited: string; gone: string };
  conflicts: {
    no_sso: string;
    domain_known: string;
    too_many_domains: string;
    not_proven: string;
    domain_taken: string;
    dns_unreachable: string;
    provider_unusable: string;
    secret_needed: string;
    sso_not_tried: string;
    no_roaming: string;
    no_webhooks: string;
    no_assistant: string;
    assistant_is_off: string;
    conversation_is_over: string;
    not_about_a_station: string;
    no_plug_and_charge: string;
    plug_and_charge_is_on: string;
    plug_and_charge_is_off: string;
    not_a_contract: string;
    contract_stays: string;
    no_contracts: string;
    too_many_webhooks: string;
    webhook_paused: string;
    no_commands: string;
    card_not_allowed: string;
    no_party: string;
    has_partners: string;
    party_taken: string;
    partner_unreachable: string;
    no_common_version: string;
    no_position: string;
    not_planned_ahead: string;
    ends_too_early: string;
    over: string;
    nothing_to_update: string;
    nothing_to_set_back: string;
    unknown_model: string;
    campaign_running: string;
    campaign_over: string;
    ticket_known: string;
    steps_missing: string;
    ticket_done: string;
    checklist_used: string;
    checklist_begun: string;
    checklist_known: string;
    part_known: string;
    place_known: string;
    parts_left: string;
    too_few: string;
    last_owner: string;
    already_member: string;
    role_known: string;
    role_in_use: string;
    site_not_empty: string;
    circuit_in_use: string;
    identity_taken: string;
    station_offline: string;
    session_over: string;
    card_known: string;
    vehicle_known: string;
    plate_known: string;
    battery_size_unknown: string;
    card_refused: string;
    card_too_long: string;
    price_list_known: string;
    invoice_details_missing: string;
    price_list_usual: string;
    prices_known: string;
    in_the_past: string;
  };
  signUp: { title: string; done: string; haveAccount: string };
  resend: { question: string; submit: string; done: string };
  signIn: { title: string; wrong: string; notVerified: string; forgot: string; noAccount: string };
  verify: { title: string; intro: string; submit: string; done: string; failed: string };
  forgot: { title: string; intro: string; submit: string; done: string };
  reset: { title: string; intro: string; submit: string; done: string; failed: string; again: string };
  invitation: {
    title: string;
    intro: string;
    submit: string;
    signedOut: string;
    failed: string;
    wrongAccount: string;
  };
  account: { menu: string; organisations: string; title: string; newPassword: string; signOut: string };
  organisationData: {
    title: string;
    intro: string;
    export: string;
    remove: string;
    removeTitle: string;
    removeText: string;
    name: string;
    nameHint: string;
    otherName: string;
    paymentsOpen: string;
    partnersConnected: string;
  };
  yourData: {
    title: string;
    intro: string;
    copy: string;
    remove: string;
    removeTitle: string;
    removeText: string;
    lastOwner: string;
  };
  passkeys: {
    title: string;
    intro: string;
    signIn: string;
    none: string;
    new: string;
    name: string;
    nameHint: string;
    add: string;
    added: string;
    since: string;
    used: string;
    unused: string;
    remove: string;
    removeTitle: string;
    removeText: string;
    unsupported: string;
    who: string;
    whoText: string;
    confirm: string;
    confirmWithPasskey: string;
    confirmed: string;
    wrongPassword: string;
    unknown: string;
    stopped: string;
    known: string;
    unusable: string;
    tooMany: string;
  };
  roles: Record<Exclude<Schemas["Role"], "own">, { name: string; text: string }>;
  permissions: Record<Schemas["Permission"], { name: string; text: string }>;
  apiKeys: {
    title: string;
    intro: string;
    open: string;
    none: string;
    new: string;
    name: string;
    nameHint: string;
    valid: string;
    days: string;
    add: string;
    made: string;
    once: string;
    until: string;
    expired: string;
    used: string;
    unused: string;
    by: string;
    remove: string;
    removeTitle: string;
    removeText: string;
    use: string;
    useText: string;
    header: string;
    organisation: string;
  };
  sso: {
    title: string;
    intro: string;
    open: string;
    signIn: string;
    signInIntro: string;
    requiredIntro: string;
    email: string;
    go: string;
    otherWay: string;
    needed: string;
    toApp: string;
    toAppText: string;
    toAppButton: string;
    reasons: {
      sso_unknown: string;
      sso_unreachable: string;
      sso_failed: string;
      sso_wrong_address: string;
      sso_not_member: string;
      sso_other_person: string;
      refused: string;
    };
    domains: string;
    domainsText: string;
    noDomains: string;
    domain: string;
    domainHint: string;
    addDomain: string;
    proven: string;
    notProven: string;
    record: string;
    recordName: string;
    recordText: string;
    recordHint: string;
    check: string;
    deleteDomain: string;
    deleteDomainTitle: string;
    deleteDomainText: string;
    provider: string;
    providerText: string;
    kind: string;
    kinds: Record<NonNullable<Schemas["SsoOut"]["provider"]>["kind"], string>;
    redirect: string;
    redirectHint: string;
    samlUrl: string;
    samlUrlHint: string;
    metadata: string;
    metadataHint: string;
    issuer: string;
    issuerHint: string;
    clientId: string;
    clientSecret: string;
    keepSecret: string;
    newPeople: string;
    newPeopleHint: string;
    nobodyNew: string;
    save: string;
    saved: string;
    end: string;
    endTitle: string;
    endText: string;
    tryIt: string;
    tryItText: string;
    worked: string;
    needsDomain: string;
    tryButton: string;
    required: string;
    requiredText: string;
    leftOut: string;
    turnOn: string;
    turnOff: string;
    isOn: string;
    isOff: string;
    scim: {
      title: string;
      text: string;
      on: string;
      roles: string;
      url: string;
      token: string;
      once: string;
      begins: string;
      used: string;
      unused: string;
      turnOn: string;
      renew: string;
      renewTitle: string;
      renewText: string;
      turnOff: string;
      turnOffTitle: string;
      turnOffText: string;
    };
  };
  webhooks: {
    title: string;
    one: string;
    intro: string;
    open: string;
    none: string;
    new: string;
    url: string;
    urlHint: string;
    events: string;
    noEvents: string;
    eventNames: Record<EventType, string>;
    add: string;
    secret: string;
    once: string;
    states: { on: string; failing: string; paused: string; givenUp: string };
    use: string;
    useText: string;
    example: string;
    check: string;
    twice: string;
    by: string;
    why: Record<NonNullable<Webhook["paused"]>, string>;
    failing: string;
    since: string;
    test: string;
    testName: string;
    pause: string;
    goOn: string;
    change: string;
    save: string;
    saved: string;
    remove: string;
    removeTitle: string;
    removeText: string;
    deliveries: string;
    deliveriesText: string;
    all: string;
    noDeliveries: string;
    deliveryStates: Record<Delivery["state"], string>;
    answered: string;
    problems: Record<NonNullable<Delivery["problem"]>, string>;
    underWay: string;
    oneTry: string;
    tries: string;
    next: string;
    again: string;
  };
  ownRoles: {
    title: string;
    intro: string;
    usual: string;
    own: string;
    none: string;
    add: string;
    addText: string;
    change: string;
    changeText: string;
    name: string;
    may: string;
    nothing: string;
    save: string;
    members: string;
    member: string;
    nobody: string;
    remove: string;
    removeTitle: string;
    removeText: string;
    cancel: string;
  };
  organisations: {
    title: string;
    intro: string;
    none: string;
    create: string;
    name: string;
    submit: string;
    all: string;
    switch: string;
  };
  sites: {
    add: string;
    addIntro: string;
    name: string;
    address: string;
    submit: string;
    edit: string;
    save: string;
    saved: string;
    remove: string;
    removeTitle: string;
    removeText: string;
  };
  circuits: {
    title: string;
    of: string;
    intro: string;
    empty: string;
    limit: string;
    add: string;
    name: string;
    amps: string;
    ampsHint: string;
    parent: string;
    grid: string;
    change: string;
    remove: string;
    removeText: string;
    loose: string;
    looseText: string;
    wired: string;
    connection: string;
    circuit: string;
    none: string;
    stationAmps: string;
    stationAmpsHint: string;
    phases: string;
    phasesHint: string;
    building: string;
    notMeasured: string;
    buildingAmps: string;
    buildingAmpsHint: string;
    saveBuilding: string;
    meterText: string;
    meterAddress: string;
    meterAddressHint: string;
    newKey: string;
    newKeyTitle: string;
    newKeyText: string;
    newKeyDone: string;
    used: string;
    given: string;
    free: string;
    couldUse: string;
    takes: string;
    may: string;
    noCar: string;
    states: Record<Exclude<Schemas["PointPower"]["state"], "follows">, string>;
  };
  stations: {
    title: string;
    pages: string;
    previous: string;
    next: string;
    range: string;
    none: string;
    noneText: string;
    noneViewer: string;
    noStations: string;
    free: string;
    charging: string;
    outOfOrder: string;
    offlineCount: string;
    online: string;
    offline: string;
    never: string;
    lastSeen: string;
    add: string;
    addTo: string;
    name: string;
    identity: string;
    identityHint: string;
    submit: string;
    added: string;
    addedText: string;
    connect: string;
    connectText: string;
    address: string;
    addressHint: string;
    password: string;
    copy: string;
    copied: string;
    open: string;
    point: string;
    cable: string;
    noPoints: string;
    battery: string;
    since: string;
    details: string;
    vendor: string;
    model: string;
    serial: string;
    firmware: string;
    protocol: string;
    cardList: string;
    cardListKept: string;
    cardListMissing: string;
    site: string;
    manage: string;
    rename: string;
    renamed: string;
    newPassword: string;
    newPasswordTitle: string;
    newPasswordText: string;
    newPasswordDone: string;
    remove: string;
    removeTitle: string;
    removeText: string;
    error: string;
  };
  map: {
    views: string;
    list: string;
    map: string;
    title: string;
    sites: string;
    group: string;
    here: string;
    close: string;
    missing: string;
    place: string;
    noBackground: string;
    failed: string;
    position: string;
    positionHint: string;
    wrongPosition: string;
    zoomIn: string;
    zoomOut: string;
    credits: string;
    twoFingers: string;
    scroll: string;
    scrollMac: string;
  };
  alarms: {
    title: string;
    waiting: string;
    views: string;
    open: string;
    over: string;
    none: string;
    noneText: string;
    noneOver: string;
    older: string;
    wholeSite: string;
    closed: string;
    take: string;
    takenBy: string;
    notTaken: string;
    emails: string;
    emailsOn: string;
    emailsOff: string;
    emailsNever: string;
    turnOn: string;
    turnOff: string;
    change: string;
    rulesText: string;
    save: string;
    kinds: Record<Schemas["AlarmOut"]["kind"], string>;
    rules: Record<keyof Schemas["AlarmRules"], string>;
  };
  tickets: {
    title: string;
    intro: string;
    one: string;
    views: string;
    open: string;
    mine: string;
    done: string;
    none: string;
    noneText: string;
    noneMine: string;
    noneDone: string;
    next: string;
    first: string;
    add: string;
    addFor: string;
    name: string;
    description: string;
    where: string;
    wholeSite: string;
    kind: string;
    priority: string;
    state: string;
    due: string;
    dueOn: string;
    late: string;
    assignee: string;
    nobody: string;
    submit: string;
    update: string;
    updateSubmit: string;
    note: string;
    edit: string;
    save: string;
    saved: string;
    alarm: string;
    story: string;
    made: string;
    changed: string;
    given: string;
    taken: string;
    renamed: string;
    described: string;
    dueGone: string;
    listed: string;
    unlisted: string;
    kinds: Record<Schemas["TicketOut"]["kind"], string>;
    priorities: Record<Schemas["TicketOut"]["priority"], string>;
    states: Record<Schemas["TicketOut"]["state"], string>;
  };
  checklists: {
    title: string;
    intro: string;
    none: string;
    add: string;
    change: string;
    changeText: string;
    name: string;
    steps: string;
    step: string;
    ofStep: string;
    example: string;
    answer: string;
    unit: string;
    required: string;
    optional: string;
    up: string;
    down: string;
    remove: string;
    removeStep: string;
    addStep: string;
    incomplete: string;
    save: string;
    delete: string;
    deleteTitle: string;
    deleteText: string;
    progress: string;
    found: string;
    fine: string;
    wrong: string;
    unanswered: string;
    saveOf: string;
    drop: string;
    give: string;
    giveSubmit: string;
    ofTicket: string;
    noneFor: string;
    answers: Record<Schemas["TicketStepOut"]["answer"], string>;
  };
  parts: {
    title: string;
    intro: string;
    none: string;
    add: string;
    addText: string;
    name: string;
    number: string;
    few: string;
    fewHint: string;
    save: string;
    change: string;
    delete: string;
    deleteTitle: string;
    deleteText: string;
    left: string;
    nowhere: string;
    runningOut: string;
    countAgain: string;
    places: string;
    placesText: string;
    noPlaces: string;
    place: string;
    placeName: string;
    addPlace: string;
    renamePlace: string;
    deletePlace: string;
    saveOf: string;
    deleteOf: string;
    move: string;
    what: string;
    kinds: Record<"arrived" | "moved" | "removed" | "counted", string>;
    to: string;
    count: string;
    countNow: string;
    note: string;
    moveSubmit: string;
    story: string;
    nothing: string;
    told: Record<Schemas["MovementOut"]["kind"], string>;
    before: string;
    first: string;
    use: string;
    from: string;
    useSubmit: string;
    used: string;
    giveBack: string;
    giveBackOf: string;
  };
  photos: {
    title: string;
    of: string;
    open: string;
    add: string;
    addTo: string;
    sending: string;
    before: string;
    after: string;
    delete: string;
    close: string;
    problems: {
      no_photo: string;
      photo_too_large: string;
      photos_full: string;
      ticket_done: string;
      unreachable: string;
    };
  };
  statuses: Record<Schemas["Status"], string>;
  commands: {
    start: string;
    stop: string;
    unlock: string;
    unlockOf: string;
    restart: string;
    restartTitle: string;
    restartText: string;
    restartAtOnce: string;
    close: string;
    reopen: string;
    waiting: string;
    accepted: string;
    scheduled: string;
    rejected: string;
    not_supported: string;
    unanswered: string;
  };
  sitePlan: {
    title: string;
    of: string;
    intro: string;
    none: string;
    noStations: string;
    arrange: string;
    how: string;
    board: string;
    tray: string;
    trayEmpty: string;
    rest: string;
    takeOff: string;
    chosen: string;
    isAt: string;
    isOff: string;
    taken: string;
    save: string;
  };
  costs: {
    title: string;
    soFar: string;
    by: string;
    older: string;
    olderText: string;
  };
  revenue: {
    title: string;
    intro: string;
    ledger: string;
    year: string;
    none: string;
    net: string;
    tax: string;
    owed: string;
    provider: string;
    fees: string;
    owners: string;
    byMonth: string;
    bySite: string;
    site: string;
    months: string;
    ledgerText: string;
    search: string;
    month: string;
    anyMonth: string;
    show: string;
    export: string;
    journal: string;
    what: string;
    booked: string;
    amount: string;
    charged: string;
    paid: string;
    refunded: string;
    settled: string;
    fee: string;
    takesBack: string;
    takenBack: string;
    split: string;
    nothing: string;
    end: string;
    older: string;
  };
  publicMap: {
    title: string;
    text: string;
    plug: string;
    anyPlug: string;
    plugs: Record<Schemas["GuestSite"]["plugs"][number], string>;
    power: string;
    anyPower: string;
    atLeast: string;
    upTo: string;
    near: string;
    unknown: string;
    inView: string;
    free: string;
    open: string;
    nothing: string;
    more: string;
    failed: string;
    back: string;
    directions: string;
    reserve: string;
    points: string;
    outlet: string;
    outletHint: string;
    notStated: string;
    kilowatts: string;
    saveOutlet: string;
  };
  guests: {
    settings: string;
    settingsText: string;
    reserve: string;
    reserveHint: string;
    codes: string;
    codesText: string;
    codesOff: string;
    print: string;
    scan: string;
    codeOf: string;
    states: Record<"free" | "in_use" | "out_of_order" | "offline", string>;
    wait: Record<"in_use" | "out_of_order" | "offline", string>;
    prices: string;
    how: string;
    stepReserve: string;
    stepPlug: string;
    stepPay: string;
    pay: string;
    refused: string;
    runBy: string;
    refusals: Record<"guests_refused" | "point_not_free" | "payments_unreachable", string>;
    title: string;
    steps: Record<Schemas["GuestStep"], string>;
    headlines: Record<Schemas["GuestStep"], string>;
    texts: Record<Schemas["GuestStep"], string>;
    live: string;
    used: string;
    ofReserved: string;
    battery: string;
    since: string;
    receipt: string;
    paidByCard: string;
    refunded: string;
    again: string;
    keep: string;
    keepReceipt: string;
    forCompany: string;
    billTo: string;
    billToHint: string;
    sendInvoice: string;
    emailHint: string;
    sent: string;
    waits: string;
    stop: string;
    stopTitle: string;
    stopText: string;
    cancel: string;
    cancelTitle: string;
    cancelText: string;
    goOn: string;
    backToApp: string;
  };
  invoices: {
    title: string;
    settings: string;
    settingsText: string;
    name: string;
    address: string;
    taxNumber: string;
    prefix: string;
    prefixHint: string;
    invoice: string;
    cancellation: string;
  };
  settlements: {
    title: string;
    text: string;
    none: string;
    end: string;
    older: string;
    file: string;
    siteTitle: string;
    siteText: string;
    name: string;
    address: string;
    percent: string;
    percentHint: string;
    perKwh: string;
    perKwhHint: string;
    save: string;
    remove: string;
    removeTitle: string;
    removeText: string;
    keep: string;
    soFar: string;
    nothingYet: string;
    of: string;
  };
  payments: {
    title: string;
    text: string;
    states: Record<"open" | "expired" | "reserved" | "released" | "captured" | "failed", string>;
    reserved: string;
    refunded: string;
    none: string;
    end: string;
    older: string;
    check: string;
    agreeing: string;
    differing: string;
    agree: string;
    differ: string;
    until: string;
    provider: string;
    ledger: string;
    last: string;
    kinds: Record<string, string>;
    more: string;
  };
  priceLists: {
    title: string;
    intro: string;
    none: string;
    add: string;
    name: string;
    prices: string;
    order: string;
    kind: string;
    price: string;
    part: string;
    up: string;
    down: string;
    remove: string;
    removePart: string;
    addPart: string;
    sometimes: string;
    fromTime: string;
    untilTime: string;
    quarters: string;
    days: string;
    fromDay: string;
    untilDay: string;
    day: string;
    anyMonth: string;
    currency: string;
    tax: string;
    idleFree: string;
    from: string;
    fromHint: string;
    wrong: string;
    wrongPart: string;
    save: string;
    saved: string;
    example: string;
    at: string;
    kwh: string;
    chargingMinutes: string;
    idleMinutes: string;
    exampleLater: string;
    total: string;
    ofThat: string;
    free: string;
    taxIn: string;
    freeIdle: string;
    usual: string;
    chosenAt: string;
    nowTitle: string;
    since: string;
    change: string;
    comes: string;
    withdraw: string;
    past: string;
    pastText: string;
    whereTitle: string;
    whereText: string;
    usualText: string;
    where: string;
    sites: string;
    stations: string;
    choose: string;
    unchoose: string;
    makeUsual: string;
    rename: string;
    deleteList: string;
    deleteTitle: string;
    deleteText: string;
    kinds: Record<Schemas["PartKind"], string>;
    per: Record<Schemas["PartKind"], string>;
    units: Record<Schemas["PartKind"], string>;
  };
  reservations: {
    reserve: string;
    title: string;
    text: string;
    card: string;
    cardHint: string;
    until: string;
    untilHint: string;
    noCards: string;
    keptFor: string;
    someone: string;
    keptUntil: string;
    unsure: string;
    cancel: string;
    cancelled: string;
    here: string;
    place: string;
    refused: Record<"Occupied" | "Faulted" | "Unavailable", string>;
  };
  bulk: {
    title: string;
    intro: string;
    search: string;
    state: string;
    anyState: string;
    all: string;
    nothing: string;
    chosen: string;
    restartTitle: string;
    restartText: string;
    closeTitle: string;
    closeText: string;
    reopenTitle: string;
    reopenText: string;
    restartAtOnce: string;
    before: string;
    done: string;
    progress: string;
    stop: string;
    stopped: string;
    everyone: string;
    noneSoFar: string;
    first: string;
    more: string;
    statuses: Record<Schemas["CommandStatus"], string>;
  };
  plugAndCharge: {
    title: string;
    intro: string;
    own: string;
    turnOn: string;
    turnOff: string;
    turnOffTitle: string;
    turnOffText: string;
    stations: string;
    none: string;
    until: string;
    states: { ready: string; waiting: string; refused: string };
    refused: Record<NonNullable<StationCertificate["refused"]>, string>;
    root: string;
    rootText: string;
    ends: string;
    fingerprint: string;
    download: string;
    contracts: string;
    contractsText: string;
    toCards: string;
  };
  firmware: {
    title: string;
    intro: string;
    none: string;
    unknownVersion: string;
    stations: string;
    oneStation: string;
    update: string;
    running: string;
    campaigns: string;
    campaign: string;
    add: string;
    addText: string;
    model: string;
    version: string;
    versionHint: string;
    address: string;
    addressHint: string;
    waves: string;
    wavesHint: string;
    waitHours: string;
    mostFailures: string;
    mostFailuresHint: string;
    start: string;
    progress: string;
    done: string;
    wave: string;
    nextWave: string;
    pausedByPerson: string;
    pausedByFailures: string;
    stopped: string;
    finished: string;
    pause: string;
    goOn: string;
    tryAgain: string;
    stop: string;
    stopTitle: string;
    stopText: string;
    has: string;
    statuses: Record<Schemas["UpdateOut"]["status"], string>;
    failures: Record<NonNullable<Schemas["UpdateOut"]["failure"]>, string>;
  };
  roaming: {
    share: string;
    shareText: string;
    street: string;
    postalCode: string;
    city: string;
    shareNow: string;
    isShared: string;
    unshare: string;
    unreachable: string;
    title: string;
    intro: string;
    open: string;
    unavailable: string;
    partners: string;
    save: string;
    who: string;
    whoText: string;
    country: string;
    countryHint: string;
    party: string;
    partyHint: string;
    name: string;
    inviteTitle: string;
    inviteText: string;
    invite: string;
    handOver: string;
    url: string;
    urlHint: string;
    token: string;
    tokenOnce: string;
    joinTitle: string;
    joinText: string;
    join: string;
    joined: string;
    end: string;
    endTitle: string;
    endText: string;
    remove: string;
    removeTitle: string;
    removeText: string;
    cpo: string;
    emsp: string;
    states: Record<"invited" | "connecting" | "connected" | "ended", string>;
  };
  /** What our cards do at the stations of roaming partners. */
  elsewhere: {
    title: string;
    intro: string;
    sites: string;
    sitesIntro: string;
    search: string;
    find: string;
    all: string;
    none: string;
    notFound: string;
    next: string;
    previous: string;
    of: string;
    free: string;
    points: string;
    noPoints: string;
    states: Record<Schemas["PartnerPointState"], string>;
    prices: string;
    pricesNumber: string;
    noPrices: string;
    ownWords: string;
    net: string;
    withoutTax: string;
    withTax: string;
    atLeast: string;
    atMost: string;
    firstCounts: string;
    from: string;
    upTo: string;
    until: string;
    reserved: string;
    start: string;
    startText: string;
    point: string;
    card: string;
    cardHint: string;
    noCards: string;
    started: string;
    stop: string;
    stopped: string;
    refused: Partial<Record<string, string>>;
    unanswered: string;
    open: string;
    openText: string;
    noneOpen: string;
    ongoing: string;
    over: string;
    unknownPlace: string;
    unknownCard: string;
    soFar: string;
    bills: string;
    billsText: string;
    noBills: string;
    noneWrong: string;
    onlyWrong: string;
    allBills: string;
    older: string;
    newest: string;
    number: string;
    problems: Record<Schemas["BillProblem"], string>;
    expected: string;
    unchecked: Record<NonNullable<Schemas["PartnerBillOut"]["unchecked"]>, string>;
    takesBack: string;
    takenBack: string;
  };
  analytics: {
    title: string;
    intro: string;
    period: string;
    lastDays: string;
    first: string;
    last: string;
    step: string;
    steps: Record<UsageStep, string>;
    site: string;
    allSites: string;
    show: string;
    energy: string;
    connected: string;
    revenue: string;
    uptimeBefore: string;
    change: string;
    changeOneDay: string;
    none: string;
    busyHours: string;
    busiest: string;
    cars: string;
    notReached: string;
    bySite: string;
    topStations: string;
    station: string;
    export: string;
  };
  forecast: {
    title: string;
    of: string;
    open: string;
    intro: string;
    tooEarly: string;
    total: string;
    perHour: string;
    off: string;
    byDay: string;
    byHour: string;
    how: string;
    methods: Record<NonNullable<Schemas["Forecast"]["method"]>, string>;
    tried: string;
    limits: string;
  };
  assistant: {
    title: string;
    intro: string;
    examples: string;
    questions: string[];
    question: string;
    ask: string;
    stop: string;
    looking: string;
    lookedUp: string;
    sources: Record<string, string>;
    otherSource: string;
    conversations: string;
    onlyYou: string;
    fresh: string;
    over: string;
    off: string;
    remove: string;
    removeTitle: string;
    removeText: string;
    limit: string;
    failures: Record<Failure, string>;
    settingsOn: string;
    settingsOff: string;
    turnOn: string;
    turnOff: string;
  };
  why: {
    title: string;
    intro: string;
    find: string;
    findFor: string;
    again: string;
    canBeWrong: string;
    findings: string;
    messages: string;
    ofStation: string;
    unknown: string;
    ticket: string;
    make: string;
    made: string;
    earlier: string;
  };
  growth: {
    title: string;
    of: string;
    open: string;
    intro: string;
    more: string;
    patience: string;
    points: string;
    asNeeded: string;
    work: string;
    tooEarly: string;
    cars: string;
    now: string;
    pointsNeeded: string;
    connection: string;
    beyond: string;
    peak: string;
    byPoints: string;
    byConnection: string;
    byConnectionOne: string;
    turnedAway: string;
    waited: string;
    wait: string;
    fuse: string;
    power: string;
    short: string;
    lacked: string;
    enough: string;
    how: string;
    howText: string;
    limits: string;
  };
  uptime: {
    title: string;
    intro: string;
    none: string;
    up: string;
    down: string;
    planned: string;
    now: string;
    bySite: string;
    byPoint: string;
    points: string;
    onePoint: string;
    export: string;
    exportDowntimes: string;
    maintenance: string;
    maintenanceText: string;
    nonePlanned: string;
    plan: string;
    where: string;
    begins: string;
    beginsHint: string;
    ends: string;
    reason: string;
    reasonHint: string;
    endNow: string;
    endTitle: string;
    endText: string;
    callOff: string;
    callOffTitle: string;
    callOffText: string;
    downFor: string;
    plannedFor: string;
    since: string;
    reported: string;
    reportedText: string;
    noneReported: string;
    connector: string;
    states: Record<"offline" | "faulted" | "unavailable", string>;
  };
  stationSettings: {
    title: string;
    intro: string;
    none: string;
    of: string;
    open: string;
    setUp: string;
    change: string;
    editText: string;
    names201: string;
    name: string;
    value: string;
    ofRow: string;
    remove: string;
    addRow: string;
    save: string;
    nameless: string;
    invalid: string;
    empty: string;
    shouldBe: string;
    other: string;
    right: string;
    different: string;
    missing: string;
    unread: string;
    stations: string;
    noneDifferent: string;
    noneYet: string;
    setBack: string;
    setAllBack: string;
    setAllBackTitle: string;
    setAllBackText: string;
    previous: string;
    next: string;
    states: Record<SettingState, string>;
  };
  vehicles: {
    title: string;
    intro: string;
    none: string;
    noneText: string;
    add: string;
    name: string;
    plate: string;
    batteryKwh: string;
    keeps: string;
    keepsHint: string;
    keepsShort: string;
    site: string;
    noSite: string;
    submit: string;
    added: string;
    holds: string;
    chargingAt: string;
    away: string;
    details: string;
    plateShort: string;
    batteryShort: string;
    cards: string;
    noCards: string;
    addCard: string;
    giveCard: string;
    noSessions: string;
    older: string;
    newest: string;
    end: string;
    change: string;
    save: string;
    saved: string;
    remove: string;
    removeTitle: string;
    removeText: string;
  };
  cards: {
    title: string;
    unknownRefused: string;
    unknownAccepted: string;
    change: string;
    search: string;
    find: string;
    none: string;
    notFound: string;
    end: string;
    older: string;
    all: string;
    valid: string;
    blocked: string;
    expired: string;
    until: string;
    block: string;
    unblock: string;
    add: string;
    label: string;
    labelHint: string;
    number: string;
    numberHint: string;
    expires: string;
    atPartners: string;
    atPartnersText: string;
    alsoAtPartners: string;
    allowAtPartners: string;
    onlyHere: string;
    vehicleOptional: string;
    vehicleOf: string;
    noVehicle: string;
    submit: string;
    added: string;
    remove: string;
    removeTitle: string;
    removeText: string;
    contract: string;
    addContract: string;
    contractText: string;
    contractSubmit: string;
    contractMade: string;
    contractOnce: string;
    contractCertificate: string;
    contractKey: string;
    contractRoot: string;
    renew: string;
    renewTitle: string;
    renewText: string;
  };
  messages: {
    title: string;
    ofSession: string;
    intro: string;
    action: string;
    sender: string;
    both: string;
    fromStation: string;
    fromGateway: string;
    filter: string;
    unreadable: string;
    request: string;
    answer: string;
    answered: string;
    error: string;
    unanswered: string;
    none: string;
    notFound: string;
    end: string;
    older: string;
    all: string;
  };
  sessions: {
    one: string;
    ended: string;
    duration: string;
    averagePower: string;
    battery: string;
    powerCurve: string;
    energyCurve: string;
    batteryCurve: string;
    returned: string;
    returnedPower: string;
    returnedCurve: string;
    returnedPowerCurve: string;
    valueAfter: string;
    noCurve: string;
    asTable: string;
    table: string;
    details: string;
    vehicle: string;
    startedBy: string;
    startedAt: string;
    endedAt: string;
    reason: string;
    /** In the words of OCPP. */
    reasons: Record<
      "Local" | "Remote" | "EVDisconnected" | "DeAuthorized" | "PowerLoss" | "EmergencyStop" | "Reboot" | "SOCLimitReached" | "EnergyLimitReached" | "TimeLimitReached",
      string
    >;
    unknownCard: string;
    partner: string;
    addCard: string;
    end_unknown: string;
    reports_missing: string;
    title: string;
    none: string;
    end: string;
    station: string;
    point: string;
    time: string;
    energy: string;
    power: string;
    ongoing: string;
    older: string;
    newest: string;
  };
  battery: {
    size: string;
    full: string;
    takes: string;
    gives: string;
    rests: string;
    silent: string;
    kwh: string;
    kwhHint: string;
    kw: string;
    kwHint: string;
    save: string;
    controllerText: string;
    address: string;
    newKey: string;
    newKeyTitle: string;
    newKeyText: string;
    newKeyDone: string;
  };
  solar: {
    title: string;
    text: string;
    onTop: string;
    onTopHint: string;
    fedIn: string;
    fedInHint: string;
    save: string;
    leftOver: string;
  };
  departures: {
    title: string;
    of: string;
    intro: string;
    none: string;
    noDeparture: string;
    toPercent: string;
    short: string;
    comesFirst: string;
    readyAt: string;
    levelUnknown: string;
    states: Record<Schemas["ReadinessOut"]["state"], string>;
  };
  timetable: {
    title: string;
    none: string;
    add: string;
    change: string;
    week: string;
    weekHint: string;
    copy: string;
    stays: string;
    need: string;
    unit: string;
    percent: string;
    kwh: string;
    percentHint: string;
    kwhHint: string;
    exceptions: string;
    exceptionsHint: string;
    day: string;
    time: string;
    addDay: string;
    removeDay: string;
    save: string;
    saved: string;
    remove: string;
    wrong: string;
    next: string;
    leaves: string;
  };
  stays: {
    title: string;
    text: string;
    hours: string;
    hoursHint: string;
    kwh: string;
    kwhHint: string;
    leavesAt: string;
    needs: string;
    needsValue: string;
    usual: string;
    byTimetable: string;
    toPercent: string;
    levelUnknown: string;
    change: string;
    time: string;
    timeHint: string;
    wanted: string;
    wantedHint: string;
    save: string;
    asUsual: string;
    waits: string;
  };
  whyPower: {
    title: string;
    since: string;
    before: string;
    all: string;
    upTo: string;
    givesUpTo: string;
    nothing: string;
    unlimited: string;
    reasons: Record<"station" | "car" | "price" | "waits" | "circuit" | "turn" | "gives" | "uncontrolled" | "free", string>;
    cars: string;
    first: string;
    comesFirst: string;
    others: string;
    onePhase: string;
  };
  whatIf: {
    title: string;
    open: string;
    intro: string;
    day: string;
    amps: string;
    kwh: string;
    kw: string;
    asNow: string;
    work: string;
    cars: string;
    oneCar: string;
    ways: Record<"was" | "at_once" | "planned", string>;
    about: Record<"was" | "at_once" | "planned", string>;
    got: string;
    short: string;
    battery: string;
    unused: string;
    how: string;
    leftOut: string;
    nobody: string;
    noPrices: string;
  };
  prices: {
    title: string;
    text: string;
    now: string;
    cheapest: string;
    cheapestAt: string;
    average: string;
    today: string;
    tomorrow: string;
    later: string;
    none: string;
    unit: string;
    asTable: string;
    table: string;
    time: string;
    price: string;
    source: string;
  };
  members: {
    title: string;
    you: string;
    roleOf: string;
    save: string;
    saved: string;
    remove: string;
    removeTitle: string;
    removeText: string;
    leave: string;
    leaveTitle: string;
    leaveText: string;
    cancel: string;
    invite: string;
    inviteSubmit: string;
    invited: string;
    pending: string;
    until: string;
    revoke: string;
    revokeOf: string;
  };
  history: {
    title: string;
    intro: string;
    uninvited: string;
    somebody: string;
    someone: string;
    key: string;
    older: string;
    newest: string;
    end: string;
    actions: Record<Schemas["Action"], string>;
    commands: Record<Schemas["AnyCommand"]["kind"], string>;
  };
  settings: {
    title: string;
    rename: string;
    submit: string;
    done: string;
    unknownCards: string;
    unknownCardsText: string;
    drivers: string;
    driversText: string;
    driversAfter: string;
    months: string;
    never: string;
    save: string;
    saved: string;
  };
  search: {
    open: string;
    control: string;
    placeholder: string;
    close: string;
    results: string;
    kinds: Record<"page" | Schemas["Hit"]["kind"], string>;
    count: string;
    none: string;
    failed: string;
  };
};

export const en: Dictionary = {
  meta: {
    title: "Chargeweave",
    description: "Open-source platform for running electric-car charging networks.",
  },
  nav: { skip: "Skip to content", main: "Organisation", signIn: "Sign in", signUp: "Create account", loading: "Loading" },
  home: {
    status: "In early development",
    title: "Run a charging network, from the plug to the invoice",
    text: "Chargeweave will connect chargers from any maker, share the available power between cars, and handle tariffs, payments and roaming. It is open source.",
    map: "Find a charging point",
    source: "Follow the work on GitHub",
  },
  branding: {
    title: "Look for guests",
    intro: "Your name, your colour and your logo on the pages where guests pay, on their invoices and in the email that brings them.",
    open: "Change the look",
    colour: "Colour",
    colourHint: "Such as #0a7d4b. Any colour works: whatever is written on it or in it is made readable.",
    pick: "Pick a colour",
    usual: "Use the usual colours",
    logo: "Logo",
    logoHint: "PNG, JPEG or WebP. A PNG with a transparent background looks best.",
    upload: "Use this logo",
    remove: "Remove the logo",
    preview: "Preview",
    light: "On a light page",
    dark: "On a dark page",
    examplePay: "Pay",
    exampleLink: "Receipt",
    kept: "Invoices keep the look that they were issued with.",
    runsOn: "Runs on Chargeweave, open source",
    problems: { no_logo: "This file isn't a picture that can be opened. PNG, JPEG and WebP work.", logo_too_large: "This picture is too large. It can have 2 MB at most." },
  },
  developers: {
    title: "The API",
    intro: "Everything that the control room does goes through this API, so your programs can do it too: fetch sessions for your accounting, watch your stations or start a charge.",
    all: "All operations",
    allText: "By what they are about. Each page has the types that its operations take and give.",
    contract: "OpenAPI file",
    link: "For developers",
    start: "Your first request",
    startText: "Make a key under Settings, API keys. That page also shows the ID of your organisation. Send the key in the Authorization header with every request. Bodies and answers are JSON, times are in UTC as in ISO 8601.",
    keyText: "A key may do what its role allows, but it never manages members, roles, webhooks or other keys. Keep it on your server: whoever has it can use it.",
    example: "Lists your sites",
    errors: "When something is refused",
    errorsText: "The answer has a code that stays the same, a message for people that may change, and the fields that are wrong, if it is about fields.",
    status: "Status",
    meaning: "Meaning",
    refusals: {
      "400": "The link is unknown, used or expired.",
      "401": "The key or the sign-in is missing, wrong or expired.",
      "403": "The role doesn't allow it.",
      "404": "It doesn't exist, or it belongs to someone else.",
      "409": "It doesn't fit how things are now. The code says why.",
      "413": "It is too large.",
      "422": "Some fields are missing or not valid.",
      "429": "Too many tries. Wait before the next one.",
      "503": "Something that it needs can't be reached. Try again soon.",
    },
    webhooks: "Webhooks",
    webhooksText: "Instead of asking again and again, have your program told. Add its address under Settings, Webhooks. The message holds only IDs, the rest is in the API.",
    webhooksRest: "Messages are signed as in Standard Webhooks. Check the signature before you believe one, for example with the SDK:",
    event: "Event",
    when: "Sent when",
    sdk: "SDK for TypeScript and JavaScript",
    sdkText: "A method for each operation, with the types of what goes in and what comes back. For other languages, the OpenAPI file can be turned into a client.",
    sdkOpen: "How to install it",
    count: "{count} operations",
    countOne: "1 operation",
    group: "{name} in the API",
    english: "",
    operations: "Operations",
    who: { key: "API key or signed in", person: "Only signed in, not with a key", anyone: "Open to everyone", device: "With the key of the device" },
    parameters: "Parameters",
    fields: "Fields",
    body: "Body",
    answer: "Answer",
    refused: "Can be refused with",
    optional: "optional",
    models: "Types",
  },
  notFound: { title: "This page doesn't exist", home: "Go to the start page" },
  error: {
    title: "This page can't be shown right now",
    text: "The server didn't answer as expected. Please try again in a moment.",
    retry: "Try again",
  },
  fields: { name: "Name", email: "Email address", password: "Password", newPassword: "New password", role: "Role" },
  hints: { password: "At least 10 characters." },
  reasons: {
    required: "Please fill this in.",
    invalid: "This doesn't look right.",
    too_short: "Please use at least 10 characters.",
    too_long: "This is too long.",
  },
  errors: {
    generic: "Something went wrong. Please try again.",
    rateLimited: "Too many tries. Please wait a while, then try again.",
    gone: "This has changed in the meantime. Please reload the page.",
  },
  conflicts: {
    no_sso: "This server isn't set up for single sign-on. Whoever runs it has to set SECRETS_KEY.",
    domain_known: "This domain is there already.",
    too_many_domains: "There can be at most 20 domains.",
    not_proven: "The DNS doesn't have this record yet. If you have just added it, try again in a few minutes.",
    domain_taken: "Another organisation has already shown that this domain is its own.",
    dns_unreachable: "The DNS gives no answer right now. Try again soon.",
    provider_unusable: "Nothing usable was found there. The address has to be that of the issuer, or of the metadata with SAML, begin with https:// and be reachable from the internet.",
    secret_needed: "Enter the client secret again, because the issuer or the client ID is another one now.",
    sso_not_tried: "Sign in with it once first, so that nobody is shut out.",
    no_commands: "This partner takes no commands.",
    card_not_allowed: "This card may not charge at partners' stations any more.",
    no_roaming: "This server isn't set up for roaming.",
    no_webhooks: "This server isn't set up for webhooks. Whoever runs it has to set SECRETS_KEY.",
    no_assistant: "This server isn't set up for an AI model.",
    assistant_is_off: "The assistant has been turned off for this organisation.",
    conversation_is_over: "This conversation can't go on. Please begin a new one.",
    not_about_a_station: "This alarm is about a vehicle, not about a station.",
    no_plug_and_charge: "This server isn't set up for certificates. Whoever runs it has to set SECRETS_KEY.",
    plug_and_charge_is_on: "Plug and Charge is on already.",
    plug_and_charge_is_off: "Turn on Plug and Charge for your stations first.",
    not_a_contract: "This card isn't a contract of a car.",
    contract_stays: "A contract of a car only counts at your own stations.",
    no_contracts: "This station can't be reserved for a contract of a car. That needs OCPP 2.0.1 or 2.1.",
    too_many_webhooks: "There can be at most 10 webhooks. Delete one first.",
    webhook_paused: "The webhook is paused. Let it go on first.",
    no_party: "Say first who you are to partners.",
    has_partners: "Your partners know you by the old party ID. End the partnerships first.",
    party_taken: "Another organisation has this party ID.",
    partner_unreachable: "The partner's server can't be reached or refused the token. Check the address, and ask for a new token if this one was used before.",
    no_common_version: "The partner's server speaks neither OCPI 2.3.0 nor 2.2.1.",
    no_position: "Choose the site's position on the map above first, and save it.",
    not_planned_ahead: "Maintenance can only be planned ahead. Choose a later beginning, or leave it empty for now.",
    ends_too_early: "Maintenance has to end after it begins.",
    over: "This maintenance is over already.",
    nothing_to_set_back: "Everything is as it should be already.",
    unknown_model: "No station is of this model any more.",
    nothing_to_update: "All stations of this model have this version already.",
    campaign_running: "This model is being updated already. Wait for that update, or stop it first.",
    campaign_over: "This update is over already. Start a new one if you need to.",
    ticket_known: "This alarm already has a ticket. Reload the page to see it.",
    steps_missing: "Some required steps of the checklist have no answer yet.",
    ticket_done: "This ticket is done. Open it again to change this.",
    checklist_used: "The ticket has this checklist already.",
    checklist_begun: "Somebody has begun with this checklist. Take back its answers and photos first.",
    checklist_known: "Another checklist has this name already.",
    part_known: "Another part has this name already.",
    place_known: "Another place has this name already.",
    parts_left: "There are still parts. Move or remove them first.",
    too_few: "There aren't that many there. Count again if there are.",
    last_owner: "An organisation needs at least one owner. Make someone else an owner first.",
    already_member: "This address already belongs to a member.",
    role_known: "Another role has this name already.",
    role_in_use: "A member, an open invitation or an API key has this role. Give them another one first.",
    site_not_empty: "Remove the stations at this site first.",
    circuit_in_use: "Take the stations and circuits off it first.",
    identity_taken: "Another station of yours has this identity already.",
    station_offline: "The station isn't connected right now.",
    session_over: "This charging session is already over.",
    card_known: "A card with this number is there already.",
    vehicle_known: "Another vehicle has this name already.",
    battery_size_unknown: "Say first how much the battery holds: a percentage needs that.",
    plate_known: "Another vehicle has this licence plate already.",
    card_refused: "This card is blocked or has expired.",
    card_too_long: "This station takes no card numbers longer than 20 characters.",
    price_list_known: "Another price list has this name already.",
    invoice_details_missing: "Guests get an invoice. An owner has to enter in the settings first who it is from.",
    price_list_usual: "Make another price list the usual one first.",
    prices_known: "There are new prices for that moment already.",
    in_the_past: "Prices can't be changed for the past.",
  },
  signUp: {
    title: "Create your account",
    done: "Almost there. We've sent a link to {email}. Open it to confirm your email address.",
    haveAccount: "Already have an account?",
  },
  resend: {
    question: "No email?",
    submit: "Send the link again",
    done: "If the address needs confirming, a new link is on its way.",
  },
  signIn: {
    title: "Sign in",
    wrong: "The email address or password is wrong.",
    notVerified: "Confirm your email address first, with the link we sent you.",
    forgot: "Forgot your password?",
    noAccount: "New to Chargeweave?",
  },
  verify: {
    title: "Confirm your email address",
    intro: "One click and your account is ready.",
    submit: "Confirm my email address",
    done: "Your email address is confirmed. You can sign in now.",
    failed: "This link doesn't work any more. It may have been used already or be older than 24 hours.",
  },
  forgot: {
    title: "Forgot your password?",
    intro: "Enter your email address and we'll send you a link to choose a new one.",
    submit: "Send the link",
    done: "If there is an account for {email}, a link is on its way. It works for one hour.",
  },
  reset: {
    title: "Choose a new password",
    intro: "Afterwards, sign in again on every device.",
    submit: "Save the new password",
    done: "Your new password is saved. You can sign in with it now.",
    failed: "This link doesn't work any more. It may have been used already or be older than an hour.",
    again: "Get a new link",
  },
  invitation: {
    title: "Join an organisation",
    intro: "Someone invited you to work with them on Chargeweave.",
    submit: "Accept the invitation",
    signedOut:
      "Sign in with the address the invitation was sent to. If you don't have an account yet, create one with that address, then open the link in the invitation again.",
    failed: "This invitation doesn't work any more. It may have been used, taken back or replaced, or be older than 7 days.",
    wrongAccount: "This invitation is for another email address. Sign out, then sign in with the address it was sent to.",
  },
  account: { menu: "account menu", organisations: "Organisations", title: "Your account", newPassword: "Choose a new password", signOut: "Sign out" },
  organisationData: {
    title: "Data of the organisation",
    intro: "The export is a ZIP file with everything that is stored for the organisation, without passwords, keys and other secrets. It can take a while.",
    export: "Export everything",
    remove: "Delete organisation",
    removeTitle: "Delete {name}?",
    removeText: "Everybody loses access at once, and stations can't connect any more. Sites, stations, sessions, cards and tickets are deleted. Only the ledger, invoices, payments and statements stay stored until ten whole years have passed, but nobody can open them here. Export everything first. Nobody can undo this.",
    name: "Name of the organisation",
    nameHint: "Type {name} to be sure.",
    otherName: "That isn't the name.",
    paymentsOpen: "A guest's payment isn't settled yet. Wait until the guest has stopped charging and has paid.",
    partnersConnected: "End the partnerships with your roaming partners first.",
  },
  yourData: {
    title: "Your data",
    intro: "The copy is a file with everything that is stored about you and your work. If you delete your account, what you did stays with your organisations, but without your name.",
    copy: "Get a copy",
    remove: "Delete account",
    removeTitle: "Delete your account?",
    removeText: "You are signed out everywhere and leave all organisations. Nobody can undo this.",
    lastOwner: "You are the only owner of an organisation. Make somebody else an owner there first.",
  },
  passkeys: {
    title: "Passkeys",
    intro: "Sign in with your fingerprint, your face or the PIN of your device. A passkey can't be guessed or given away to a fake website.",
    signIn: "Sign in with a passkey",
    none: "You have no passkeys yet.",
    new: "New passkey",
    name: "Name",
    nameHint: "So you recognise it, such as Work laptop.",
    add: "Add passkey",
    added: "Your passkey is ready. Use it the next time you sign in.",
    since: "Added on {day}",
    used: "last used on {day}",
    unused: "never used",
    remove: "Delete",
    removeTitle: "Delete the passkey {name}?",
    removeText: "You can't sign in with it any more. Remove it from your device too, or it is still offered there.",
    unsupported: "This browser is too old for passkeys.",
    who: "Is it you?",
    whoText: "Enter your password before you go on. If you have none, sign out and in again.",
    confirm: "Confirm",
    confirmWithPasskey: "Use a passkey",
    confirmed: "Thank you. Now try it again.",
    wrongPassword: "The password is wrong.",
    unknown: "This passkey isn't known here. It may have been deleted.",
    stopped: "That didn't happen: it was stopped, took too long, or there is no passkey for Chargeweave on this device.",
    known: "This device already has a passkey for your account.",
    unusable: "This passkey can't be used. Please try again.",
    tooMany: "You can have at most 20 passkeys. Delete one first.",
  },
  roles: {
    owner: { name: "Owner", text: "Manages members and settings" },
    operator: { name: "Operator", text: "Runs the charging network" },
    technician: { name: "Technician", text: "Works on tickets and tells stations what to do, but sees no prices, revenue, cards or vehicles" },
    viewer: { name: "Viewer", text: "Can look, not change" },
  },
  permissions: {
    "business.see": { name: "Costs and vehicles", text: "Sees costs, prices, revenue, vehicles and charging at partners. Comes along with managing cards, prices or invoices" },
    "tickets.work": { name: "Tickets and alarms", text: "Takes alarms, works on tickets and uses spare parts" },
    "stations.operate": { name: "Tell stations what to do", text: "Starts and stops charging, restarts and unlocks, and reads the messages of a station" },
    "network.manage": { name: "Sites and stations", text: "Adds and changes sites, stations, circuits, batteries and the settings of stations" },
    "firmware.manage": { name: "Firmware", text: "Brings new firmware to stations" },
    "fleet.manage": { name: "Cards and vehicles", text: "Manages cards, vehicles, timetables and reservations, and starts charging at partners" },
    "prices.manage": { name: "Prices", text: "Sets price lists and whether guests can pay" },
    "upkeep.manage": { name: "Upkeep", text: "Manages checklists, the list of spare parts and planned maintenance" },
    "billing.manage": { name: "Invoices and shares", text: "Changes what is on invoices and the shares of site owners" },
    "partners.manage": { name: "Roaming partners", text: "Connects to other networks and ends that" },
    "organisation.manage": { name: "Settings", text: "Changes the name, unknown cards and when something is an alarm" },
    "integrations.manage": { name: "Programs", text: "Manages API keys and webhooks" },
    "members.manage": { name: "Members and roles", text: "Invites and removes members and gives them roles, up to what they may do themselves" },
    "audit.see": { name: "History", text: "Sees who did what" },
  },
  apiKeys: {
    title: "API keys",
    intro: "Programs use Chargeweave with a key, for example to fetch sessions for your accounting.",
    open: "Manage API keys",
    none: "There are no keys yet.",
    new: "New key",
    name: "Name",
    nameHint: "What it is for. The history shows it.",
    valid: "Valid for",
    days: "{count} days",
    add: "Make key",
    made: "Key for {name}",
    once: "Copy it now. It is shown only this once.",
    until: "Valid until {day}",
    expired: "Expired",
    used: "last used",
    unused: "never used",
    by: "Made by {name} on {day}",
    remove: "Delete",
    removeTitle: "Delete the key {name}?",
    removeText: "Programs that use it are refused at once.",
    use: "How to use a key",
    useText: "A key may do what its role allows. It never manages members, roles or other keys. Send it with every request.",
    header: "Header",
    organisation: "ID of this organisation",
  },
  sso: {
    title: "Single sign-on",
    intro: "Members sign in with the accounts that your organisation already has, such as at Microsoft Entra ID, Okta, Google Workspace or Keycloak.",
    open: "Set up single sign-on",
    signIn: "Sign in with your organisation",
    signInIntro: "You sign in where your organisation keeps its accounts, and then come back here.",
    requiredIntro: "This organisation wants its members to sign in with its own accounts.",
    email: "Work email address",
    go: "Go on",
    otherWay: "Sign in another way",
    needed: "With single sign-on",
    toApp: "Back to the app",
    toAppText: "Chargeweave Field opens by itself. If it doesn't, use the button.",
    toAppButton: "Open Chargeweave Field",
    reasons: {
      sso_unknown: "There is no single sign-on for this address. Sign in another way, or ask an owner of your organisation.",
      sso_unreachable: "Your organisation's sign-in can't be reached or isn't set up right. Try again later, or tell an owner of your organisation.",
      sso_failed: "Signing in didn't work or took too long. Try again.",
      sso_wrong_address: "You are signed in there with an address that doesn't belong to your organisation here. Ask an owner of your organisation.",
      sso_not_member: "You aren't a member of this organisation yet. Ask an owner to invite you.",
      sso_other_person: "Somebody else has signed in with this address before. Ask an owner to remove the old member first.",
      refused: "You weren't signed in there. Try again, or ask whoever looks after the accounts of your organisation.",
    },
    domains: "Your domains",
    domainsText: "What comes after the @ in your people's addresses. Only addresses in domains that you have shown to be yours can sign in.",
    noDomains: "There are no domains yet.",
    domain: "Domain",
    domainHint: "Such as example.com",
    addDomain: "Add domain",
    proven: "Yours",
    notProven: "Not shown yet",
    record: "Add this TXT record where the DNS of {domain} is managed. You can leave it there.",
    recordName: "Name of the record",
    recordText: "Text",
    recordHint: "It can take up to an hour until everybody sees a new record.",
    check: "Check now",
    deleteDomain: "Delete",
    deleteDomainTitle: "Delete {domain}?",
    deleteDomainText: "People with such an address can't sign in for the first time any more. Whoever has done it before still can.",
    provider: "Where your accounts are",
    providerText: "Add Chargeweave there as a web application, and enter what it gives you. If you can choose, take OpenID Connect.",
    kind: "Protocol",
    kinds: { oidc: "OpenID Connect", saml: "SAML 2.0" },
    redirect: "Address for the way back",
    redirectHint: "It is asked for there, often as the redirect URI.",
    samlUrl: "Entity ID and address for answers",
    samlUrlHint: "Both are the same. There they are often called audience and assertion consumer service (ACS).",
    metadata: "Metadata",
    metadataHint: "Its address, or the whole text. With the address, a new certificate there is known at once. Members need a name ID that stays the same.",
    issuer: "Issuer",
    issuerHint: "The address that is written before /.well-known/openid-configuration",
    clientId: "Client ID",
    clientSecret: "Client secret",
    keepSecret: "Leave it empty to keep the one that is there.",
    newPeople: "Role of new people",
    newPeopleHint: "Whoever was invited gets the role of the invitation.",
    nobodyNew: "Only with an invitation",
    save: "Save",
    saved: "Saved. Now try it.",
    end: "End single sign-on",
    endTitle: "End single sign-on?",
    endText: "Whoever has signed in with it is signed out. They need a password then, which they can choose with “Forgot your password?”.",
    tryIt: "Try it",
    tryItText: "You go there and come back here. Your address has to be in one of your domains.",
    worked: "It has worked since {day}.",
    needsDomain: "Show first that a domain is yours.",
    tryButton: "Sign in with it",
    required: "Only with single sign-on",
    requiredText: "Members can't get in with a password or a passkey any more. Owners still can, in case it fails. API keys go on working. Whoever is signed in has to sign in again.",
    leftOut: "These members can't get in then, because their address isn't in one of your domains:",
    turnOn: "Require single sign-on",
    turnOff: "Allow other ways again",
    isOn: "Members get in only with single sign-on.",
    isOff: "Members can also use a password or a passkey.",
    scim: {
      title: "Members from your provider",
      text: "With SCIM 2.0, your provider says who the members are and which role they have. Whoever is switched off there is out here at once. From then on, single sign-on lets in only people whom it has sent or whom you invited.",
      on: "Your provider says who the members are.",
      roles: "Roles are given there in the attribute roles: operator, technician, viewer, or the name of one of your own roles. Without one, people get the role of new people from above. Nobody becomes an owner that way, and the last owner always stays.",
      url: "SCIM address",
      token: "Token",
      once: "Copy it now. It is shown only this once.",
      begins: "The token begins with {begins}.",
      used: "Last used",
      unused: "Not used yet",
      turnOn: "Turn on",
      renew: "New token",
      renewTitle: "Make a new token?",
      renewText: "The one before stops working at once. Enter the new one at your provider.",
      turnOff: "Turn off",
      turnOffTitle: "Turn it off?",
      turnOffText: "All members stay, but your provider can't take them out any more. The token stops working at once.",
    },
  },
  webhooks: {
    title: "Webhooks",
    one: "Webhook",
    intro: "Chargeweave tells your own programs at once when something happens, so they don't have to keep asking.",
    open: "Manage webhooks",
    none: "There are no webhooks yet.",
    new: "New webhook",
    url: "Address",
    urlHint: "Begins with https:// and can be reached from the internet.",
    events: "Tell it when",
    noEvents: "Choose at least one.",
    eventNames: {
      "session.started": "a charging session starts",
      "session.ended": "a charging session ends",
      "session.billed": "the cost of a session is known",
      "alarm.raised": "an alarm is raised",
      "alarm.closed": "an alarm is over",
      "ticket.added": "a ticket is added",
      "ticket.changed": "a ticket changes",
      "invoice.issued": "an invoice is issued",
    },
    add: "Add webhook",
    secret: "Secret for {url}",
    once: "Copy it now. It is shown only this once. Your program checks with it that a message is from Chargeweave.",
    states: { on: "On", failing: "Not answering", paused: "Paused", givenUp: "Given up" },
    use: "What your program gets",
    useText: "A POST request that says what happened and to what. Fetch the details from the API with an API key, for example at /charging-sessions/{id}.",
    example: "Example of a message",
    check: "Every message is signed. Libraries for many languages check it for you:",
    twice: "Any answer from 200 to 299 within 30 seconds counts as taken. If there is none, the message is sent again for three days. It can arrive twice, and then has the same webhook-id.",
    by: "Added by {name} on {day}",
    why: {
      person: "It is paused. What happens meanwhile isn't told later.",
      gone: "The address said that it is gone (410), so nothing is sent there any more.",
      failing: "The address took nothing for three days, so nothing is sent there any more.",
    },
    failing: "The address doesn't take messages. They are sent again later.",
    since: "It has been like this since",
    test: "Send a test",
    testName: "Test",
    pause: "Pause",
    goOn: "Go on",
    change: "Change",
    save: "Save",
    saved: "Saved.",
    remove: "Delete",
    removeTitle: "Delete this webhook?",
    removeText: "Your program isn't told anything any more, and the list of messages is gone.",
    deliveries: "Messages",
    deliveriesText: "From the last 30 days, newest first.",
    all: "All",
    noDeliveries: "Nothing was sent yet.",
    deliveryStates: { waiting: "Waiting", delivered: "Delivered", failed: "Failed" },
    answered: "answered with {status}",
    problems: {
      not_public: "the address can't be reached from the internet",
      timeout: "no answer in time",
      tls: "the certificate isn't valid",
      unreachable: "can't be reached",
      no_secret: "this server can't read the secret any more; add the webhook anew",
    },
    underWay: "under way",
    oneTry: "1 try",
    tries: "{count} tries",
    next: "Next try",
    again: "Send again",
  },
  ownRoles: {
    title: "Roles",
    intro: "What each role allows. Everybody sees the sites, stations, sessions, alarms and tickets.",
    usual: "Usual roles",
    own: "Your own roles",
    none: "Make a role of your own if the usual ones allow too much or too little.",
    add: "New role",
    addText: "Members with this role see the network and may do what you choose here.",
    change: "Change role",
    changeText: "A change counts at once for everybody who has this role.",
    name: "Name of the role",
    may: "What it allows",
    nothing: "Sees the network, nothing more",
    save: "Save",
    members: "{count} members",
    member: "1 member",
    nobody: "Nobody has it",
    remove: "Delete role",
    removeTitle: "Delete the role {name}?",
    removeText: "Nobody may have it any more, nor an open invitation.",
    cancel: "Cancel",
  },
  organisations: {
    title: "Your organisations",
    intro: "Each organisation has its own chargers, members and data.",
    none: "You aren't in an organisation yet. Create one, or ask for an invitation.",
    create: "New organisation",
    name: "Name of the organisation",
    submit: "Create organisation",
    all: "All organisations",
    switch: "switch organisation",
  },
  sites: {
    add: "Add a site",
    addIntro: "A site is a place with charging stations: a car park, a depot, a street.",
    name: "Name of the site",
    address: "Address",
    submit: "Add the site",
    edit: "Edit site",
    save: "Save the changes",
    saved: "The changes are saved.",
    remove: "Delete the site",
    removeTitle: "Delete {name}?",
    removeText: "Only a site without stations can be deleted.",
  },
  circuits: {
    title: "Circuits",
    of: "Circuits of {name}",
    intro: "A circuit's fuse trips when one of its phases carries too much. Enter here what each may carry and what hangs on it. Chargeweave shares it among the cars.",
    empty: "No circuits yet. Start with the site's connection to the grid.",
    limit: "{amps} A per phase",
    add: "Add a circuit",
    name: "Name of the circuit",
    amps: "Limit in amps",
    ampsHint: "What each phase may carry, as it says on the fuse.",
    parent: "Fed by",
    grid: "The grid",
    change: "Change",
    remove: "Delete the circuit",
    removeText: "Only a circuit that nothing hangs on can be deleted.",
    loose: "Not on a circuit",
    looseText: "Open a station to say which circuit it hangs on.",
    wired: "{amps} A, {phases}",
    connection: "Connection to the grid",
    circuit: "Circuit",
    none: "None",
    stationAmps: "Amps per charging point",
    stationAmpsHint: "The most that one charging point takes from each phase.",
    phases: "Phases",
    phasesHint: "The circuit's phases that the station's L1, L2 and L3 are on, or the only one it has.",
    building: "Building: up to {amps} A",
    notMeasured: "Not measured",
    buildingAmps: "Building at most, in amps",
    buildingAmpsHint: "What everything else on this circuit takes from each phase, without charging stations and circuits further down. Empty if there is nothing.",
    saveBuilding: "Save the building",
    meterText: "Until a meter reports what the building takes, it counts with its maximum. With a meter, cars get what the building leaves.",
    meterAddress: "Where the meter reports to",
    meterAddressHint: "On your API server, every 10 to 60 seconds.",
    newKey: "New key for the meter",
    newKeyTitle: "Give the meter a new key?",
    newKeyText: "The old one stops working at once. The building counts with its maximum until you enter the new one in the meter.",
    newKeyDone: "The meter's key, shown only now:",
    used: "Used",
    given: "Could be used",
    free: "Free up to the limit",
    couldUse: "could be up to {amps}",
    takes: "{amps} of {limit}",
    may: "Up to {limit}",
    noCar: "No car",
    states: {
      asked: "No limit yet",
      waits: "Waits for its turn",
      saves: "Waits for cheaper electricity",
      gives: "Gives power back",
      offline: "Not connected",
      refuses: "Refuses limits",
      ignores: "Takes more than its limit",
    },
  },
  stations: {
    title: "Stations",
    pages: "More sites",
    previous: "Previous sites",
    next: "Next sites",
    range: "Sites {first} to {last} of {count}",
    none: "No sites yet",
    noneText: "Start with a site, then add the charging stations there.",
    noneViewer: "Nobody has added a site yet.",
    noStations: "No stations here yet.",
    free: "Free",
    charging: "Charging",
    outOfOrder: "Out of order",
    offlineCount: "Not connected",
    online: "Connected",
    offline: "Not connected",
    never: "Never connected",
    lastSeen: "Last seen",
    add: "Add a station",
    addTo: "Add a station to {name}",
    name: "Name of the station",
    identity: "Identity",
    identityHint: "What the charger calls itself, often its serial number. Letters, digits, dots, hyphens and underscores.",
    submit: "Add the station",
    added: "{name} is ready to connect",
    addedText: "Enter these in the charger's settings. The password is shown only now.",
    connect: "Connect the charger",
    connectText: "Enter this address and identity in the charger's settings, with the password you were shown when you added it.",
    address: "Address",
    password: "Password",
    addressHint: "Most chargers add their identity to it themselves. If yours doesn't, write it at the end, after a slash.",
    copy: "Copy",
    copied: "Copied",
    open: "Go to the station",
    point: "Charging point {number}",
    cable: "Cable {number}",
    noPoints: "The station hasn't said yet which charging points it has.",
    battery: "Battery at {percent}",
    since: "Since",
    details: "About this station",
    vendor: "Make",
    model: "Model",
    serial: "Serial number",
    firmware: "Firmware",
    protocol: "OCPP version",
    cardList: "Card list",
    cardListKept: "Kept on the station, also works offline",
    cardListMissing: "Not on the station",
    site: "Site",
    manage: "Manage",
    rename: "Save the name",
    renamed: "The new name is saved.",
    newPassword: "New password",
    newPasswordTitle: "Give {name} a new password?",
    newPasswordText: "The old one stops working at once. The station stays disconnected until you enter the new one there.",
    newPasswordDone: "The new password, shown only now:",
    remove: "Remove",
    removeTitle: "Remove {name}?",
    removeText: "Its charging sessions are deleted too, and it can't connect any more.",
    error: "The station reports: {error}",
  },
  map: {
    views: "How to show the stations",
    list: "List",
    map: "Map",
    title: "Stations on the map",
    sites: "Sites",
    group: "{count} sites",
    here: "Show the stations",
    close: "Close",
    missing: "Not on the map yet",
    place: "Put {name} on the map",
    noBackground: "The map's background can't be loaded right now.",
    failed: "This browser can't show the map.",
    position: "Position on the map",
    positionHint: "Click the map, or enter coordinates such as 54.3233, 10.1394.",
    wrongPosition: "Please enter latitude and longitude, such as 54.3233, 10.1394.",
    zoomIn: "Zoom in",
    zoomOut: "Zoom out",
    credits: "Show or hide the map's sources",
    twoFingers: "Use two fingers to move the map",
    scroll: "Hold Ctrl and scroll to zoom the map",
    scrollMac: "Hold ⌘ and scroll to zoom the map",
  },
  alarms: {
    title: "Alarms",
    waiting: "{count} nobody has taken",
    views: "Which alarms to show",
    open: "Open",
    over: "Over",
    none: "No alarms",
    noneText: "All stations are fine. When something is wrong, it shows up here by itself.",
    noneOver: "There are no more alarms here.",
    older: "Older alarms",
    wholeSite: "The whole site",
    closed: "Over since",
    take: "I'll take care of it",
    takenBy: "{name} takes care of it",
    notTaken: "Nobody has taken it",
    emails: "Emails",
    emailsOn: "You get an email about alarms that nobody has taken for a while.",
    emailsOff: "You get no emails about alarms.",
    emailsNever: "Emails about alarms are turned off for the whole organisation.",
    turnOn: "Send me emails",
    turnOff: "Turn my emails off",
    change: "Change when something becomes an alarm",
    rulesText: "0 minutes means at once, and an empty field never.",
    save: "Save the rules",
    kinds: {
      offline: "Not connected",
      fault: "Faulty",
      unused: "Unused for days",
      at_risk: "Won't have enough",
    },
    rules: {
      offline_minutes: "Not connected for this many minutes",
      fault_minutes: "Faulty for this many minutes",
      unused_days: "Connected, but unused for this many days",
      at_risk_minutes: "This many minutes before a vehicle leaves without enough",
      email_minutes: "Send emails if nobody takes an alarm for this many minutes",
    },
  },
  tickets: {
    title: "Tickets",
    intro: "Work at your stations: who does what, and what has happened so far.",
    one: "Ticket #{number}",
    views: "Which tickets to show",
    open: "Open",
    mine: "Mine",
    done: "Done",
    none: "Nothing to do",
    noneText: "Make a ticket for a repair, maintenance or an installation, or from an alarm.",
    noneMine: "You have no open tickets.",
    noneDone: "There are no more tickets here.",
    next: "More tickets",
    first: "Back to the first",
    add: "New ticket",
    addFor: "New ticket for {name}",
    name: "What is to be done?",
    description: "Details",
    where: "Where",
    wholeSite: "{site}, the whole site",
    kind: "Kind of work",
    priority: "Priority",
    state: "State",
    due: "Due on",
    dueOn: "Due on {day}",
    late: "Late since {day}",
    assignee: "Who does it",
    nobody: "Nobody yet",
    submit: "Make the ticket",
    update: "What's new?",
    updateSubmit: "Add to the ticket",
    note: "Note",
    edit: "Change the title, details or kind",
    save: "Save",
    saved: "Saved.",
    alarm: "Made for an alarm",
    story: "What has happened",
    made: "{name} made the ticket",
    changed: "{what}: {before} → {after}",
    given: "Given to {name}",
    taken: "Taken from {name}",
    renamed: "New title: {title}",
    described: "Changed the details",
    dueGone: "No longer due on a certain day",
    listed: "Added the checklist {name}",
    unlisted: "Took off the checklist {name}",
    kinds: { repair: "Repair", maintenance: "Maintenance", installation: "Installation" },
    priorities: { urgent: "Urgent", high: "High", normal: "Normal", low: "Low" },
    states: { open: "Open", in_progress: "In progress", waiting: "Waiting", done: "Done" },
  },
  checklists: {
    title: "Checklists",
    intro: "What has to be checked, measured or written down. A ticket gets its own copy, which nobody can finish with a required answer missing.",
    none: "There are no checklists yet.",
    add: "New checklist",
    change: "Change",
    changeText: "Tickets that have this checklist already keep it as it was.",
    name: "Name of the checklist",
    steps: "Steps",
    step: "What is to be checked",
    ofStep: "{label}, step {number}",
    example: "Housing and cable undamaged",
    answer: "Kind of answer",
    unit: "Unit",
    required: "Required",
    optional: "optional",
    up: "Move step {number} up",
    down: "Move step {number} down",
    remove: "Remove",
    removeStep: "Remove step {number}",
    addStep: "Add a step",
    incomplete: "The checklist needs a name, and each step needs a text.",
    save: "Save the checklist",
    delete: "Delete the checklist",
    deleteTitle: "Delete {name}?",
    deleteText: "Tickets that have it already keep it.",
    progress: "{answered} of {all} answered",
    found: "Not fine: {count}",
    fine: "Fine",
    wrong: "Not fine",
    unanswered: "No answer",
    saveOf: "Save: {step}",
    drop: "Take this checklist off",
    give: "Add a checklist",
    giveSubmit: "Add",
    ofTicket: "Checklist",
    noneFor: "No checklist",
    answers: { check: "Fine or not", number: "Number", text: "Text", photo: "Photo" },
  },
  parts: {
    title: "Spare parts",
    intro: "Which parts there are, how many are where, and what became of them.",
    none: "There are no spare parts yet.",
    add: "New spare part",
    addText: "Then say how many have arrived, and where.",
    name: "Name of the part",
    number: "Manufacturer's number",
    few: "Running out with",
    fewHint: "This many or fewer in all places together. Leave it empty if it doesn't matter.",
    save: "Save the part",
    change: "Change the part",
    delete: "Delete the part",
    deleteTitle: "Delete {name}?",
    deleteText: "Tickets that used it still show it.",
    left: "{count} left",
    nowhere: "None anywhere",
    runningOut: "Running out",
    countAgain: "More were used than there should have been. Count again.",
    places: "Places",
    placesText: "Where parts are kept, such as a store or a van.",
    noPlaces: "Add a place first, such as a store or a van.",
    place: "Place",
    placeName: "Name of the place",
    addPlace: "Add the place",
    renamePlace: "Save",
    deletePlace: "Delete",
    saveOf: "Save: {name}",
    deleteOf: "Delete: {name}",
    move: "What has happened?",
    what: "What",
    kinds: { arrived: "Arrived", moved: "Moved", removed: "Removed", counted: "Counted" },
    to: "To",
    count: "How many",
    countNow: "How many there are now",
    note: "Note (optional)",
    moveSubmit: "Save",
    story: "What has happened so far",
    nothing: "Nothing yet.",
    told: {
      arrived: "{count} arrived at {place}",
      moved: "{count} moved from {place} to {to}",
      removed: "{count} removed from {place}",
      counted: "Counted at {place}: {change}",
      used: "{count} from {place} used",
      returned: "{count} back to {place}",
    },
    before: "Earlier",
    first: "Back to the newest",
    use: "Part",
    from: "Taken from",
    useSubmit: "Add the part",
    used: "{count} from {place}",
    giveBack: "Put back",
    giveBackOf: "Put back: {name}",
  },
  photos: {
    title: "Photos",
    of: "Photos: {name}",
    open: "Open photo {number}: {name}",
    add: "Add photos",
    addTo: "Add photos: {name}",
    sending: "Sending, {count} left…",
    before: "Photo before",
    after: "Next photo",
    delete: "Delete",
    close: "Close",
    problems: {
      no_photo: "This file isn't a photo that can be opened. JPEG, PNG and WebP work.",
      photo_too_large: "This photo is too large. It can have 8 MB and 64 megapixels at most.",
      photos_full: "A ticket can have 40 photos at most.",
      ticket_done: "This ticket is done. Open it again to add photos.",
      unreachable: "The photo couldn't be sent. Check your connection and try again.",
    },
  },
  statuses: {
    available: "Free",
    preparing: "Getting ready",
    occupied: "Occupied",
    charging: "Charging",
    suspended_by_car: "Paused by the car",
    suspended_by_station: "Paused by the station",
    finishing: "Finishing",
    reserved: "Reserved",
    unavailable: "Out of service",
    faulted: "Faulty",
  },
  commands: {
    start: "Start charging",
    stop: "Stop charging",
    unlock: "Unlock the cable",
    unlockOf: "Unlock cable {number}",
    restart: "Restart",
    restartTitle: "Restart {name}?",
    restartText: "It restarts as soon as no car is charging.",
    restartAtOnce: "Restart at once, even if cars are charging",
    close: "Take out of service",
    reopen: "Put back into service",
    waiting: "Waiting for the station to answer…",
    accepted: "The station agreed.",
    scheduled: "The station will do it once the car has finished.",
    rejected: "The station refused.",
    not_supported: "The station can't do this.",
    unanswered: "The station didn't answer.",
  },
  sitePlan: {
    title: "Site plan",
    of: "Plan of {name}",
    intro: "The stations where they really are, and what goes on there right now.",
    none: "Nobody has arranged the stations of this site yet.",
    noStations: "This site has no stations yet.",
    arrange: "Arrange the stations",
    how: "Drag each station to where it is. Or choose one and then a square. With the keyboard, the arrow keys move it and Delete takes it off the plan.",
    board: "Plan, {columns} by {rows} squares",
    tray: "Not on the plan",
    trayEmpty: "All stations are on the plan.",
    rest: "Place them all in rows",
    takeOff: "Take {name} off the plan",
    chosen: "{name} is chosen. Now choose a square.",
    isAt: "{name}: column {column}, row {row}",
    isOff: "{name} is off the plan.",
    taken: "There is another station already.",
    save: "Save the plan",
  },
  costs: {
    title: "Cost",
    soFar: "So far",
    by: "By the price list",
    older: "Earlier results: {count}",
    olderText: "The station reported something later, so the cost was worked out again. The newest result counts.",
  },
  revenue: {
    title: "Revenue",
    intro: "What the sites earned, as it was booked in the ledger.",
    ledger: "All bookings",
    year: "Year",
    none: "Nothing was booked in {year}. What charging costs is in the",
    net: "Without tax",
    tax: "Tax",
    owed: "Owed by drivers, all years",
    provider: "With the payment provider",
    fees: "Payment fees, all years",
    owners: "Owed to site owners, all years",
    byMonth: "Without tax, by month",
    bySite: "By site and month, without tax",
    site: "Site",
    months: "Months are those in which something was booked, by the clock in Germany. A correction belongs to the month in which it was made, so a month that is over never changes.",
    ledgerText: "Every charging session with a price is booked once, when it is over. If a station reports something later that changes the price, the first booking is taken back and the new one is added. What guests pay by card is booked too, below zero because they owe that much less. Nothing is ever changed or deleted.",
    search: "Site or station",
    month: "Booked in",
    anyMonth: "All months",
    show: "Show",
    export: "Download {month} as CSV",
    journal: "For accounting, with debit and credit",
    what: "For",
    booked: "Booked",
    amount: "Amount",
    charged: "Charged",
    paid: "Paid by card: charged",
    refunded: "Given back: charged",
    settled: "Share of the site's owner:",
    fee: "of which {fee} fee",
    takesBack: "Taken back: charged",
    takenBack: "Taken back later",
    split: "{net} and {tax} tax",
    nothing: "There are no such bookings.",
    end: "There are no older bookings.",
    older: "Older bookings",
  },
  publicMap: {
    title: "Find a charging point",
    text: "Stations where you can pay by card. You need no account.",
    plug: "Plug",
    anyPlug: "Any plug",
    plugs: { type_2: "Type 2", ccs: "CCS", chademo: "CHAdeMO" },
    power: "Power",
    anyPower: "Any power",
    atLeast: "{power} or more",
    upTo: "up to {power}",
    near: "Near me",
    unknown: "Your position couldn't be found. You can move the map yourself.",
    inView: "In this section of the map",
    free: "{free} of {points} free",
    open: "Prices and charging points",
    nothing: "Nothing here fits. Move the map or change what you are looking for.",
    more: "There are more here than the map can show. Zoom in to see them.",
    failed: "The sites can't be loaded right now.",
    back: "Map",
    directions: "Directions on OpenStreetMap",
    reserve: "{amount} are reserved on your card. You pay only what it costs.",
    points: "Charging points",
    outlet: "Plug and power",
    outletHint: "Drivers see it on the public map if guests can pay at the site.",
    notStated: "Not stated",
    kilowatts: "Power of each charging point, in kW",
    saveOutlet: "Save plug and power",
  },
  guests: {
    settings: "Guests who pay by card",
    settingsText: "Drivers without an account scan the code at the charging point, pay with a bank card and charge by the price list that counts there.",
    reserve: "Amount to reserve",
    reserveHint: "In whole euros, or whatever the prices are in, from 20 to 5000. Only what the session costs is taken. The site then appears on the public map. Empty: guests can't charge here.",
    codes: "QR codes for guests",
    codesText: "One for each charging point. It leads to the prices and lets guests pay there. The addresses stay the same.",
    codesOff: "Guests can't pay at {site} yet. The page shows only the prices until you set an amount to reserve for the site.",
    print: "Print",
    scan: "Scan to charge",
    codeOf: "QR code of charging point {number}",
    states: { free: "Free", in_use: "In use", out_of_order: "Out of order", offline: "Not connected" },
    wait: {
      in_use: "Someone is charging here right now. This page notices when the charging point is free.",
      out_of_order: "This charging point doesn't work right now. Please use another one.",
      offline: "The station has no connection right now, so it can't be started from here. Please use another one.",
    },
    prices: "Prices",
    how: "How it works",
    stepReserve: "You let {amount} be reserved on your card.",
    stepPlug: "You plug in, and the car charges.",
    stepPay: "In the end you pay only what it costs. The rest is released.",
    pay: "Reserve {amount} and charge",
    refused: "At this charging point only cards that its operator knows can be used.",
    runBy: "Run by {name}",
    refusals: {
      guests_refused: "Guests can't pay here right now.",
      point_not_free: "The charging point isn't free any more.",
      payments_unreachable: "Paying doesn't work right now. Nothing was reserved. Please try again soon.",
    },
    title: "Your charging session",
    steps: {
      paying: "Not paid yet",
      expired: "Expired",
      starting: "Paid",
      charging: "Charging",
      stopping: "Stopping",
      settling: "Almost done",
      paid: "Paid",
      not_charged: "Nothing to pay",
      failed: "Nothing to do",
    },
    headlines: {
      paying: "Waiting for your payment",
      expired: "The payment wasn't finished in time",
      starting: "Plug in now",
      charging: "Your car is charging",
      stopping: "Charging is about to stop",
      settling: "One moment",
      paid: "Thank you and have a good trip",
      not_charged: "Nothing was charged",
      failed: "Nothing was charged",
    },
    texts: {
      paying: "As soon as your bank agrees, you can plug in.",
      expired: "Nothing was reserved.",
      starting: "Charging begins by itself. If no car comes, the {amount} are released.",
      charging: "",
      stopping: "The station has been told. After that you can unplug.",
      settling: "What it costs is being worked out.",
      paid: "{amount} of what was reserved have been released. Your bank may take a few days to show it.",
      not_charged: "The {amount} have been released. Your bank may take a few days to show it.",
      failed: "You don't have to do anything.",
    },
    live: "Right now",
    used: "How much of the reserved amount is used up",
    ofReserved: "of {amount} reserved. Charging stops before that is used up.",
    battery: "Battery",
    since: "Since",
    receipt: "Receipt",
    paidByCard: "Paid by card",
    refunded: "{amount} have been given back, because the station corrected its report.",
    again: "Charge again",
    keep: "Keep this page open or save its address: with it you can stop charging and see your receipt later.",
    keepReceipt: "Save the address of this page if you want to see it again later.",
    forCompany: "I need an invoice for a company",
    billTo: "Name and address for the invoice",
    billToHint: "It is printed on the invoice as you write it. It can't be changed later.",
    sendInvoice: "Send by email",
    emailHint: "Used only for this message. We don't store the address.",
    sent: "Sent. Please look in your inbox.",
    waits: "The station waits for your car until",
    stop: "Stop charging",
    stopTitle: "Stop charging?",
    stopText: "You pay what it costs so far. To go on, you would have to pay again.",
    cancel: "Don't charge after all",
    cancelTitle: "Don't charge after all?",
    cancelText: "The amount is released, and you pay nothing.",
    goOn: "Go on",
    backToApp: "Back to the app",
  },
  invoices: {
    title: "Invoice",
    settings: "Invoices",
    settingsText: "Guests who pay by card get an invoice with these details. Changes count for new invoices only.",
    name: "Company",
    address: "Address",
    taxNumber: "VAT or tax number",
    prefix: "Numbers begin with",
    prefixHint: "For example NL-, then the numbers are NL-00001, NL-00002 and so on. Must not end with a digit.",
    invoice: "Invoice {number}",
    cancellation: "Cancellation {number}",
  },
  settlements: {
    title: "Statements for site owners",
    text: "What the owners of your sites get. The statement for a month is written by itself when the month is over. What is reported late is in the next one.",
    none: "There are no statements yet. Enter on the page of a site what its owner gets.",
    end: "There are no older statements.",
    older: "Older statements",
    file: "Statement as PDF",
    siteTitle: "Owner of the site",
    siteText: "If the site belongs to someone else, such as a hotel, you can share what it earns. A statement is written for every month and what you owe is booked. You transfer the money yourself.",
    name: "Name",
    address: "Address",
    percent: "Share of the revenue in percent",
    percentHint: "Without tax. 0 for none.",
    perKwh: "Amount per kWh",
    perKwhHint: "In euros or whatever the prices are in, such as 0.02. 0 for none.",
    save: "Save the agreement",
    remove: "Remove",
    removeTitle: "The owner gets nothing any more?",
    removeText: "This month is not settled any more either. Statements that are there stay.",
    keep: "Keep it",
    soFar: "So far this month",
    nothingYet: "Nothing so far this month.",
    of: "of {revenue} without tax and {kwh}",
  },
  payments: {
    title: "Card payments",
    text: "What guests let be reserved at the charging points, and what became of it.",
    states: { open: "Not paid yet", expired: "Expired", reserved: "Reserved", released: "Released", captured: "Paid", failed: "Failed" },
    reserved: "of {amount} reserved",
    refunded: "{amount} given back",
    none: "No guest has paid by card yet.",
    end: "There are no older payments.",
    older: "Older payments",
    check: "Comparison with Stripe",
    agreeing: "They agree",
    differing: "Different: {count}",
    agree: "Stripe's own list and the ledger say the same.",
    differ: "Stripe's own list and the ledger don't say the same. Look these payments up at Stripe. Nothing is changed here by itself.",
    until: "Compared: {count}, everything booked until",
    provider: "At Stripe",
    ledger: "Ledger",
    last: "Last at Stripe: {what}",
    kinds: { charge: "payment", refund: "refund", refund_failure: "refund that failed", adjustment: "correction, such as a disputed payment", none: "nothing" },
    more: "These are the newest {shown} of {all}.",
  },
  priceLists: {
    title: "Price lists",
    intro: "What drivers pay. Prices contain the tax. The usual list counts everywhere, unless a site or a station has another one.",
    none: "There are no price lists yet, so nothing says what charging costs.",
    add: "Add a price list",
    name: "Name",
    prices: "Prices",
    order: "If several prices of a kind fit, the first one counts. So put the ones for certain times at the top.",
    kind: "What it is for",
    price: "Price",
    part: "price {number}",
    up: "Move price {number} up",
    down: "Move price {number} down",
    remove: "Remove",
    removePart: "Remove price {number}",
    addPart: "Add a price",
    sometimes: "Only at certain times",
    fromTime: "From",
    untilTime: "Until",
    quarters: "By the clock in Germany, in quarters of an hour",
    days: "Days",
    fromDay: "First month",
    untilDay: "Last month",
    day: "Day",
    anyMonth: "All year",
    currency: "Currency",
    tax: "Tax in the prices, in %",
    idleFree: "Free minutes without charging",
    from: "They count from",
    fromHint: "Leave it empty for right now. The prices until then stay as they are.",
    wrong: "Something isn't right yet. Look at the marked fields.",
    wrongPart: "It needs a price with at most four decimals. Times go together in pairs, at full quarters of an hour, and at least one day has to be chosen.",
    save: "Save the prices",
    saved: "Saved.",
    example: "What a stop would cost",
    at: "Plugged in at",
    kwh: "Energy in kWh",
    chargingMinutes: "Minutes of charging",
    idleMinutes: "Minutes after that",
    exampleLater: "It appears here as soon as the prices are complete.",
    total: "Together",
    ofThat: "{tax} of that is tax",
    free: "Charging is free.",
    taxIn: "With {percent} % tax.",
    freeIdle: "{minutes} minutes without charging are free.",
    usual: "Usual",
    chosenAt: "Chosen at {places}",
    nowTitle: "Right now",
    since: "Since",
    change: "Set new prices",
    comes: "From",
    withdraw: "Take back",
    past: "Before",
    pastText: "Nobody can change these any more, so every bill can be explained later.",
    whereTitle: "Where it counts",
    whereText: "Only where it is chosen. A station's own list comes before its site's.",
    usualText: "Everywhere where no other list is chosen.",
    where: "Site or station",
    sites: "Sites",
    stations: "Stations",
    choose: "Use it there",
    unchoose: "Don't use it at {name} any more",
    makeUsual: "Make it the usual one",
    rename: "Rename",
    deleteList: "Delete the price list",
    deleteTitle: "Delete {name}?",
    deleteText: "Where it was chosen, the usual list counts from then on.",
    kinds: { start: "Start", energy: "Energy", charging: "Charging time", idle: "Standing without charging" },
    per: { start: "", energy: " / kWh", charging: " / h", idle: " / h" },
    units: { start: "", energy: "kWh", charging: "h", idle: "h" },
  },
  reservations: {
    reserve: "Reserve",
    title: "Reserve charging point {number}",
    text: "Until then the station turns everyone else away. The reservation ends when this card charges.",
    card: "Card",
    cardHint: "These are the 100 newest cards that may charge.",
    until: "Until",
    untilHint: "Today, or tomorrow if that time is over.",
    noCards: "There is no card yet that may charge.",
    keptFor: "Kept for {name}",
    someone: "a card that was deleted",
    keptUntil: "until",
    unsure: "The station never answered, so it may not know about this.",
    cancel: "Cancel the reservation",
    cancelled: "Everyone can charge there again.",
    here: "Reserved for it:",
    place: "{station}, charging point {number}",
    refused: {
      Occupied: "Refused: the charging point is in use or reserved already.",
      Faulted: "Refused: the charging point is out of order.",
      Unavailable: "Refused: the charging point is out of service.",
    },
  },
  bulk: {
    title: "Several at once",
    intro: "Choose stations and what to tell them. They are told a few at a time, so you can stop if something goes wrong.",
    search: "Search by site, name, make or firmware",
    state: "State",
    anyState: "Any state",
    all: "All {count} shown",
    nothing: "No station matches.",
    chosen: "{count} chosen",
    restartTitle: "Restart {count} stations?",
    restartText: "Each restarts as soon as no car is charging there. Those that aren't connected are left out.",
    closeTitle: "Take {count} stations out of service?",
    closeText: "Nobody can start charging there until you put them back. Those that aren't connected are left out.",
    reopenTitle: "Put {count} stations back into service?",
    reopenText: "Those that aren't connected are left out.",
    restartAtOnce: "Restart at once",
    before: "Before",
    done: "{done} of {all} done",
    progress: "Progress",
    stop: "Stop here",
    stopped: "Stopped half-way",
    everyone: "All",
    noneSoFar: "No stations here right now.",
    first: "From the start",
    more: "More stations",
    statuses: {
      queued: "Waiting for their turn",
      waiting: "Being told",
      sent: "Being told",
      accepted: "Agreed",
      scheduled: "Once the car has finished",
      rejected: "Refused",
      not_supported: "Can't do this",
      unanswered: "No answer",
      offline: "Not connected",
      cancelled: "Left out",
    },
  },
  plugAndCharge: {
    title: "Plug and Charge",
    intro: "A car only trusts a station whose certificate it can check. Chargeweave makes a root certificate for your organisation, gives it to your stations, has each of them ask for a certificate of its own, and renews it in time.",
    own: "This is for your own stations and cars, for example in a depot. Cars from outside don't know your root. The stations need OCPP 2.0.1 or 2.1.",
    turnOn: "Turn on",
    turnOff: "Turn off",
    turnOffTitle: "Turn off Plug and Charge?",
    turnOffText: "The root is given up for good. The certificates of the stations still count until they end. If you turn it on again, there is a new root, and every car needs it. The contracts of your cars are deleted.",
    stations: "Stations",
    none: "No station has been asked yet. That happens when one with OCPP 2.0.1 or 2.1 is connected.",
    until: "Certificate until {day}",
    states: { ready: "Ready", waiting: "Waiting", refused: "Problem" },
    refused: {
      look: "The station doesn't say which certificates it has",
      root: "The station didn't take the root",
      request: "The station didn't want to ask for a certificate",
      certificate: "The station didn't get its certificate",
    },
    root: "Root for your cars",
    rootText: "Put it into every car that is to charge this way, as a V2G root certificate. The maker of the car says how.",
    ends: "Ends on",
    fingerprint: "Fingerprint (SHA-256)",
    download: "Download the root",
    contracts: "Contracts for your cars",
    contractsText: "So that a car can charge without a card, it needs a contract besides the root. You make it with the cards.",
    toCards: "To the cards",
  },
  firmware: {
    title: "Firmware",
    intro: "Which firmware your stations have, and giving them a new one step by step.",
    none: "No station has been connected yet. Its model and firmware show up here once it has.",
    unknownVersion: "Not known",
    stations: "{count} stations",
    oneStation: "1 station",
    update: "New firmware",
    running: "See how far it is",
    campaigns: "Updates so far",
    campaign: "Firmware {version} for {model}",
    add: "New firmware",
    addText: "A few stations get it first, then more and more. Each one waits until nobody charges there, and never more than half of a site is updated at once.",
    model: "Model",
    version: "New version",
    versionHint: "Exactly as the station says it afterwards. That is how we know that it worked.",
    address: "Address of the file",
    addressHint: "The stations download it from there themselves. Your manufacturer gives you the file or its address.",
    waves: "Waves, in percent",
    wavesHint: "How many percent of the stations have had their turn after each wave. The last one is 100.",
    waitHours: "Hours between two waves",
    mostFailures: "Pause after this many failures",
    mostFailuresHint: "Then nothing more happens until you decide.",
    start: "Start the update",
    progress: "Progress",
    done: "{done} of {all} stations have it",
    wave: "Wave {wave} of {waves}",
    nextWave: "The next wave begins:",
    pausedByPerson: "Paused",
    pausedByFailures: "Paused by itself, because too many stations failed. See what is wrong with them before it goes on.",
    stopped: "Stopped",
    finished: "Finished",
    pause: "Pause",
    goOn: "Go on",
    tryAgain: "Try those that failed again",
    stop: "Stop for good",
    stopTitle: "Stop this update?",
    stopText: "Stations that haven't had their turn keep their old firmware. Those that were told already still finish.",
    has: "Has {version}",
    statuses: {
      waiting: "Waiting for its turn",
      asked: "Being told",
      downloading: "Downloading",
      installing: "Installing",
      done: "Has it",
      failed: "Failed",
      cancelled: "Left out",
    },
    failures: {
      refused: "The station refused.",
      not_supported: "The station can't be updated from here.",
      unanswered: "The station didn't answer.",
      download: "The station couldn't download the file.",
      install: "The station couldn't install it.",
      signature: "The station doesn't trust the file's signature.",
      gone: "Nothing was heard of it for too long.",
      old_version: "The station came back with another version.",
    },
  },
  roaming: {
    share: "Roaming partners",
    shareText: "Partners see the site with its prices and which charging points are free: those of stations that have connected before and whose plug and power are set. Their drivers charge here with the card of their network, and the partner gets the bill at your prices.",
    street: "Street and number",
    postalCode: "Postal code",
    city: "City",
    shareNow: "Show to partners",
    isShared: "Partners see this site.",
    unshare: "Don't show it to partners any more",
    unreachable: "Can't be reached right now. What changes is sent as soon as it can be.",
    title: "Roaming",
    intro: "Connect with other networks over OCPI, so that drivers can charge beyond one network. Partners see the sites that you share, with their prices. Their drivers charge there with the card of their network, and the partner gets the bill.",
    open: "Partners",
    unavailable: "This server isn't set up for roaming. Whoever runs it has to set SECRETS_KEY.",
    partners: "Partners",
    save: "Save",
    who: "Who you are to partners",
    whoText: "National ID registration offices give out party IDs. Yours can't be changed while you have partners, because they know you by it.",
    country: "Country",
    countryHint: "Two letters, such as DE",
    party: "Party ID",
    partyHint: "Three letters or digits, such as NLD",
    name: "Name of the partner",
    inviteTitle: "Invite a partner",
    inviteText: "You get an address and a token to hand over. The partner registers with them.",
    invite: "Invite",
    handOver: "Give these to {name}, over a channel that others can't read.",
    url: "Address for OCPI versions",
    urlHint: "Begins with https://",
    token: "Token",
    tokenOnce: "It is only shown now, and good for one registration.",
    joinTitle: "Take up an invitation",
    joinText: "If a partner has given you an address and a token, the connection is made at once.",
    join: "Connect",
    joined: "You are connected.",
    end: "End",
    endTitle: "End the partnership with {name}?",
    endText: "Neither side can ask the other anything after that. To connect again, one of you has to invite the other.",
    remove: "Remove",
    removeTitle: "Take {name} off the list?",
    removeText: "An invitation that hasn't been taken up isn't good any more after that.",
    cpo: "has stations",
    emsp: "has drivers",
    states: {
      invited: "Invited",
      connecting: "Connecting",
      connected: "Connected",
      ended: "Ended",
    },
  },
  elsewhere: {
    title: "At partners",
    intro: "What your cards do at the stations of roaming partners, and the bills for it.",
    sites: "Partners' stations",
    sitesIntro: "Where the cards that you allow can charge, and what it costs there. Partners send this themselves.",
    search: "City, street, name or partner",
    find: "Search",
    all: "Show all",
    none: "No partner has told you of a station yet. After connecting, this takes a few minutes.",
    notFound: "Nothing like that was found.",
    next: "Next page",
    previous: "Previous page",
    of: "by {partner}",
    free: "{free} of {points} free",
    points: "Charging points",
    noPoints: "The partner hasn't told you of a charging point here.",
    states: { free: "Free", taken: "Taken", out_of_order: "Out of order", unknown: "Unknown" },
    prices: "Prices",
    pricesNumber: "Prices {number}",
    noPrices: "The partner hasn't told you what it costs here.",
    ownWords: "In the partner's words: {text}",
    net: "{price} without tax",
    withoutTax: "without tax",
    withTax: "with tax",
    atLeast: "At least {amount} without tax.",
    atMost: "At most {amount} without tax.",
    firstCounts: "For each kind, the first price that fits counts.",
    from: "from {value}",
    upTo: "up to {value}",
    until: "until {value}",
    reserved: "while it is reserved",
    start: "Start charging for a card",
    startText: "The partner has the station start as if the card had been held to it. The car has to be plugged in, or is plugged in right after.",
    point: "Charging point",
    card: "Card",
    cardHint: "The {count} newest ones.",
    noCards: "None of your cards may charge at partners' stations. You can allow it on the page of the cards.",
    started: "The station starts charging.",
    stop: "Stop charging",
    stopped: "The station stops charging.",
    refused: {
      EVSE_OCCUPIED: "Another car charges there.",
      EVSE_INOPERATIVE: "The charging point is out of order.",
      NOT_SUPPORTED: "The partner or its station can't do this.",
      UNKNOWN_SESSION: "The partner doesn't know this session.",
    },
    unanswered: "We weren't told whether it worked. If it did, it shows in the sessions soon.",
    open: "Not billed yet",
    openText: "How far each session is by the last word from the partner.",
    noneOpen: "There is no session without a bill.",
    ongoing: "Charging now",
    over: "Waiting for the bill",
    unknownPlace: "Place not known",
    unknownCard: "Unknown card",
    soFar: "{amount} so far, without tax",
    bills: "Bills",
    billsText: "Each one is worked out again from the prices and times in it. A bill stays as it came. If something is wrong with it, the partner has to take it back.",
    noBills: "No partner has sent a bill yet.",
    noneWrong: "Nothing is wrong with any bill, as far as it could be checked.",
    onlyWrong: "Only those with a problem",
    allBills: "All bills",
    older: "Older bills",
    newest: "Back to the newest",
    number: "No. {number}",
    problems: {
      card: "It is for a card that you never allowed at partners.",
      time: "It ends before it begins.",
      energy: "The energy isn't the sum of its parts.",
      prices: "The prices aren't those that the partner had told you before.",
      total: "The amount isn't what its own prices come to.",
      takes_back_nothing: "It takes back a bill that never came.",
      twice: "Another bill is for the same session.",
    },
    expected: "It should be {amount} without tax.",
    unchecked: {
      currency: "Not checked: the prices are in another currency.",
      limits: "Not checked: several prices with a least or most amount.",
      no_prices: "Not checked: it has no prices.",
      period: "Not checked: the price changes in the middle of a period.",
      power: "Not checked: the price depends on the power.",
      reservation: "Not checked: it is for a reservation as well.",
      tax: "Not checked: its prices are with tax, and it doesn't say how high that is.",
      time_zone: "Not checked: the price depends on the time, and the place's time zone isn't known.",
      which_prices: "Not checked: it doesn't say which of its prices count.",
    },
    takesBack: "Takes back no. {number}",
    takenBack: "Taken back",
  },
  analytics: {
    title: "Analytics",
    intro: "How much your stations are used. A session counts on the day it began, and revenue on the day it was booked, by the clock in Germany.",
    period: "Period",
    lastDays: "Last {count} days",
    first: "From",
    last: "To",
    step: "In steps of",
    steps: { day: "Days", week: "Weeks", month: "Months" },
    site: "Site",
    allSites: "All sites",
    show: "Show",
    energy: "Energy charged",
    connected: "Cars connected for",
    revenue: "Revenue without tax",
    uptimeBefore: "{percent} before",
    change: "{change} on the {count} days before",
    changeOneDay: "{change} on the day before",
    none: "No session began in this period.",
    busyHours: "Cars at the same time, on average",
    busiest: "Busiest:",
    cars: "{count} cars",
    notReached: "not in this period",
    bySite: "By site",
    topStations: "Stations with the most energy",
    station: "Station",
    export: "Each day and site as CSV",
  },
  forecast: {
    title: "Forecast",
    of: "Forecast for {name}",
    open: "What will this site need in the next days?",
    intro: "The energy that this site will probably need today and in the six days after it. Hours are German time.",
    tooEarly: "A forecast needs {needed} whole weeks since the first charging session here. So far there are {weeks}.",
    total: "In seven days",
    perHour: "In an average hour",
    off: "Off by, in an average hour",
    byDay: "By day",
    byHour: "By hour",
    how: "Where this comes from",
    methods: {
      mean: "Each hour is the mean of the same hour in up to eight past weeks. The latest week counts most.",
      last_week: "Each hour is what it was a week before.",
    },
    tried: "Two ways were tried on the last {weeks} weeks, knowing only what came before each of them. The mean of several weeks was off by {mean} in an average hour, the week before by {last}. The forecast uses the one that was closer.",
    limits: "It knows nothing about holidays, the weather or stations that you are about to add.",
  },
  assistant: {
    title: "Assistant",
    intro: "Ask in your own words how your network is doing. An AI model looks it up with your rights and can't change anything. It can be wrong, so check what matters. Each answer says where it comes from.",
    examples: "For example",
    questions: ["Which site used the most energy in the last 30 days?", "Which stations were out of order most often this month?", "What should somebody take care of first today?"],
    question: "Your question",
    ask: "Ask",
    stop: "Stop",
    looking: "Looking things up …",
    lookedUp: "Looked up",
    sources: {
      search: "Search",
      listSites: "Sites",
      listStations: "Stations",
      getStation: "Station",
      listStationSettings: "Settings of a station",
      listMessages: "Messages of a station",
      listFirmware: "Firmware",
      getUsage: "Analytics",
      getForecast: "Forecast",
      planGrowth: "If more cars came",
      getUptime: "Uptime",
      getSiteUptime: "Uptime of a site",
      listDowntimes: "Downtimes of a station",
      listMaintenance: "Planned maintenance",
      listAlarms: "Alarms",
      listTickets: "Tickets",
      getTicket: "Ticket",
      listChargingSessions: "Charging sessions",
      getChargingSession: "Charging session",
      listPowerReasons: "Why a car got its power",
      getSitePower: "Power at a site",
      getReadiness: "Departures",
      listVehicles: "Vehicles",
      getSessionCosts: "Cost of a session",
      listRevenue: "Revenue",
      listPriceLists: "Price lists",
    },
    otherSource: "Something else",
    conversations: "Your conversations",
    onlyYou: "Only you see them. They are deleted 90 days after the last question.",
    fresh: "New conversation",
    over: "This conversation can't go on, because it has become too long or something about the assistant has changed.",
    off: "The assistant is turned off for this organisation.",
    remove: "Delete this conversation",
    removeTitle: "Delete this conversation?",
    removeText: "Its questions and answers are gone for good.",
    limit: "Your organisation has asked as many questions today as it may.",
    failures: {
      refused: "The AI model doesn't want to answer that.",
      too_long: "This took too long. Try asking for less at once.",
      busy: "The AI model is busy right now. Please try again soon.",
      unreachable: "The AI model can't be reached right now. Please try again soon.",
      not_set_up: "The AI model doesn't accept this server. Whoever runs it has to check its key.",
      failed: "The AI model gave no usable answer. Please try again.",
      went_on: "You asked something else in this conversation meanwhile. Please reload the page.",
    },
    settingsOn: "Members can ask questions about the network. The questions, and what is looked up for the answers, go to {provider} ({model}).",
    settingsOff: "Members could ask questions about the network in their own words, and have it find out why something is wrong at a station. The questions, and what is looked up for the answers, would go to {provider} ({model}).",
    turnOn: "Turn the assistant on",
    turnOff: "Turn the assistant off",
  },
  why: {
    title: "Why is this?",
    intro: "An AI model can read what the station said and what happened there before. This takes a minute or two and changes nothing.",
    find: "Find out why",
    findFor: "Find out why: {name}",
    again: "Look again",
    canBeWrong: "Written by an AI model ({model}). It can be wrong.",
    findings: "What it rests on",
    messages: "Messages that show it ({count})",
    ofStation: "Station: {name}",
    unknown: "What isn't known",
    ticket: "Suggested ticket",
    make: "Make this ticket",
    made: "Asked for by {name}",
    earlier: "Earlier reports ({count})",
  },
  growth: {
    title: "Site planning",
    of: "What {name} needs if more cars come",
    open: "What if more cars came?",
    intro: "The cars of the last four weeks come once more, and some of them several times. See how many charging points and how much power that takes.",
    more: "More cars, in percent",
    patience: "Minutes a car waits for a free point",
    points: "Charging points",
    asNeeded: "{count}, as needed",
    work: "Work it out",
    tooEarly: "This needs {needed} whole days since the first charging session here, and cars that have left again. So far there are {days} days.",
    cars: "Cars per week",
    now: "{value} now",
    pointsNeeded: "Charging points needed",
    connection: "Fuse needed, for charging alone",
    beyond: "more than 4,000 A",
    peak: "{power} at the busiest moment without a limit",
    byPoints: "How many charging points?",
    byConnection: "How much power for {points} charging points?",
    byConnectionOne: "How much power for one charging point?",
    turnedAway: "Drive on",
    waited: "Wait",
    wait: "How long",
    fuse: "Fuse",
    power: "Power",
    short: "Leave short",
    lacked: "Missing per week",
    enough: "enough",
    how: "How this is worked out",
    howText: "It uses the cars of the past {days} days. Every car can use every charging point, charges at once, takes as much as it did and stays as long. All of them share the power equally. Enough means that at most 2% of the cars drive on, or leave with less than they would have got without a limit.",
    limits: "Cars that found no free charging point back then are unknown. If the site is already full at times, it needs more than this. Buildings on the same connection come on top.",
  },
  uptime: {
    title: "Uptime",
    intro: "How much of the month your charging points could be used. The database notes each time that a station is offline, faulty or out of service, and nothing on this website can change that.",
    none: "Nothing was measured in this month. It begins once a station has reported its charging points.",
    up: "Up",
    down: "Down",
    planned: "Planned maintenance",
    now: "now",
    bySite: "Site",
    byPoint: "Charging point",
    points: "{count} charging points",
    onePoint: "1 charging point",
    export: "Figures as CSV",
    exportDowntimes: "What was reported as CSV",
    maintenance: "Planned maintenance",
    maintenanceText: "What is down during planned maintenance doesn't count as down. That's why it can only be planned ahead.",
    nonePlanned: "No maintenance is planned.",
    plan: "Plan maintenance",
    where: "Where",
    begins: "Begins",
    beginsHint: "Empty: now",
    ends: "Ends",
    reason: "What is done",
    reasonHint: "Everybody in the organisation sees this.",
    endNow: "End now",
    endTitle: "End the maintenance of {name}?",
    endText: "From now on, what is down counts as down again. This can't be undone.",
    callOff: "Call off",
    callOffTitle: "Call off the maintenance of {name}?",
    callOffText: "It is taken off the list. What is down then counts as down.",
    downFor: "Down for {down}",
    plannedFor: "{planned} during planned maintenance",
    since: "Measured since",
    reported: "What was reported",
    reportedText: "The figures are made of this. A charging point counts as down while its station is, or while none of its connectors can be used.",
    noneReported: "Nothing was wrong in this month.",
    connector: "Charging point {point}, connector {connector}",
    states: {
      offline: "Offline",
      faulted: "Faulty",
      unavailable: "Out of service",
    },
  },
  stationSettings: {
    title: "Station settings",
    intro: "Say what a setting should be at all stations of a model, and see which stations are different. Updates and repairs are when stations lose their settings.",
    none: "No station has been connected yet. Its model shows up here once it has.",
    of: "Settings of {model}",
    open: "Look at them",
    setUp: "Set up",
    change: "Change the list",
    editText: "Stations are asked for these settings only, whenever they connect and every six hours. Nothing is changed at a station until you say so. The manufacturer's manual says what each setting does.",
    names201: "Stations with OCPP 2.0.1 or 2.1 name a setting by component and variable, such as OCPPCommCtrlr.HeartbeatInterval.",
    name: "Name",
    value: "Value",
    ofRow: "{label}, setting {number}",
    remove: "Remove",
    addRow: "Add a setting",
    save: "Save the list",
    nameless: "Each value needs the name of its setting.",
    invalid: "A name has no spaces and is there only once. Passwords can't be on the list, and neither can the settings for the card list, because Chargeweave sees to those itself.",
    empty: "(empty)",
    shouldBe: "Should be {value}",
    other: "Instead: {value} ({count}×)",
    right: "as it should be",
    different: "different",
    missing: "without this setting",
    unread: "not asked yet",
    stations: "Stations that are different",
    noneDifferent: "All stations are as they should be.",
    noneYet: "None so far. Some stations haven't been asked yet, for example because they aren't connected.",
    setBack: "Set back",
    setAllBack: "Set all back",
    setAllBackTitle: "Set back all stations of this model?",
    setAllBackText: "Every station gets the values on the list where it has others. Try it with one station first. Stations that aren't connected get them once they are back.",
    previous: "Back",
    next: "More",
    states: {
      right: "As it should be",
      restart: "Needs a restart",
      asked: "Being set back",
      later: "Once it is connected",
      refused: "The station refused",
      still: "Said yes, but is still different",
      different: "Different",
      missing: "Doesn't have it",
      untold: "Doesn't tell",
      unread: "Not asked yet",
    },
  },
  vehicles: {
    title: "Vehicles",
    intro: "Your own fleet. A vehicle is known by its cards, so every charging session shows which one it was.",
    none: "There are no vehicles yet.",
    noneText: "Add the first one, then give it a card.",
    add: "Add a vehicle",
    name: "Name",
    plate: "Licence plate (optional)",
    batteryKwh: "Battery, in kWh (optional)",
    keeps: "Give power back, but keep at least, in % (optional)",
    keepsHint: "While electricity is dear, the vehicle helps to supply the site and charges again before it leaves. The vehicle and the station have to support it (OCPP 2.1), and it needs a time to leave. Empty: it never does.",
    keepsShort: "Gives power back, but keeps",
    site: "Usually charges at",
    noSite: "No fixed site",
    submit: "Add the vehicle",
    added: "{name} is there now.",
    holds: "{kwh} kWh",
    chargingAt: "Charging at",
    away: "Not charging",
    details: "About this vehicle",
    plateShort: "Licence plate",
    batteryShort: "Battery",
    cards: "Cards",
    noCards: "It has no card yet. Without one, nobody can tell which sessions were its own.",
    addCard: "Add a card for it",
    giveCard: "Give it a card you have",
    noSessions: "It hasn't charged yet.",
    older: "Older sessions",
    newest: "Back to the newest",
    end: "There are no older sessions.",
    change: "Change",
    save: "Save",
    saved: "Saved.",
    remove: "Delete the vehicle",
    removeTitle: "Delete {name}?",
    removeText: "Its cards and charging sessions stay, but no longer say which vehicle they were for.",
  },
  cards: {
    title: "Cards",
    unknownRefused: "Only these cards can charge at your stations.",
    unknownAccepted: "Every card can charge at your stations, unless it is blocked or expired here.",
    change: "Change that",
    search: "Search by label or number",
    find: "Search",
    none: "There are no cards yet.",
    notFound: "No card matches.",
    end: "There are no older cards.",
    older: "Older cards",
    all: "Show all cards",
    valid: "Valid",
    blocked: "Blocked",
    expired: "Expired",
    until: "Valid until",
    block: "Block",
    unblock: "Unblock",
    add: "Add a card",
    label: "Label",
    labelHint: "Whose it is, or what for.",
    number: "Card number",
    numberHint: "As the station reads it. Hold the card to a station: its number then shows up in the charging sessions if every card can charge.",
    expires: "Valid until (optional)",
    atPartners: "Charge at roaming partners too",
    atPartnersText: "Your partners are told the number of the card, but not its label.",
    alsoAtPartners: "Also at partners",
    allowAtPartners: "Allow at partners",
    onlyHere: "Not at partners any more",
    vehicleOptional: "Vehicle (optional)",
    vehicleOf: "Vehicle of the card {label}",
    noVehicle: "No vehicle",
    submit: "Add the card",
    added: "{label} can charge now.",
    remove: "Delete",
    removeTitle: "Delete the card {label}?",
    removeText: "Its label disappears from past charging sessions too. To keep it there, block the card instead.",
    contract: "Contract of a car",
    addContract: "Add a contract for a car",
    contractText: "With Plug and Charge, a car charges without a card: it shows its contract to the station. It counts for two years at your own stations with OCPP 2.0.1 or 2.1.",
    contractSubmit: "Make the contract",
    contractMade: "The contract for {label} is ready.",
    contractOnce: "Download the key now: it is shown only this once. Put the contract and the key into the car, together with the root of your stations from the page Plug and Charge. Some cars want the root of the contract too.",
    contractCertificate: "Download the contract",
    contractKey: "Download the key",
    contractRoot: "Download the root of the contract",
    renew: "Renew",
    renewTitle: "Renew the contract {label}?",
    renewText: "It gets a new key and counts for two years from today. The car can't charge with the old one any more, until the new one is in it.",
  },
  messages: {
    title: "Messages",
    ofSession: "Messages about this session",
    intro: "What this station and Chargeweave said to each other in the last 30 days, in OCPP. Signs of life are left out.",
    action: "Kind of message",
    sender: "From",
    both: "Both",
    fromStation: "From the station",
    fromGateway: "From Chargeweave",
    filter: "Filter",
    unreadable: "Not a valid message",
    request: "Message",
    answer: "Answer after {milliseconds} ms",
    answered: "Answered",
    error: "Error",
    unanswered: "No answer",
    none: "This station hasn't said anything in the last 30 days.",
    notFound: "No message matches.",
    end: "There are no older messages.",
    older: "Older messages",
    all: "Show all messages",
  },
  sessions: {
    one: "Charging session",
    ended: "Ended",
    duration: "Duration",
    averagePower: "Average power",
    battery: "Battery",
    powerCurve: "Power in kW",
    energyCurve: "Energy in kWh",
    batteryCurve: "Battery level",
    returned: "Given back",
    returnedPower: "Gives back",
    returnedCurve: "Given back in kWh",
    returnedPowerCurve: "Power given back in kW",
    valueAfter: "{value} after {time}",
    noCurve: "There are not enough meter readings for a curve.",
    asTable: "All {count} readings as a table",
    table: "Meter readings",
    details: "About this session",
    vehicle: "Vehicle",
    startedBy: "Started by",
    startedAt: "Start",
    endedAt: "End",
    reason: "Why it ended",
    reasons: {
      Local: "Stopped at the station",
      Remote: "Stopped from the website",
      EVDisconnected: "The cable was unplugged",
      DeAuthorized: "The card was refused",
      PowerLoss: "Power failure",
      EmergencyStop: "Emergency stop",
      Reboot: "The station restarted",
      SOCLimitReached: "The battery is full enough",
      EnergyLimitReached: "The energy limit was reached",
      TimeLimitReached: "The time limit was reached",
    },
    unknownCard: "Unknown card",
    partner: "{name}, roaming partner",
    addCard: "Add the card {number}",
    end_unknown: "The station never reported the end.",
    reports_missing: "Some of the station's reports are missing.",
    title: "Charging sessions",
    none: "No car has charged yet.",
    end: "There are no older sessions.",
    station: "Station",
    point: "Charging point",
    time: "Time",
    energy: "Energy",
    power: "Power",
    ongoing: "Charging now",
    older: "Older sessions",
    newest: "Back to the newest",
  },
  battery: {
    size: "Battery: {kwh} kWh",
    full: "{percent} full",
    takes: "charging with {power}",
    gives: "giving {power}",
    rests: "resting",
    silent: "hasn't reported yet",
    kwh: "Battery, in kWh",
    kwhHint: "What it holds. Leave both empty if there is none.",
    kw: "Battery's power, in kW",
    kwHint: "The most that it takes or gives, on all three phases.",
    save: "Save the battery",
    controllerText: "Its controller reports how full it is every ten seconds and hears what to do. It fills up when electricity is cheap and gives power when it is dear, but only what the cars leave free.",
    address: "Address for the controller",
    newKey: "New key for the battery",
    newKeyTitle: "Make a new key for the battery?",
    newKeyText: "The old one stops working at once. The battery rests until you enter the new one in its controller.",
    newKeyDone: "Key of the battery",
  },
  solar: {
    title: "Solar power",
    text: "When a roof gives more than the building takes, the building's meter goes below zero. Cars then use what is left over, if that costs less than electricity from the grid.",
    onTop: "Paid on top of the exchange price, in ct/kWh",
    onTopHint: "For the grid, taxes and everything else.",
    fedIn: "Earned for solar power, in ct/kWh",
    fedInHint: "When it is fed into the grid instead.",
    save: "Save prices",
    leftOver: "{power} of solar power left over",
  },
  departures: {
    title: "Departures",
    of: "Departures at {name}",
    intro: "Who leaves when, and whether they will have enough by then. The forecast follows the plan for each car and changes with it.",
    none: "No vehicles belong to this site. Say on a vehicle's page where it usually charges.",
    noDeparture: "No departure within a week",
    toPercent: "to be {percent} full",
    short: "{energy} short",
    comesFirst: "Gets power before others",
    readyAt: "Has enough at",
    levelUnknown: "Level unknown, counts as empty",
    states: {
      ready: "Ready",
      on_track: "On track",
      at_risk: "At risk",
      unknown: "Not clear yet",
      away: "Not plugged in",
    },
  },
  timetable: {
    title: "Timetable",
    none: "It has none, so it charges as usual at the site.",
    add: "Add a timetable",
    change: "Change the timetable",
    week: "When it leaves",
    weekHint: "By the clock in Germany. Leave days empty when it doesn't leave.",
    copy: "Monday's time until Friday",
    stays: "stays",
    need: "What it needs by then",
    unit: "Unit",
    percent: "% full",
    kwh: "kWh",
    percentHint: "Where the station doesn't say how full the battery is, it counts as empty.",
    kwhHint: "What it gets while it is plugged in, however full it is.",
    exceptions: "Days that are different",
    exceptionsHint: "Without a time, it stays that day.",
    day: "Day",
    time: "Leaves at",
    addDay: "Add a day",
    removeDay: "Take away",
    save: "Save the timetable",
    saved: "The timetable is saved.",
    remove: "Delete the timetable",
    wrong: "Please check the times and days. Each day can be there only once.",
    next: "Next departure",
    leaves: "Leaves",
  },
  stays: {
    title: "Wait for cheap electricity",
    text: "Cars here can wait for hours when electricity costs less, if it is clear how long they stay. Leave both empty if they should always charge at once.",
    hours: "Hours cars stay",
    hoursHint: "Better too short than too long. A car that is still there afterwards goes on charging.",
    kwh: "Energy a car needs, in kWh",
    kwhHint: "Better too much than too little. A car that wants more gets it too, but not only at cheap hours.",
    leavesAt: "Leaves at",
    needs: "Needs until then",
    needsValue: "{kwh} kWh",
    usual: "as usual here",
    byTimetable: "by the timetable",
    toPercent: "to be {percent} full",
    levelUnknown: "The station doesn't say how full it is, so it counts as empty.",
    change: "Change departure and energy",
    time: "Leaves at",
    timeHint: "Within the next 24 hours.",
    wanted: "Energy for this session, in kWh",
    wantedHint: "Counted from its start.",
    save: "Save",
    asUsual: "As usual here",
    waits: "Probably until",
  },
  whyPower: {
    title: "Why this power?",
    since: "Since",
    before: "Before that ({count})",
    all: "During the session ({count})",
    upTo: "Up to {power}",
    givesUpTo: "Gives back up to {power}",
    nothing: "No power",
    unlimited: "No limit",
    reasons: {
      station: "The charging station gives no more.",
      car: "The car takes no more.",
      price: "This is enough for the car to get what it needs while electricity is cheap.",
      waits: "The car waits for cheaper electricity.",
      circuit: "“{circuit}” is full.",
      turn: "“{circuit}” has no room for another car. Others charge first, then it is this car's turn.",
      gives: "Electricity is dear now, so the car gives back what the site takes anyway. It gets that again before it leaves.",
      uncontrolled: "The station doesn't answer or doesn't keep limits, so it counts with all it may take.",
      free: "The station isn't on a circuit, so nobody limits it.",
    },
    cars: "{cars} cars share it.",
    first: "Those that would otherwise leave without enough come first.",
    comesFirst: "This car comes first, because otherwise it wouldn't have enough when it leaves.",
    others: "{amps} A per phase there are kept for everything else, such as the building.",
    onePhase: "The car uses only one phase.",
  },
  whatIf: {
    title: "What if?",
    open: "What would a past day have cost?",
    intro: "Goes through a past day again with the cars that came then. Try another grid connection or battery and see what the day would have cost.",
    day: "Day",
    amps: "Limit at the grid, in amps",
    kwh: "Battery, in kWh",
    kw: "Its power, in kW",
    asNow: "as now",
    work: "Work it out",
    cars: "{day}, {cars} cars",
    oneCar: "{day}, one car",
    ways: { was: "As it was", at_once: "All at once", planned: "Planned" },
    about: {
      was: "As the cars really charged, without a battery.",
      at_once: "Everyone charges on arrival, with equal shares.",
      planned: "Cars wait for cheap hours, as if it had been known when each one leaves.",
    },
    got: "They got {energy}.",
    short: "{cars} would have been short of {energy} in all.",
    battery: "The battery gave {energy}.",
    unused: "Prices differed too little that day for the battery to pay off.",
    how: "Exchange prices and what the site pays on top, with today's circuits. Cars leave when they left and want what they got. What the battery gave costs 4 ct per kWh for its wear.",
    leftOut: "Cars left out because too little is known about them: {count}.",
    nobody: "No car that has left again came on this day.",
    noPrices: "The prices of this day aren't known.",
  },
  prices: {
    title: "Prices",
    text: "What electricity costs at the exchange in Germany, without grid fees and taxes. All times are German time.",
    now: "Now",
    cheapest: "Cheapest hour from now on",
    cheapestAt: "{day}, {from} to {to}",
    average: "Today on average",
    today: "Today",
    tomorrow: "Tomorrow",
    later: "Tomorrow's prices come in the early afternoon.",
    none: "There are no prices for today yet. The server looks for new ones every ten minutes.",
    unit: "ct/kWh",
    asTable: "All {count} prices as a table",
    table: "Prices",
    time: "Time",
    price: "Price",
    source: "Source:",
  },
  members: {
    title: "Members",
    you: "you",
    roleOf: "Role of {name}",
    save: "Save",
    saved: "Saved",
    remove: "Remove",
    removeTitle: "Remove {name}?",
    removeText: "They lose access to this organisation at once. You can invite them again later.",
    leave: "Leave",
    leaveTitle: "Leave this organisation?",
    leaveText: "You lose access at once. An owner has to invite you if you want to come back.",
    cancel: "Cancel",
    invite: "Invite someone",
    inviteSubmit: "Send invitation",
    invited: "The invitation to {email} is on its way.",
    pending: "Open invitations",
    until: "valid until",
    revoke: "Take back",
    revokeOf: "Take back the invitation to {email}",
  },
  history: {
    title: "History",
    intro: "Who did what in this organisation. Entries can't be changed.",
    uninvited: "only with an invitation",
    somebody: "somebody whose account is deleted",
    someone: "A deleted account",
    key: "{name} (API key)",
    older: "Older entries",
    newest: "Back to the newest",
    end: "There are no older entries.",
    actions: {
      "organisation.created": "{actor} created the organisation {name}",
      "organisation.renamed": "{actor} renamed the organisation from {before} to {after}",
      "member.invited": "{actor} invited {email} as {role}",
      "member.joined": "{actor} joined as {role}",
      "member.role_changed": "{actor} changed the role of {email} from {before} to {after}",
      "member.removed": "{actor} removed {email}",
      "member.left": "{actor} left the organisation",
      "member.deleted_account": "A member deleted their account",
      "invitation.revoked": "{actor} took back the invitation to {email}",
      "role.added": "{actor} added the role {name}: {permissions}",
      "role.renamed": "{actor} renamed the role {before} to {after}",
      "role.changed": "{actor} changed what the role {name} allows. Before: {before}. Now: {after}",
      "role.deleted": "{actor} deleted the role {name}",
      "key.added": "{actor} made the API key {name} ({begins}…)",
      "key.deleted": "{actor} deleted the API key {name} ({begins}…)",
      "domain.added": "{actor} said that {domain} is the organisation's",
      "domain.proven": "{actor} showed that {domain} is the organisation's",
      "domain.deleted": "{actor} took the domain {domain} away",
      "sso.changed": "{actor} set up single sign-on with {issuer}. New people: {role}",
      "sso.removed": "{actor} ended single sign-on with {issuer}",
      "sso.required": "{actor} lets members in only with single sign-on",
      "sso.optional": "{actor} lets members in with a password again",
      "directory.on": "{actor} lets the identity provider say who the members are (token {begins}…)",
      "directory.off": "{actor} no longer lets the identity provider say who the members are",
      "directory.added": "The identity provider added {email} as {role}",
      "directory.role_changed": "The identity provider changed the role of {email} from {before} to {after}",
      "directory.removed": "The identity provider took out {email}",
      "plug_and_charge.turned_on": "{actor} turned on Plug and Charge",
      "plug_and_charge.turned_off": "{actor} turned off Plug and Charge",
      "contract.added": "{actor} made the contract {label} for a car",
      "contract.renewed": "{actor} renewed the contract {label} of a car",
      "webhook.added": "{actor} added a webhook to {host} ({events})",
      "webhook.changed": "{actor} changed the webhook to {before} ({events_before}). Now: {after} ({events_after})",
      "webhook.paused": "{actor} paused the webhook to {host}",
      "webhook.went_on": "{actor} let the webhook to {host} go on",
      "webhook.given_up": "Webhook to {host}: {why}",
      "webhook.deleted": "{actor} deleted the webhook to {host}",
      "site.created": "{actor} added the site {name}",
      "site.changed": "{actor} changed the site {name}",
      "stay.changed": "{actor} set that cars at {name} stay {hours} hours and need {kwh} kWh",
      "stay.removed": "{actor} set that cars at {name} always charge at once",
      "guests.allowed": "{actor} let guests pay by card at {name}, with {reserve} reserved",
      "guests.refused": "{actor} stopped guests from paying at {name}",
      "assistant.turned_on": "{actor} turned the assistant on",
      "assistant.turned_off": "{actor} turned the assistant off",
      "branding.changed": "{actor} changed how guests see the organisation",
      "invoices.changed": "{actor} changed who the invoices are from",
      "agreement.changed": "{actor} set that {owner} gets {percent} % and {per_kwh} per kWh of what {name} earns",
      "agreement.removed": "{actor} ended the share of {owner} in {name}",
      "tariff.changed": "{actor} set that electricity at {name} costs {on_top} ct/kWh on top and solar power earns {fed_in}",
      "site.arranged": "{actor} arranged the stations of the site {name}",
      "site.shared": "{actor} shows the site {name} to roaming partners",
      "site.unshared": "{actor} no longer shows the site {name} to roaming partners",
      "site.deleted": "{actor} deleted the site {name}",
      "station.created": "{actor} added the station {name}",
      "station.renamed": "{actor} renamed the station from {before} to {after}",
      "station.outlet_changed": "{actor} changed the plug and power of the station {name}",
      "station.password_replaced": "{actor} gave the station {name} a new password",
      "station.deleted": "{actor} removed the station {name}",
      "station.commanded": "{actor} told the station {name}: {command}",
      "station.wired": "{actor} changed how the station {name} is connected to the grid",
      "station.unwired": "{actor} took the station {name} off its circuit",
      "circuit.added": "{actor} added the circuit {name} with {amps} A to {site}",
      "circuit.changed": "{actor} set the circuit {name} to {amps} A",
      "circuit.deleted": "{actor} deleted the circuit {name}",
      "building.changed": "{actor} set the building on the circuit {name} to at most {amps} A",
      "building.removed": "{actor} took the building off the circuit {name}",
      "building.key_replaced": "{actor} made a new key for the meter on the circuit {name}",
      "battery.changed": "{actor} set the battery on the circuit {name} to {kwh} kWh and {kw} kW",
      "battery.removed": "{actor} took the battery off the circuit {name}",
      "battery.key_replaced": "{actor} made a new key for the battery on the circuit {name}",
      "stations.commanded": "{actor} told {count} stations: {command}",
      "card.added": "{actor} added the card {label}",
      "card.changed": "{actor} changed the card {after}",
      "card.blocked": "{actor} blocked the card {label}",
      "card.unblocked": "{actor} unblocked the card {label}",
      "card.deleted": "{actor} deleted the card {label}",
      "vehicle.added": "{actor} added the vehicle {name}",
      "vehicle.changed": "{actor} changed the vehicle {after}",
      "timetable.changed": "{actor} changed the timetable of {name}",
      "timetable.removed": "{actor} deleted the timetable of {name}",
      "vehicle.deleted": "{actor} deleted the vehicle {name}",
      "checklist.added": "{actor} added the checklist {name}",
      "checklist.changed": "{actor} changed the checklist {name}",
      "checklist.deleted": "{actor} deleted the checklist {name}",
      "firmware.started": "{actor} started giving {count} stations of the model {name} the firmware {version}",
      "firmware.paused": "{actor} paused the firmware {version} for {name}",
      "firmware.went_on": "{actor} let the firmware {version} for {name} go on",
      "firmware.stopped": "{actor} stopped the firmware {version} for {name}",
      "settings.changed": "{actor} said what the settings of {name} should be (settings: {count})",
      "settings.set_back": "{actor} had settings of {name} set back (number: {count})",
      "maintenance.planned": "{actor} planned maintenance of {name}: {reason}",
      "maintenance.ended": "{actor} ended the maintenance of {name}: {reason}",
      "maintenance.called_off": "{actor} called off the maintenance of {name}: {reason}",
      "roaming.changed": "{actor} set the roaming party ID to {party}",
      "partner.invited": "{actor} invited the roaming partner {name}",
      "partner.connected": "{actor} connected with the roaming partner {name}",
      "partner.accepted": "The roaming partner {name} took up the invitation",
      "partner.ended": "{actor} ended the partnership with {name}",
      "partner.left": "The roaming partner {name} ended the partnership",
      "partner.deleted": "{actor} took {name} off the list of roaming partners",
      "partner.start_asked": "{actor} asked {name} to start charging for one of your cards",
      "partner.stop_asked": "{actor} asked {name} to stop charging for one of your cards",
      "part.added": "{actor} added the spare part {name}",
      "part.changed": "{actor} changed the spare part {name}",
      "part.deleted": "{actor} deleted the spare part {name}",
      "part_place.added": "{actor} added {name} as a place for spare parts",
      "part_place.changed": "{actor} renamed a place for spare parts to {name}",
      "part_place.deleted": "{actor} deleted {name} as a place for spare parts",
      "price_list.added": "{actor} added the price list {name}",
      "price_list.renamed": "{actor} renamed the price list {before} to {after}",
      "price_list.deleted": "{actor} deleted the price list {name}",
      "price_list.usual": "{actor} made {name} the usual price list",
      "price_list.chosen": "{actor} chose the price list {name} for {where}",
      "price_list.unchosen": "{actor} chose no price list of its own for {where} any more",
      "prices.changed": "{actor} set new prices in the price list {name}",
      "prices.withdrawn": "{actor} took back new prices in the price list {name}",
      "unknown_cards.accepted": "{actor} let every card charge",
      "unknown_cards.refused": "{actor} let only known cards charge",
      "drivers.forgotten": "{actor} let sessions forget the card and the vehicle after {months} months",
      "drivers.kept": "{actor} let sessions always remember the card and the vehicle",
      "alarms.changed": "{actor} changed when something becomes an alarm",
    },
    commands: {
      start: "start charging",
      stop: "stop charging",
      unlock: "unlock the cable",
      restart: "restart",
      update_firmware: "new firmware",
      set_availability: "change availability",
      reserve: "reserve a charging point",
      cancel_reservation: "cancel a reservation",
    },
  },
  settings: {
    title: "Settings",
    rename: "Name",
    submit: "Save the name",
    done: "The new name is saved.",
    unknownCards: "Let every card charge",
    unknownCardsText: "Otherwise only cards you added can. Blocked and expired cards never can.",
    drivers: "Who charged",
    driversText: "Cards and vehicles show who was where. After this time, sessions keep their energy and cost, but no longer say which card or vehicle it was. That can't be undone.",
    driversAfter: "Forget it after",
    months: "{months} months",
    never: "Never",
    save: "Save",
    saved: "Saved.",
  },
  search: {
    open: "Search or go to",
    control: "Ctrl",
    placeholder: "Name, address, identity or page",
    close: "Close",
    results: "What fits",
    kinds: { page: "Pages", station: "Stations", site: "Sites", ticket: "Tickets", vehicle: "Vehicles", card: "Cards" },
    count: "Found: {count}",
    none: "Nothing has all these words.",
    failed: "The search doesn't work right now. Pages can still be opened.",
  },
};
