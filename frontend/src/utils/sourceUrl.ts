export function buildSourceUrl(
  repoUrl: string,
  filePath: string,
  lineStart?: number,
  lineEnd?: number,
): string {
  const base = repoUrl.replace(/\/$/, "");
  const isGitLab = base.includes("gitlab.com");
  const sep = isGitLab ? "/-/blob/main" : "/blob/main";
  const file = filePath.replace(/^\//, "");
  const anchor =
    lineStart != null
      ? lineEnd != null && lineEnd !== lineStart
        ? `#L${lineStart}-L${lineEnd}`
        : `#L${lineStart}`
      : "";
  return `${base}${sep}/${file}${anchor}`;
}
