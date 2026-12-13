export function apiConfiguration(values: {
  url?: string;
  token?: string;
  hosted?: string;
  allowLocal?: string;
}): { url: string; token: string } | null {
  if (!values.url) {
    if (values.hosted)
      throw new Error("The hosted workspace requires an API connection.");
    return null;
  }
  let url: URL;
  try {
    url = new URL(values.url);
  } catch {
    throw new Error("The workspace API address is invalid.");
  }
  const local =
    values.allowLocal === "true" &&
    url.protocol === "http:" &&
    ["127.0.0.1", "localhost"].includes(url.hostname);
  if (
    (!local && url.protocol !== "https:") ||
    url.username ||
    url.password ||
    url.search ||
    url.hash ||
    !["", "/"].includes(url.pathname)
  )
    throw new Error("The workspace API address is invalid.");
  if (
    !values.token ||
    values.token.length < 32 ||
    values.token.length > 256 ||
    !/^[\x21-\x7e]+$/.test(values.token)
  )
    throw new Error("The workspace API credential is missing or invalid.");
  return { url: url.origin, token: values.token };
}
