export async function api(path: string, body?: object) {
  const r = await fetch(
    "/api/" + path,
    body
      ? {
          method: "POST",
          headers:
            body instanceof FormData
              ? { "X-GigRoute": "web" }
              : { "Content-Type": "application/json", "X-GigRoute": "web" },
          body: body instanceof FormData ? body : JSON.stringify(body),
        }
      : { cache: "no-store" },
  );
  if (!r.ok) {
    const detail = (await r.json().catch(() => ({}))).detail;
    throw new Error(
      typeof detail === "string"
        ? detail
        : "Unable to complete this request. Check the fields and try again.",
    );
  }
  return r.json();
}
