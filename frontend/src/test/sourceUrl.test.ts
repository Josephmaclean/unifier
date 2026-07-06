import { describe, it, expect } from "vitest";
import { buildSourceUrl } from "../utils/sourceUrl";

describe("buildSourceUrl", () => {
  it("builds a GitHub URL", () => {
    const url = buildSourceUrl(
      "https://github.com/org/repo",
      "app/utils.py",
      10,
    );
    expect(url).toBe("https://github.com/org/repo/blob/main/app/utils.py#L10");
  });

  it("builds a GitLab URL", () => {
    const url = buildSourceUrl(
      "https://gitlab.com/org/repo",
      "app/utils.py",
      10,
    );
    expect(url).toBe(
      "https://gitlab.com/org/repo/-/blob/main/app/utils.py#L10",
    );
  });

  it("includes line range when lineEnd differs from lineStart", () => {
    const url = buildSourceUrl(
      "https://github.com/org/repo",
      "app/utils.py",
      10,
      20,
    );
    expect(url).toBe(
      "https://github.com/org/repo/blob/main/app/utils.py#L10-L20",
    );
  });

  it("omits anchor when lineStart is undefined", () => {
    const url = buildSourceUrl("https://github.com/org/repo", "app/utils.py");
    expect(url).toBe("https://github.com/org/repo/blob/main/app/utils.py");
  });

  it("strips trailing slash from repo URL", () => {
    const url = buildSourceUrl(
      "https://github.com/org/repo/",
      "app/utils.py",
      1,
    );
    expect(url).toBe("https://github.com/org/repo/blob/main/app/utils.py#L1");
  });

  it("strips leading slash from file path", () => {
    const url = buildSourceUrl(
      "https://github.com/org/repo",
      "/app/utils.py",
      5,
    );
    expect(url).toBe("https://github.com/org/repo/blob/main/app/utils.py#L5");
  });

  it("omits range anchor when lineEnd equals lineStart", () => {
    const url = buildSourceUrl(
      "https://github.com/org/repo",
      "app/utils.py",
      7,
      7,
    );
    expect(url).toBe("https://github.com/org/repo/blob/main/app/utils.py#L7");
  });
});
