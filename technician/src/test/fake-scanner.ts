/** The camera that reads codes. */
export const scanner = { granted: true, see: (_code: string): void => undefined };

export const useCameraPermissions = () => [{ granted: scanner.granted, canAskAgain: true }, async () => undefined];

export function CameraView({ onBarcodeScanned }: { onBarcodeScanned(result: { data: string }): void }) {
  scanner.see = (data) => onBarcodeScanned({ data });
  return null;
}
