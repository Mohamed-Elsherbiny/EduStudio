export async function api(
  path: string,
  data: unknown = {},
  headers: Record<string, string> = {},
) {
  const result = await fetch("/" + path, {
    method: "POST",
    headers: {
      ...headers,
      "X-Studio":
        document.querySelector<HTMLMetaElement>("meta[name=studio]")!.content,
    },
    body: data instanceof File ? data : JSON.stringify(data),
  });
  if (!result.ok)
    throw Error(
      result.status === 413
        ? data instanceof File
          ? `${data.name} is too large. Split it or export a smaller copy.`
          : "This file is too large. Split it into smaller courses."
        : "Reconnect to the launcher. Download a copy before refreshing.",
    );
  const r = await result.json();
  if (r.error) throw Error(r.error);
  return r;
}
