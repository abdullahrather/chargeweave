import type { components } from "@/lib/api/schema";

type Schemas = components["schemas"];

export type Dictionary = {
  meta: { title: string; description: string };
  nav: { skip: string; main: string; signIn: string; signUp: string; loading: string };
  home: { status: string; title: string; text: string; source: string };
  notFound: { title: string; home: string };
  error: { title: string; text: string; retry: string };
  fields: { name: string; email: string; password: string; newPassword: string; role: string };
  hints: { password: string };
  reasons: Record<Schemas["FieldProblem"], string>;
  errors: { generic: string; rateLimited: string; gone: string };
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
  account: { menu: string; organisations: string; signOut: string };
  roles: Record<Schemas["Role"], { name: string; text: string }>;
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
    lastOwner: string;
    alreadyMember: string;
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
    someone: string;
    older: string;
    newest: string;
    end: string;
    actions: Record<Schemas["Action"], string>;
    commands: Record<Schemas["Command"]["kind"], string>;
  };
  settings: { title: string; rename: string; submit: string; done: string };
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
    source: "Follow the work on GitHub",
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
  account: { menu: "account menu", organisations: "Organisations", signOut: "Sign out" },
  roles: {
    owner: { name: "Owner", text: "Manages members and settings" },
    operator: { name: "Operator", text: "Runs the charging network" },
    viewer: { name: "Viewer", text: "Can look, not change" },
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
    lastOwner: "An organisation needs at least one owner. Make someone else an owner first.",
    alreadyMember: "This address already belongs to a member.",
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
    someone: "A deleted account",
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
      "invitation.revoked": "{actor} took back the invitation to {email}",
      "site.created": "{actor} added the site {name}",
      "site.changed": "{actor} changed the site {name}",
      "site.deleted": "{actor} deleted the site {name}",
      "station.created": "{actor} added the station {name}",
      "station.renamed": "{actor} renamed the station from {before} to {after}",
      "station.password_replaced": "{actor} gave the station {name} a new password",
      "station.deleted": "{actor} removed the station {name}",
      "station.commanded": "{actor} told the station {name}: {command}",
    },
    commands: {
      start: "start charging",
      stop: "stop charging",
      unlock: "unlock the cable",
      restart: "restart",
      set_availability: "change availability",
    },
  },
  settings: { title: "Settings", rename: "Name", submit: "Save the name", done: "The new name is saved." },
};
