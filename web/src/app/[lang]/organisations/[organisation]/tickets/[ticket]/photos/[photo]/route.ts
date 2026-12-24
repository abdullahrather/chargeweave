import { addPhoto, getPhoto } from "@/lib/photos";

type Context = RouteContext<"/[lang]/organisations/[organisation]/tickets/[ticket]/photos/[photo]">;

export async function GET(request: Request, { params }: Context) {
  const { organisation, ticket, photo } = await params;
  return getPhoto(organisation, ticket, photo, new URL(request.url).searchParams.has("small"));
}

export async function PUT(request: Request, { params }: Context) {
  const { organisation, ticket, photo } = await params;
  return addPhoto(organisation, ticket, photo, new URL(request.url).searchParams.get("step"), request.body);
}
