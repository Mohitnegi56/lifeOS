import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import test from "node:test";

const srcDir = path.resolve(import.meta.dirname, "..", "src");
const pagesDir = path.join(srcDir, "pages");

test("App.tsx mounts Settings page without placeholder", () => {
  const appSource = fs.readFileSync(path.join(srcDir, "App.tsx"), "utf8");
  assert.match(appSource, /import Settings from "\.\/pages\/Settings"/);
  assert.match(appSource, /path="\/settings"\s+element=\{<Settings \/>\}/);
  assert.doesNotMatch(appSource, /under development/i);
});

test("Settings page fetches /auth/me and provides preferences and sign-out", () => {
  const settingsSource = fs.readFileSync(path.join(pagesDir, "Settings.tsx"), "utf8");
  assert.match(settingsSource, /\/auth\/me/);
  assert.match(settingsSource, /lifeos_preferences/);
  assert.match(settingsSource, /handleSignOut/);
});

test("Dashboard renders all four ML evaluation metrics", () => {
  const dashboardSource = fs.readFileSync(path.join(pagesDir, "Dashboard.tsx"), "utf8");
  assert.match(dashboardSource, /expense_categorization/);
  assert.match(dashboardSource, /spending_forecast/);
  assert.match(dashboardSource, /productivity_clustering/);
  assert.match(dashboardSource, /learning_recommendations/);
});

test("Workspace layout and core pages include responsive layout classes", () => {
  const layoutSource = fs.readFileSync(
    path.join(srcDir, "components", "layout", "AppLayout.tsx"),
    "utf8"
  );
  const sidebarSource = fs.readFileSync(
    path.join(srcDir, "components", "layout", "Sidebar.tsx"),
    "utf8"
  );
  assert.match(layoutSource, /lg:pl-64/);
  assert.match(sidebarSource, /lg:translate-x-0/);
  assert.match(sidebarSource, /lg:hidden/);

  const requiredResponsivePages = [
    "Dashboard.tsx",
    "Tasks.tsx",
    "Schedule.tsx",
    "Learning.tsx",
    "Finance.tsx",
    "Knowledge.tsx",
    "Assistant.tsx",
    "Settings.tsx",
  ];
  for (const page of requiredResponsivePages) {
    const content = fs.readFileSync(path.join(pagesDir, page), "utf8");
    assert.match(
      content,
      /(sm:|md:|lg:|xl:|flex-wrap|grid-cols)/,
      `${page} should include responsive layout utilities`
    );
  }
});
