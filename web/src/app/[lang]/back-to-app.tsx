import type { Dictionary } from "@/i18n/dictionaries";
import { buttonClass } from "./styles";

/** For guests who came from the app to pay: the app knows the rest. */
export async function BackToApp({ t, searchParams }: { t: Dictionary; searchParams: Promise<Record<string, string | string[] | undefined>> }) {
  const { app } = await searchParams;
  if (app === undefined) return null;
  return (
    <a href="chargeweave://charging" className={buttonClass()}>
      {t.guests.backToApp}
    </a>
  );
}
