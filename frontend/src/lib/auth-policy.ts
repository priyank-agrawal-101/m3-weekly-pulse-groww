export function ownerEmails(value: string | undefined): string[] {
  return [
    ...new Set(
      (value ?? "")
        .split(",")
        .map((email) => email.trim().toLowerCase())
        .filter((email) => /^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(email)),
    ),
  ];
}
export function allowedGoogleOwner(
  provider: string | undefined,
  userEmail: string | null | undefined,
  profileEmail: unknown,
  verified: unknown,
  owners: string[],
): boolean {
  if (
    provider !== "google" ||
    verified !== true ||
    typeof profileEmail !== "string" ||
    !userEmail
  )
    return false;
  const email = userEmail.trim().toLowerCase();
  return email === profileEmail.trim().toLowerCase() && owners.includes(email);
}
