import { useState } from 'react';

import { Card } from '@/components/screen';
import { Button, Text } from '@/components/ui';
import { useText } from '@/i18n';
import { usePhone } from '@/lib/phone';
import { signOut } from '@/lib/session';

/** Asks first, because the work that wasn't sent goes with it. */
export function SignOut({ label }: { label: string }) {
  const { t } = useText();
  const { changes, drafts } = usePhone();
  const [asking, setAsking] = useState(false);
  const unsent = changes.length > 0 || Object.values(drafts).some((text) => text.trim() !== '');
  if (!asking) return <Button label={label} onPress={() => setAsking(true)} />;
  return (
    <Card alert>
      <Text weight="medium">{t.account.leaveTitle}</Text>
      <Text tone={unsent ? 'danger' : 'text'}>{unsent ? t.account.leaveUnsent : t.account.leaveText}</Text>
      <Button kind="danger" label={unsent ? t.account.leaveLose : t.account.leaveSure} onPress={() => void signOut()} />
      <Button label={t.account.stay} onPress={() => setAsking(false)} />
    </Card>
  );
}
