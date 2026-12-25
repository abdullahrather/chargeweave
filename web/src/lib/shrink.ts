/** As large as the server keeps photos, so that no more than that goes over the air. */
const SIDE = 2000;

export function fitted(width: number, height: number, side = SIDE): { width: number; height: number } {
  const scale = Math.min(1, side / Math.max(width, height));
  return { width: Math.max(1, Math.round(width * scale)), height: Math.max(1, Math.round(height * scale)) };
}

/** A logo as a PNG that isn't larger than needed. Null if the browser can't open it. */
export async function logoToSend(file: FormDataEntryValue | null): Promise<Blob | null> {
  try {
    const image = await createImageBitmap(file as File);
    const canvas = document.createElement("canvas");
    // Twice as wide as the server keeps it, because it cuts off empty edges first.
    const size = fitted(image.width, image.height, 1600);
    Object.assign(canvas, size);
    canvas.getContext("2d")!.drawImage(image, 0, 0, size.width, size.height);
    image.close();
    return await new Promise((done) => canvas.toBlob(done, "image/png"));
  } catch {
    return null;
  }
}

/** A photo as a smaller JPEG, or as it is if the browser can't open it. */
export async function shrink(file: Blob): Promise<Blob> {
  try {
    const image = await createImageBitmap(file, { imageOrientation: "from-image" });
    const canvas = document.createElement("canvas");
    const size = fitted(image.width, image.height);
    Object.assign(canvas, size);
    const pen = canvas.getContext("2d")!;
    // What can be seen through would become black.
    pen.fillStyle = "white";
    pen.fillRect(0, 0, size.width, size.height);
    pen.drawImage(image, 0, 0, size.width, size.height);
    image.close();
    const small = await new Promise<Blob | null>((done) => canvas.toBlob(done, "image/jpeg", 0.85));
    return small ?? file;
  } catch {
    return file;
  }
}
