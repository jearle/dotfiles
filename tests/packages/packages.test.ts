import { describe, expect, test } from "bun:test";
import { mkdtempSync, mkdirSync, rmSync } from "fs";
import { tmpdir } from "os";
import { join } from "path";
import { isAppInstalled, isCaskInstalled } from "../../dot_config/profile/executable_packages.ts";

describe("isAppInstalled", () => {
  test("matches exact and prefixed app names without matching short substrings", () => {
    const dir = mkdtempSync(join(tmpdir(), "packages-test-"));
    try {
      mkdirSync(join(dir, "Visual Studio Code.app"));
      mkdirSync(join(dir, "DisplayLink Manager.app"));
      mkdirSync(join(dir, "Mac.app"));

      expect(isAppInstalled("visual-studio-code", [dir])).toBe(true);
      expect(isAppInstalled("displaylink", [dir])).toBe(true);
      expect(isAppInstalled("macfuse", [dir])).toBe(false);
    } finally {
      rmSync(dir, { recursive: true, force: true });
    }
  });
});

describe("isCaskInstalled", () => {
  test("treats macfuse as installed only when macfuse.fs exists", () => {
    const dir = mkdtempSync(join(tmpdir(), "packages-test-"));
    const caskroom = join(dir, "Caskroom");
    const macfuseFs = join(dir, "macfuse.fs");
    try {
      mkdirSync(join(caskroom, "macfuse"), { recursive: true });
      mkdirSync(join(caskroom, "ghostty"), { recursive: true });

      expect(isCaskInstalled("ghostty", caskroom, [], macfuseFs)).toBe(true);
      expect(isCaskInstalled("macfuse", caskroom, [], macfuseFs)).toBe(false);

      mkdirSync(macfuseFs);
      expect(isCaskInstalled("macfuse", caskroom, [], macfuseFs)).toBe(true);
    } finally {
      rmSync(dir, { recursive: true, force: true });
    }
  });
});
